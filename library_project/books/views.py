from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q, Count, Avg
from django.core.paginator import Paginator
from core.decorators import reader_required, admin_required
from .models import Book, BookCopy, Review
from .forms import BookForm, BookCopyForm, ReviewForm

def book_list(request):
    """Список книг - доступен всем"""
    # ИСПРАВЛЕНО: review вместо reviews
    books = Book.objects.annotate(
        avg_rating=Avg('review__rating'),
        review_count=Count('review')
    )
    
    # Поиск
    query = request.GET.get('q')
    if query:
        books = books.filter(
            Q(title__icontains=query) |
            Q(author__icontains=query) |
            Q(isbn__icontains=query) |
            Q(genre__icontains=query)
        )
    
    # Фильтр по жанру
    genre = request.GET.get('genre')
    if genre:
        books = books.filter(genre=genre)
    
    # Фильтр по наличию
    availability = request.GET.get('availability')
    if availability == 'available':
        books = books.filter(available_copies__gt=0)
    elif availability == 'unavailable':
        books = books.filter(available_copies=0)
    
    # Сортировка
    sort = request.GET.get('sort', 'title')
    if sort == 'rating':
        books = books.order_by('-avg_rating')
    elif sort == 'new':
        books = books.order_by('-publication_year', '-created_at')
    else:
        books = books.order_by(sort)
    
    # Пагинация
    paginator = Paginator(books, 12)
    page = request.GET.get('page')
    books_page = paginator.get_page(page)
    
    # Жанры для фильтра
    genres = Book.objects.exclude(genre='').values_list('genre', flat=True).distinct().order_by()
    
    context = {
        'books': books_page,
        'genres': [g for g in genres if g],
        'current_genre': genre,
        'query': query,
        'sort': sort,
        'availability': availability,
        'paginator': paginator,
    }
    return render(request, 'books/book_list.html', context)


def book_detail(request, pk):
    """Детальная информация о книге - доступна всем"""
    book = get_object_or_404(Book, pk=pk)
    
    # Доступные экземпляры
    available_copies = book.bookcopy_set.filter(status='available')
    
    # ИСПРАВЛЕНО: review_set вместо reviews
    reviews = book.review_set.all().select_related('reader')
    
    # Проверка, оставлял ли текущий читатель отзыв
    user_review = None
    if request.user.is_authenticated and hasattr(request.user, 'reader'):
        user_review = book.review_set.filter(reader=request.user.reader).first()
    
    # Похожие книги
    similar_books = Book.objects.filter(
        Q(genre=book.genre) | Q(author=book.author)
    ).exclude(pk=book.pk).annotate(
        avg_rating=Avg('review__rating')
    )[:6]
    
    context = {
        'book': book,
        'available_copies': available_copies,
        'available_count': available_copies.count(),
        'reviews': reviews,
        'user_review': user_review,
        'similar_books': similar_books,
        'avg_rating': book.get_average_rating(),
    }
    return render(request, 'books/book_detail.html', context)


@reader_required
def add_review(request, book_pk):
    """Добавление отзыва - ТОЛЬКО ДЛЯ ЧИТАТЕЛЕЙ"""
    book = get_object_or_404(Book, pk=book_pk)
    reader = request.user.reader
    
    # ИСПРАВЛЕНО: review_set вместо reviews
    if book.review_set.filter(reader=reader).exists():
        messages.warning(request, 'Вы уже оставили отзыв на эту книгу')
        return redirect('books:book_detail', pk=book.pk)
    
    if request.method == 'POST':
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            review.book = book
            review.reader = reader
            review.save()
            messages.success(request, 'Спасибо за ваш отзыв!')
            return redirect('books:book_detail', pk=book.pk)
    else:
        form = ReviewForm()
    
    return render(request, 'books/review_form.html', {
        'form': form,
        'book': book,
        'title': f'Оставить отзыв на "{book.title}"'
    })


@reader_required
def edit_review(request, review_pk):
    """Редактирование отзыва - ТОЛЬКО ДЛЯ ЧИТАТЕЛЕЙ"""
    review = get_object_or_404(Review, pk=review_pk)
    
    if review.reader.user != request.user:
        messages.error(request, 'Вы можете редактировать только свои отзывы')
        return redirect('books:book_detail', pk=review.book.pk)
    
    if request.method == 'POST':
        form = ReviewForm(request.POST, instance=review)
        if form.is_valid():
            form.save()
            messages.success(request, 'Отзыв обновлен')
            return redirect('books:book_detail', pk=review.book.pk)
    else:
        form = ReviewForm(instance=review)
    
    return render(request, 'books/review_form.html', {
        'form': form,
        'book': review.book,
        'review': review,
        'title': 'Редактировать отзыв'
    })


@admin_required
def book_create(request):
    """Добавление новой книги - ТОЛЬКО ДЛЯ АДМИНА"""
    if not request.user.is_staff:
        messages.error(request, 'Недостаточно прав')
        return redirect('books:book_list')
    
    if request.method == 'POST':
        form = BookForm(request.POST, request.FILES)
        if form.is_valid():
            book = form.save()
            messages.success(request, f'Книга "{book.title}" добавлена')
            return redirect('books:book_detail', pk=book.pk)
    else:
        form = BookForm()
    
    return render(request, 'books/book_form.html', {
        'form': form, 
        'title': 'Добавить книгу'
    })


@admin_required
def book_edit(request, pk):
    """Редактирование книги - ТОЛЬКО ДЛЯ АДМИНА"""
    book = get_object_or_404(Book, pk=pk)
    
    if request.method == 'POST':
        form = BookForm(request.POST, request.FILES, instance=book)
        if form.is_valid():
            book = form.save()
            messages.success(request, 'Информация о книге обновлена')
            return redirect('books:book_detail', pk=book.pk)
    else:
        form = BookForm(instance=book)
    
    return render(request, 'books/book_form.html', {
        'form': form,
        'title': f'Редактировать книгу: {book.title}',
        'book': book
    })


@admin_required
def add_book_copy(request, book_pk):
    """Добавление экземпляра книги - ТОЛЬКО ДЛЯ АДМИНА"""
    book = get_object_or_404(Book, pk=book_pk)
    
    if request.method == 'POST':
        form = BookCopyForm(request.POST)
        if form.is_valid():
            copy = form.save(commit=False)
            copy.book = book
            copy.save()
            book.update_available_copies()
            messages.success(request, f'Экземпляр добавлен')
            return redirect('books:book_detail', pk=book.pk)
    else:
        # Автоматическая генерация инвентарного номера
        last_copy = book.bookcopy_set.order_by('-id').first()
        last_num = 0
        if last_copy and last_copy.inventory_number:
            try:
                last_num = int(last_copy.inventory_number.split('-')[-1])
            except:
                last_num = 0
        new_num = last_num + 1
        
        initial = {
            'inventory_number': f"INV-{book.pk:03d}-{new_num:03d}",
            'barcode': f"{book.isbn}-{new_num:02d}" if book.isbn else '',
        }
        form = BookCopyForm(initial=initial)
    
    return render(request, 'books/book_copy_form.html', {
        'form': form, 
        'book': book,
        'title': f'Добавить экземпляр: {book.title}'
    })


@admin_required
def edit_book_copy(request, copy_pk):
    """Редактирование экземпляра книги - ТОЛЬКО ДЛЯ АДМИНА"""
    copy = get_object_or_404(BookCopy, pk=copy_pk)
    
    if request.method == 'POST':
        form = BookCopyForm(request.POST, instance=copy)
        if form.is_valid():
            copy = form.save()
            copy.book.update_available_copies()
            messages.success(request, 'Информация об экземпляре обновлена')
            return redirect('books:book_detail', pk=copy.book.pk)
    else:
        form = BookCopyForm(instance=copy)
    
    return render(request, 'books/book_copy_form.html', {
        'form': form,
        'book': copy.book,
        'copy': copy,
        'title': f'Редактировать экземпляр'
    })