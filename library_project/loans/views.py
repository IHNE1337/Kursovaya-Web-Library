from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.db.models import Q, Count
from datetime import timedelta
from core.decorators import admin_required, reader_required
from .models import Loan, Fine, Notification
from books.models import Book, BookCopy
from readers.models import Reader

def find_reader(request):
    """Поиск читателя для выдачи"""
    query = request.GET.get('q', '')
    readers = []
    
    if query:
        readers = Reader.objects.filter(
            Q(last_name__icontains=query) |
            Q(first_name__icontains=query) |
            Q(email__icontains=query) |
            Q(library_card__card_number__icontains=query)
        ).filter(is_active=True).select_related('library_card')[:10]
    
    return render(request, 'loans/find_reader.html', {'readers': readers})

def find_book(request):
    """Поиск книги для выдачи"""
    query = request.GET.get('q', '')
    books = []
    
    if query:
        books = Book.objects.filter(
            Q(title__icontains=query) |
            Q(author__icontains=query) |
            Q(isbn__icontains=query)
        ).annotate(
            available_copies_count=Count('bookcopy', filter=Q(bookcopy__status='available'))
        )[:10]
    
    return render(request, 'loans/find_book.html', {'books': books})

def available_copies(request, book_pk):
    """Доступные экземпляры книги"""
    book = get_object_or_404(Book, pk=book_pk)
    available = book.bookcopy_set.filter(status='available')
    
    return render(request, 'loans/available_copies.html', {
        'book': book,
        'copies': available,
    })
# ============== ФУНКЦИИ ДЛЯ АДМИНА ==============

@admin_required
def loan_list(request):
    """Список всех выдач - ТОЛЬКО ДЛЯ АДМИНА"""
    loans = Loan.objects.all().select_related('reader', 'copy__book').order_by('-loan_date')
    
    # Фильтрация по статусу
    status = request.GET.get('status')
    if status == 'active':
        loans = loans.filter(return_date__isnull=True)
    elif status == 'overdue':
        loans = loans.filter(
            return_date__isnull=True,
            due_date__lt=timezone.now().date()
        )
    elif status == 'returned':
        loans = loans.filter(return_date__isnull=False)
    
    context = {
        'loans': loans,
        'status': status,
    }
    return render(request, 'loans/loan_list.html', context)


@admin_required
def loan_detail(request, pk):
    """Детальная информация о выдаче - ТОЛЬКО ДЛЯ АДМИНА"""
    loan = get_object_or_404(Loan, pk=pk)
    
    context = {
        'loan': loan,
        'is_overdue': loan.is_overdue(),
        'days_overdue': loan.days_overdue(),
        'fine': hasattr(loan, 'fine') and loan.fine,
    }
    return render(request, 'loans/loan_detail.html', context)


@admin_required
def loan_create(request):
    """Оформление новой выдачи - ТОЛЬКО ДЛЯ АДМИНА"""
    if request.method == 'POST':
        reader_id = request.POST.get('reader_id')
        copy_id = request.POST.get('copy_id')
        due_date = request.POST.get('due_date')
        
        try:
            reader = Reader.objects.get(pk=reader_id)
            copy = BookCopy.objects.get(pk=copy_id)
            
            if not reader.is_active:
                messages.error(request, 'Читатель не активен')
                return redirect('loans:loan_create')
            
            if copy.status != 'available':
                messages.error(request, 'Экземпляр книги недоступен')
                return redirect('loans:loan_create')
            
            if due_date:
                due_date = timezone.datetime.strptime(due_date, '%Y-%m-%d').date()
            else:
                due_date = timezone.now().date() + timedelta(days=14)
            
            loan = Loan.objects.create(
                copy=copy,
                reader=reader,
                loan_date=timezone.now().date(),
                due_date=due_date,
                status='active'
            )
            
            messages.success(request, f'Книга выдана читателю {reader.get_full_name()}')
            return redirect('loans:loan_detail', pk=loan.pk)
            
        except Reader.DoesNotExist:
            messages.error(request, 'Читатель не найден')
        except BookCopy.DoesNotExist:
            messages.error(request, 'Экземпляр книги не найден')
        except Exception as e:
            messages.error(request, f'Ошибка: {str(e)}')
    
    readers = Reader.objects.filter(is_active=True)
    available_copies = BookCopy.objects.filter(status='available').select_related('book')
    
    context = {
        'readers': readers,
        'available_copies': available_copies,
        'default_due_date': timezone.now().date() + timedelta(days=14),
    }
    return render(request, 'loans/loan_form.html', context)


@admin_required
def loan_return(request, pk):
    """Оформление возврата книги - ТОЛЬКО ДЛЯ АДМИНА"""
    loan = get_object_or_404(Loan, pk=pk, return_date__isnull=True)
    
    if request.method == 'POST':
        return_date = request.POST.get('return_date', timezone.now().date())
        condition = request.POST.get('condition', 'good')
        
        if isinstance(return_date, str):
            return_date = timezone.datetime.strptime(return_date, '%Y-%m-%d').date()
        
        loan.return_date = return_date
        loan.save()
        
        if return_date > loan.due_date:
            fine_amount = loan.calculate_fine()
            Fine.objects.create(
                loan=loan,
                amount=fine_amount,
                reason='overdue'
            )
            messages.warning(request, f'Книга возвращена с просрочкой. Штраф: {fine_amount} руб.')
        else:
            messages.success(request, 'Книга успешно возвращена')
        
        return redirect('loans:loan_detail', pk=loan.pk)
    
    context = {
        'loan': loan,
        'today': timezone.now().date(),
        'is_overdue': loan.is_overdue(),
        'days_overdue': loan.days_overdue(),
    }
    return render(request, 'loans/loan_return.html', context)


@admin_required
def loan_renew(request, pk):
    """Продление срока выдачи - ТОЛЬКО ДЛЯ АДМИНА"""
    loan = get_object_or_404(Loan, pk=pk, return_date__isnull=True)
    
    if request.method == 'POST':
        new_due_date = request.POST.get('new_due_date')
        
        if new_due_date:
            loan.due_date = timezone.datetime.strptime(new_due_date, '%Y-%m-%d').date()
        else:
            loan.due_date += timedelta(days=14)
        
        loan.save()
        messages.success(request, f'Срок продлен до {loan.due_date.strftime("%d.%m.%Y")}')
        return redirect('loans:loan_detail', pk=loan.pk)
    
    context = {
        'loan': loan,
        'max_due_date': loan.due_date + timedelta(days=30),
    }
    return render(request, 'loans/loan_renew.html', context)


@admin_required
def overdue_loans(request):
    """Список просроченных выдач - ТОЛЬКО ДЛЯ АДМИНА"""
    overdue = Loan.objects.filter(
        return_date__isnull=True,
        due_date__lt=timezone.now().date()
    ).select_related('reader', 'copy__book')
    
    context = {
        'loans': overdue,
        'count': overdue.count(),
    }
    return render(request, 'loans/overdue_loans.html', context)


# ============== ФУНКЦИИ ДЛЯ ЧИТАТЕЛЕЙ ==============

@reader_required
def reader_loans(request):
    """Свои выдачи - ТОЛЬКО ДЛЯ ЧИТАТЕЛЯ"""
    reader = request.user.reader
    
    active_loans = reader.loan_set.filter(return_date__isnull=True).select_related('copy__book')
    returned_loans = reader.loan_set.filter(return_date__isnull=False).select_related('copy__book').order_by('-return_date')[:20]
    
    context = {
        'active_loans': active_loans,
        'returned_loans': returned_loans,
        'active_count': active_loans.count(),
        'overdue_count': active_loans.filter(due_date__lt=timezone.now().date()).count(),
    }
    return render(request, 'loans/reader_loans.html', context)


@reader_required
def notification_list(request):
    """Список уведомлений читателя - ТОЛЬКО ДЛЯ ЧИТАТЕЛЯ"""
    reader = request.user.reader
    notifications = Notification.objects.filter(recipient=reader).order_by('-created_at')
    unread_count = notifications.filter(is_read=False).count()
    
    context = {
        'notifications': notifications,
        'unread_count': unread_count,
    }
    return render(request, 'loans/notification_list.html', context)


@reader_required
def notification_detail(request, pk):
    """Детальный просмотр уведомления - ТОЛЬКО ДЛЯ ЧИТАТЕЛЯ"""
    reader = request.user.reader
    notification = get_object_or_404(Notification, pk=pk, recipient=reader)
    
    if not notification.is_read:
        notification.is_read = True
        notification.read_at = timezone.now()
        notification.save()
    
    context = {
        'notification': notification
    }
    return render(request, 'loans/notification_detail.html', context)


@reader_required
def mark_all_notifications_read(request):
    """Отметить все уведомления как прочитанные - ТОЛЬКО ДЛЯ ЧИТАТЕЛЯ"""
    reader = request.user.reader
    Notification.objects.filter(recipient=reader, is_read=False).update(
        is_read=True,
        read_at=timezone.now()
    )
    messages.success(request, 'Все уведомления отмечены как прочитанные')
    return redirect('loans:notification_list')