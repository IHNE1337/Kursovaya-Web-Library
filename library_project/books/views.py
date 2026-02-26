from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q, Count, Avg
from django.core.paginator import Paginator
from .models import Book, BookCopy, Review
from .forms import BookForm, BookCopyForm, ReviewForm

def book_list(request):
    """Список книг с поиском и фильтрацией"""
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
            Q(genre__icontains=query) |
            Q(publisher__icontains=query)
        )
    
    # Фильтр по жанру
    genre = request.GET.get('genre')
    if genre:
        books = books.filter(genre=genre)
    
    # Фильтр по автору
    author = request.GET.get('author')
    if author:
        books = books.filter(author__icontains=author)
    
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
    elif sort == 'popular':
        books = books.annotate(loan_count=Count('bookcopy__loan')).order_by('-loan_count')
    elif sort == 'new':
        books = books.order_by('-publication_year', '-created_at')
    else:
        books = books.order_by(sort)
    
    # Пагинация
    paginator = Paginator(books, 12)
    page = request.GET.get('page')
    books_page = paginator.get_page(page)
    
    # Получение списков для фильтров
    genres = Book.objects.exclude(genre='').values_list('genre', flat=True).distinct().order_by()
    authors = Book.objects.exclude(author='').values_list('author', flat=True).distinct().order_by()[:50]
    
    context = {
        'books': books_page,
        'genres': [g for g in genres if g],
        'authors': authors,
        'current_genre': genre,
        'current_author': author,
        'query': query,
        'sort': sort,
        'availability': availability,
        'paginator': paginator,
    }
    return render(request, 'books/book_list.html', context)


def book_detail(request, pk):
    """Детальная страница книги"""
    book = get_object_or_404(Book, pk=pk)
    
    # Доступные экземпляры
    available_copies = book.bookcopy_set.filter(status='available')
    
    # Отзывы
    reviews = book.review_set.all().select_related('reader')
    
    # Похожие книги
    similar_books = Book.objects.filter(
        Q(genre=book.genre) | Q(author=book.author)
    ).exclude(pk=book.pk).annotate(
        avg_rating=Avg('review__rating')
    )[:6]
    
    context = {
        'book': book,
        'available_copies': available_copies,
        'reviews': reviews,
        'similar_books': similar_books,
        'avg_rating': book.get_average_rating(),
    }
    return render(request, 'books/book_detail.html', context)


@login_required
def book_create(request):
    """Добавление новой книги"""
    if request.method == 'POST':
        form = BookForm(request.POST, request.FILES)
        if form.is_valid():
            book = form.save()
            messages.success(request, f'Книга "{book.title}" успешно добавлена')
            return redirect('books:book_detail', pk=book.pk)
    else:
        form = BookForm()
    
    return render(request, 'books/book_form.html', {
        'form': form,
        'title': 'Добавить книгу'
    })


@login_required
def book_edit(request, pk):
    """Редактирование книги"""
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


@login_required
def add_book_copy(request, book_pk):
    """Добавление нового экземпляра книги"""
    book = get_object_or_404(Book, pk=book_pk)
    
    if request.method == 'POST':
        form = BookCopyForm(request.POST)
        if form.is_valid():
            copy = form.save(commit=False)
            copy.book = book
            copy.save()
            
            # Обновление количества доступных экземпляров
            book.update_available_copies()
            
            messages.success(request, f'Экземпляр книги добавлен')
            return redirect('books:book_detail', pk=book.pk)
    else:
        # Автоматическая генерация инвентарного номера
        last_copy = book.bookcopy_set.order_by('-copy_id').first()
        if last_copy:
            last_num = int(last_copy.inventory_number.split('-')[-1])
            new_num = last_num + 1
        else:
            new_num = 1
        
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


@login_required
def edit_book_copy(request, copy_pk):
    """Редактирование экземпляра книги"""
    copy = get_object_or_404(BookCopy, pk=copy_pk)
    
    if request.method == 'POST':
        form = BookCopyForm(request.POST, instance=copy)
        if form.is_valid():
            copy = form.save()
            # Обновление количества доступных экземпляров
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


@login_required
def delete_book_copy(request, copy_pk):
    """Удаление (списание) экземпляра книги"""
    copy = get_object_or_404(BookCopy, pk=copy_pk)
    book = copy.book
    
    if copy.status == 'borrowed':
        messages.error(request, 'Нельзя списать выданный экземпляр')
        return redirect('books:book_detail', pk=book.pk)
    
    if request.method == 'POST':
        copy.delete()
        # Обновление количества доступных экземпляров
        book.update_available_copies()
        messages.success(request, 'Экземпляр списан')
        return redirect('books:book_detail', pk=book.pk)
    
    return render(request, 'books/book_copy_confirm_delete.html', {
        'copy': copy,
        'book': book
    })


@login_required
def add_review(request, book_pk):
    """Добавление отзыва"""
    book = get_object_or_404(Book, pk=book_pk)
    
    if not hasattr(request.user, 'reader'):
        messages.error(request, 'Только читатели могут оставлять отзывы')
        return redirect('books:book_detail', pk=book.pk)
    
    reader = request.user.reader
    
    # Проверка, не оставлял ли уже отзыв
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


@login_required
def edit_review(request, review_pk):
    """Редактирование отзыва"""
    review = get_object_or_404(Review, pk=review_pk)
    
    # Проверка прав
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


@login_required
def delete_review(request, review_pk):
    """Удаление отзыва"""
    review = get_object_or_404(Review, pk=review_pk)
    book = review.book
    
    # Проверка прав
    if review.reader.user != request.user and not request.user.is_staff:
        messages.error(request, 'У вас нет прав на удаление этого отзыва')
        return redirect('books:book_detail', pk=book.pk)
    
    if request.method == 'POST':
        review.delete()
        messages.success(request, 'Отзыв удален')
        return redirect('books:book_detail', pk=book.pk)
    
    return render(request, 'books/review_confirm_delete.html', {
        'review': review,
        'book': book
    })