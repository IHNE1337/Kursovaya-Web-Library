from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth.models import User
from django.contrib.auth import login
from django.db import IntegrityError
from django.db.models import Q, Count
from django.utils import timezone
from datetime import timedelta
from core.decorators import reader_required, admin_required
from .models import Reader, LibraryCard
from loans.models import Loan, Fine
from books.models import Book, Review
from .forms import ReaderForm, ReaderRegistrationForm

# ============== АДМИН-ФУНКЦИИ (только для администраторов) ==============

@admin_required
def reader_list(request):
    """Список всех читателей - ТОЛЬКО ДЛЯ АДМИНА"""
    readers = Reader.objects.annotate(
        active_loans_count=Count('loan', filter=Q(loan__return_date__isnull=True))
    ).order_by('last_name', 'first_name')
    
    # Поиск
    query = request.GET.get('q')
    if query:
        readers = readers.filter(
            Q(last_name__icontains=query) |
            Q(first_name__icontains=query) |
            Q(email__icontains=query)
        )
    
    context = {
        'readers': readers,
        'query': query,
        'total_count': readers.count(),
    }
    return render(request, 'readers/reader_list.html', context)


@admin_required
def reader_detail(request, pk):
    """Детальная информация о читателе - ТОЛЬКО ДЛЯ АДМИНА"""
    reader = get_object_or_404(Reader, pk=pk)
    
    # Активные выдачи
    active_loans = reader.loan_set.filter(return_date__isnull=True).select_related('copy__book')
    
    # История выдач
    loan_history = reader.loan_set.filter(return_date__isnull=False).select_related('copy__book').order_by('-return_date')[:20]
    
    # Штрафы
    unpaid_fines = Fine.objects.filter(loan__reader=reader, status='unpaid').select_related('loan__copy__book')
    
    context = {
        'reader': reader,
        'active_loans': active_loans,
        'loan_history': loan_history,
        'unpaid_fines': unpaid_fines,
        'total_debt': sum(fine.remaining_amount() for fine in unpaid_fines),
        'has_library_card': hasattr(reader, 'library_card'),
    }
    return render(request, 'readers/reader_detail.html', context)


@admin_required
def reader_create(request):
    """Создание нового читателя - ТОЛЬКО ДЛЯ АДМИНА"""
    if request.method == 'POST':
        form = ReaderForm(request.POST)
        if form.is_valid():
            reader = form.save()
            
            # Создание пользователя для входа
            username = f"reader_{reader.id}"
            password = User.objects.make_random_password()
            
            user = User.objects.create_user(
                username=username,
                email=reader.email,
                password=password
            )
            reader.user = user
            reader.save()
            
            # Создание читательского билета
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


@admin_required
def reader_edit(request, pk):
    """Редактирование читателя - ТОЛЬКО ДЛЯ АДМИНА"""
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


@admin_required
def reader_toggle_active(request, pk):
    """Активация/деактивация читателя - ТОЛЬКО ДЛЯ АДМИНА"""
    reader = get_object_or_404(Reader, pk=pk)
    
    if reader.is_active and reader.loan_set.filter(return_date__isnull=True).exists():
        messages.error(request, 'Нельзя деактивировать читателя с активными выдачами')
        return redirect('readers:reader_detail', pk=reader.pk)
    
    reader.is_active = not reader.is_active
    reader.save()
    
    status = "активирован" if reader.is_active else "деактивирован"
    messages.success(request, f'Читатель {status}')
    return redirect('readers:reader_detail', pk=reader.pk)


@admin_required
def block_library_card(request, reader_pk):
    """Блокировка читательского билета - ТОЛЬКО ДЛЯ АДМИНА"""
    reader = get_object_or_404(Reader, pk=reader_pk)
    
    if not hasattr(reader, 'library_card'):
        messages.error(request, 'У читателя нет билета')
        return redirect('readers:reader_detail', pk=reader.pk)
    
    card = reader.library_card
    card.status = 'blocked'
    card.save()
    
    messages.success(request, 'Читательский билет заблокирован')
    return redirect('readers:reader_detail', pk=reader.pk)


@admin_required
def unblock_library_card(request, reader_pk):
    """Разблокировка читательского билета - ТОЛЬКО ДЛЯ АДМИНА"""
    reader = get_object_or_404(Reader, pk=reader_pk)
    
    if not hasattr(reader, 'library_card'):
        messages.error(request, 'У читателя нет билета')
        return redirect('readers:reader_detail', pk=reader.pk)
    
    card = reader.library_card
    card.status = 'active'
    card.save()
    
    messages.success(request, 'Читательский билет разблокирован')
    return redirect('readers:reader_detail', pk=reader.pk)


# ============== ФУНКЦИИ ДЛЯ ЧИТАТЕЛЕЙ (только для авторизованных читателей) ==============

@reader_required
def personal_cabinet(request):
    """Личный кабинет читателя - ТОЛЬКО ДЛЯ ЧИТАТЕЛЯ"""
    reader = request.user.reader
    
    # Текущие выдачи
    current_loans = reader.loan_set.filter(
        return_date__isnull=True
    ).select_related('copy__book').order_by('due_date')
    
    # История выдач
    loan_history = reader.loan_set.filter(
        return_date__isnull=False
    ).select_related('copy__book').order_by('-return_date')[:20]
    
    # Штрафы
    unpaid_fines = Fine.objects.filter(
        loan__reader=reader,
        status='unpaid'
    ).select_related('loan__copy__book')
    
    total_debt = sum(fine.remaining_amount() for fine in unpaid_fines)
    
    # Рекомендуемые книги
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
        ).order_by('-id')[:6]
    
    context = {
        'reader': reader,
        'current_loans': current_loans,
        'loan_history': loan_history,
        'unpaid_fines': unpaid_fines,
        'total_debt': total_debt,
        'recommended_books': recommended_books,
        'now': timezone.now(),
        'has_library_card': hasattr(reader, 'library_card'),
    }
    
    return render(request, 'readers/personal_cabinet.html', context)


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
                    category='student'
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