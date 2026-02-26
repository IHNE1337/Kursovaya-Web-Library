from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth.models import User
from django.contrib.auth import login
from django.db import IntegrityError
from django.db.models import Q, Count
from django.utils import timezone
from datetime import timedelta
from .models import Reader, LibraryCard
from loans.models import Loan, Fine
from books.models import Book, Review
from .forms import ReaderForm, ReaderRegistrationForm

def reader_list(request):
    """Список всех читателей"""
    readers = Reader.objects.annotate(
        active_loans_count=Count('loan', filter=Q(loan__return_date__isnull=True)),
        overdue_loans_count=Count('loan', filter=Q(
            loan__return_date__isnull=True,
            loan__due_date__lt=timezone.now().date()
        ))
    ).order_by('last_name', 'first_name')
    
    # Поиск
    query = request.GET.get('q')
    if query:
        readers = readers.filter(
            Q(last_name__icontains=query) |
            Q(first_name__icontains=query) |
            Q(email__icontains=query) |
            Q(phone__icontains=query)
        )
    
    # Фильтр по категории
    category = request.GET.get('category')
    if category:
        readers = readers.filter(category=category)
    
    # Фильтр по активности
    status = request.GET.get('status')
    if status == 'active':
        readers = readers.filter(is_active=True)
    elif status == 'inactive':
        readers = readers.filter(is_active=False)
    
    # Статистика
    student_count = Reader.objects.filter(category='student').count()
    teacher_count = Reader.objects.filter(category='teacher').count()
    external_count = Reader.objects.filter(category='external').count()
    active_count = Reader.objects.filter(is_active=True).count()
    inactive_count = Reader.objects.filter(is_active=False).count()
    
    context = {
        'readers': readers,
        'query': query,
        'category': category,
        'status': status,
        'student_count': student_count,
        'teacher_count': teacher_count,
        'external_count': external_count,
        'active_count': active_count,
        'inactive_count': inactive_count,
        'categories': Reader.CATEGORY_CHOICES,
    }
    return render(request, 'readers/reader_list.html', context)


def reader_detail(request, pk):
    """Детальная информация о читателе"""
    reader = get_object_or_404(Reader, pk=pk)
    
    # Активные выдачи
    active_loans = reader.loan_set.filter(
        return_date__isnull=True
    ).select_related('copy__book').order_by('due_date')
    
    # История выдач (последние 20)
    loan_history = reader.loan_set.filter(
        return_date__isnull=False
    ).select_related('copy__book').order_by('-return_date')[:20]
    
    # Штрафы
    unpaid_fines = Fine.objects.filter(
        loan__reader=reader, 
        status='unpaid'
    ).select_related('loan__copy__book')
    
    # Статистика
    total_loans = reader.loan_set.count()
    overdue_count = active_loans.filter(due_date__lt=timezone.now().date()).count()
    total_debt = sum(fine.remaining_amount() for fine in unpaid_fines)
    
    # Проверка наличия читательского билета
    has_library_card = hasattr(reader, 'library_card')
    
    context = {
        'reader': reader,
        'active_loans': active_loans,
        'active_count': active_loans.count(),
        'loan_history': loan_history,
        'unpaid_fines': unpaid_fines,
        'total_debt': total_debt,
        'total_loans': total_loans,
        'overdue_count': overdue_count,
        'has_library_card': has_library_card,
        'now': timezone.now(),
    }
    return render(request, 'readers/reader_detail.html', context)


@login_required
def reader_create(request):
    """Создание нового читателя (только для библиотекарей)"""
    if request.method == 'POST':
        form = ReaderForm(request.POST)
        if form.is_valid():
            reader = form.save()
            
            # Автоматическое создание читательского билета
            card_number = f"LIB{reader.pk:06d}"
            LibraryCard.objects.create(
                reader=reader,
                card_number=card_number,
                expiry_date=timezone.now().date() + timedelta(days=365)
            )
            
            messages.success(request, f'Читатель {reader.get_full_name()} успешно создан')
            return redirect('readers:reader_detail', pk=reader.pk)
    else:
        form = ReaderForm()
    
    return render(request, 'readers/reader_form.html', {
        'form': form, 
        'title': 'Добавить читателя'
    })


@login_required
def reader_edit(request, pk):
    """Редактирование читателя"""
    reader = get_object_or_404(Reader, pk=pk)
    
    if request.method == 'POST':
        form = ReaderForm(request.POST, instance=reader)
        if form.is_valid():
            reader = form.save()
            messages.success(request, f'Данные читателя обновлены')
            return redirect('readers:reader_detail', pk=reader.pk)
    else:
        form = ReaderForm(instance=reader)
    
    return render(request, 'readers/reader_form.html', {
        'form': form, 
        'title': 'Редактировать читателя',
        'reader': reader
    })


@login_required
def reader_toggle_active(request, pk):
    """Активация/деактивация читателя"""
    reader = get_object_or_404(Reader, pk=pk)
    
    # Проверка на активные выдачи при деактивации
    if reader.is_active and reader.loan_set.filter(return_date__isnull=True).exists():
        messages.error(request, 'Нельзя деактивировать читателя с активными выдачами')
        return redirect('readers:reader_detail', pk=reader.pk)
    
    reader.is_active = not reader.is_active
    reader.save()
    
    status = "активирован" if reader.is_active else "деактивирован"
    messages.success(request, f'Читатель {status}')
    return redirect('readers:reader_detail', pk=reader.pk)


def reader_register(request):
    """Самостоятельная регистрация читателя"""
    if request.method == 'POST':
        form = ReaderRegistrationForm(request.POST)
        if form.is_valid():
            try:
                # Создание пользователя для входа
                user = User.objects.create_user(
                    username=form.cleaned_data['username'],
                    email=form.cleaned_data['email'],
                    password=form.cleaned_data['password1']
                )
                
                # Создание читателя
                reader = Reader.objects.create(
                    user=user,
                    last_name=form.cleaned_data['last_name'],
                    first_name=form.cleaned_data['first_name'],
                    middle_name=form.cleaned_data.get('middle_name', ''),
                    email=form.cleaned_data['email'],
                    phone=form.cleaned_data['phone'],
                    category='student'  # По умолчанию студент
                )
                
                # Создание читательского билета
                card_number = f"LIB{reader.pk:06d}"
                LibraryCard.objects.create(
                    reader=reader,
                    card_number=card_number,
                    expiry_date=timezone.now().date() + timedelta(days=365)
                )
                
                # Автоматический вход
                login(request, user)
                messages.success(request, 'Регистрация успешно завершена!')
                return redirect('readers:personal_cabinet')
                
            except IntegrityError:
                messages.error(request, 'Пользователь с таким email или логином уже существует')
    else:
        form = ReaderRegistrationForm()
    
    return render(request, 'registration/register.html', {'form': form})


@login_required
def personal_cabinet(request):
    """Личный кабинет читателя"""
    try:
        reader = request.user.reader
    except Reader.DoesNotExist:
        messages.error(request, 'Профиль читателя не найден')
        return redirect('home')
    
    # Текущие выдачи (активные)
    current_loans = reader.loan_set.filter(
        return_date__isnull=True
    ).select_related('copy__book').order_by('due_date')
    
    # Просроченные выдачи
    overdue_loans = current_loans.filter(due_date__lt=timezone.now().date())
    
    # История выдач (возвращенные)
    loan_history = reader.loan_set.filter(
        return_date__isnull=False
    ).select_related('copy__book').order_by('-return_date')[:20]
    
    # Статистика
    total_loans = reader.loan_set.count()
    active_count = current_loans.count()
    returned_count = reader.loan_set.filter(return_date__isnull=False).count()
    
    # Штрафы
    unpaid_fines = Fine.objects.filter(
        loan__reader=reader,
        status='unpaid'
    ).select_related('loan__copy__book')
    
    total_debt = sum(fine.remaining_amount() for fine in unpaid_fines)
    
    # Рекомендуемые книги (по жанрам из истории)
    favorite_genres = reader.loan_set.values(
        'copy__book__genre'
    ).annotate(
        count=Count('id')
    ).order_by('-count')[:3]
    
    recommended_books = []
    if favorite_genres:
        genres = [g['copy__book__genre'] for g in favorite_genres if g['copy__book__genre']]
        recommended_books = Book.objects.filter(
            genre__in=genres
        ).exclude(
            id__in=[loan.copy.book.id for loan in current_loans if loan.copy]
        ).annotate(
            loan_count=Count('bookcopy__loan')
        ).order_by('-loan_count')[:6]
    
    # Отзывы читателя
    reader_reviews = Review.objects.filter(reader=reader).select_related('book')
    
    context = {
        'reader': reader,
        'current_loans': current_loans,
        'overdue_loans': overdue_loans,
        'overdue_count': overdue_loans.count(),
        'loan_history': loan_history,
        'total_loans': total_loans,
        'active_count': active_count,
        'returned_count': returned_count,
        'unpaid_fines': unpaid_fines,
        'total_debt': total_debt,
        'recommended_books': recommended_books,
        'reader_reviews': reader_reviews,
        'now': timezone.now(),
        'has_library_card': hasattr(reader, 'library_card'),
    }
    
    return render(request, 'readers/personal_cabinet.html', context)


@login_required
def extend_loan(request, loan_id):
    """Продление срока выдачи (для читателя)"""
    try:
        reader = request.user.reader
        loan = Loan.objects.get(pk=loan_id, reader=reader, return_date__isnull=True)
        
        # Проверка, не просрочена ли уже
        if loan.due_date < timezone.now().date():
            messages.error(request, 'Нельзя продлить просроченную книгу')
            return redirect('readers:personal_cabinet')
        
        # Проверка на максимальное количество продлений
        # Здесь можно добавить логику проверки
        
        # Продление на 14 дней
        loan.due_date += timedelta(days=14)
        loan.save()
        
        messages.success(request, f'Срок возврата продлен до {loan.due_date.strftime("%d.%m.%Y")}')
        
    except Reader.DoesNotExist:
        messages.error(request, 'Профиль читателя не найден')
    except Loan.DoesNotExist:
        messages.error(request, 'Выдача не найдена')
    
    return redirect('readers:personal_cabinet')


@login_required
def block_library_card(request, reader_pk):
    """Блокировка читательского билета"""
    reader = get_object_or_404(Reader, pk=reader_pk)
    
    if not hasattr(reader, 'library_card'):
        messages.error(request, 'У читателя нет билета')
        return redirect('readers:reader_detail', pk=reader.pk)
    
    card = reader.library_card
    card.status = 'blocked'
    card.save()
    
    messages.success(request, 'Читательский билет заблокирован')
    return redirect('readers:reader_detail', pk=reader.pk)


@login_required
def unblock_library_card(request, reader_pk):
    """Разблокировка читательского билета"""
    reader = get_object_or_404(Reader, pk=reader_pk)
    
    if not hasattr(reader, 'library_card'):
        messages.error(request, 'У читателя нет билета')
        return redirect('readers:reader_detail', pk=reader.pk)
    
    card = reader.library_card
    card.status = 'active'
    card.save()
    
    messages.success(request, 'Читательский билет разблокирован')
    return redirect('readers:reader_detail', pk=reader.pk)


@login_required
def reader_statistics(request, pk):
    """Статистика читателя"""
    reader = get_object_or_404(Reader, pk=pk)
    
    # Статистика по месяцам
    monthly_stats = reader.loan_set.extra(
        select={'month': "strftime('%%m.%%Y', loan_date)"}
    ).values('month').annotate(
        count=Count('loan_id')
    ).order_by('-month')[:12]
    
    # Любимые авторы
    favorite_authors = reader.loan_set.values(
        'copy__book__author'
    ).annotate(
        count=Count('loan_id')
    ).order_by('-count')[:5]
    
    # Любимые жанры
    favorite_genres = reader.loan_set.values(
        'copy__book__genre'
    ).annotate(
        count=Count('loan_id')
    ).order_by('-count')[:5]
    
    context = {
        'reader': reader,
        'monthly_stats': monthly_stats,
        'favorite_authors': favorite_authors,
        'favorite_genres': [g for g in favorite_genres if g['copy__book__genre']],
    }
    return render(request, 'readers/reader_statistics.html', context)