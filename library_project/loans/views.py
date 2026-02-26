from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.db.models import Q, Count
from datetime import timedelta
from .models import Loan, Fine, Notification
from books.models import Book, BookCopy
from readers.models import Reader
from .notifications import get_unread_notifications_count, get_reader_notifications
from datetime import datetime, timedelta

# ============== ФУНКЦИИ ДЛЯ ПОИСКА ==============

@login_required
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
    
    return render(request, 'loans/find_reader.html', {'readers': readers, 'query': query})


@login_required
def find_book(request):
    """Поиск книги для выдачи"""
    query = request.GET.get('q', '')
    books = []
    
    if query:
        # Используем уникальное имя для аннотации
        books = Book.objects.filter(
            Q(title__icontains=query) |
            Q(author__icontains=query) |
            Q(isbn__icontains=query)
        ).annotate(
            available_copies_count=Count('bookcopy', filter=Q(bookcopy__status='available'))
        )[:10]
    
    return render(request, 'loans/find_book.html', {'books': books, 'query': query})


@login_required
def available_copies(request, book_pk):
    """Доступные экземпляры книги"""
    book = get_object_or_404(Book, pk=book_pk)
    available = book.bookcopy_set.filter(status='available')
    
    return render(request, 'loans/available_copies.html', {
        'book': book,
        'copies': available,
        'count': available.count(),
    })


# ============== ФУНКЦИИ ДЛЯ ВЫДАЧ ==============

@login_required
def loan_list(request):
    """Список всех выдач"""
    # Фильтрация по статусу
    status = request.GET.get('status', 'active')
    
    if status == 'active':
        loans = Loan.objects.filter(return_date__isnull=True)
    elif status == 'overdue':
        loans = Loan.objects.filter(
            return_date__isnull=True,
            due_date__lt=timezone.now().date()
        )
    elif status == 'returned':
        loans = Loan.objects.filter(return_date__isnull=False)
    else:
        loans = Loan.objects.all()
    
    # Поиск
    query = request.GET.get('q')
    if query:
        loans = loans.filter(
            Q(reader__last_name__icontains=query) |
            Q(reader__first_name__icontains=query) |
            Q(copy__book__title__icontains=query) |
            Q(copy__book__author__icontains=query)
        )
    
    # Сортировка
    loans = loans.order_by('-loan_date').select_related('reader', 'copy__book', 'fine')
    
    # Статистика
    active_count = Loan.objects.filter(return_date__isnull=True).count()
    overdue_count = Loan.objects.filter(
        return_date__isnull=True,
        due_date__lt=timezone.now().date()
    ).count()
    returned_count = Loan.objects.filter(return_date__isnull=False).count()
    total_count = Loan.objects.count()
    
    context = {
        'loans': loans,
        'status': status,
        'query': query,
        'active_count': active_count,
        'overdue_count': overdue_count,
        'returned_count': returned_count,
        'total_count': total_count,
        'now': timezone.now(),
    }
    return render(request, 'loans/loan_list.html', context)


@login_required
def loan_detail(request, pk):
    """Детальная информация о выдаче"""
    loan = get_object_or_404(Loan, pk=pk)
    
    context = {
        'loan': loan,
        'is_overdue': loan.is_overdue(),
        'days_overdue': loan.days_overdue(),
        'fine': hasattr(loan, 'fine') and loan.fine,
    }
    return render(request, 'loans/loan_detail.html', context)


@login_required
def loan_create(request):
    """Оформление новой выдачи"""
    if request.method == 'POST':
        reader_id = request.POST.get('reader_id')
        copy_id = request.POST.get('copy_id')
        due_date_str = request.POST.get('due_date')
        
        try:
            reader = Reader.objects.get(pk=reader_id)
            copy = BookCopy.objects.get(pk=copy_id)
            
            # Проверки
            if not reader.is_active:
                messages.error(request, 'Читатель не активен')
                return redirect('loans:loan_create')
            
            if copy.status != 'available':
                messages.error(request, 'Экземпляр книги недоступен')
                return redirect('loans:loan_create')
            
            # Проверка на задолженности
            if reader.loan_set.filter(return_date__isnull=True, due_date__lt=timezone.now().date()).exists():
                messages.warning(request, 'У читателя есть просроченные книги')
            
            # Обработка даты возврата
            if due_date_str:
                # Преобразуем строку в объект date
                due_date = datetime.strptime(due_date_str, '%Y-%m-%d').date()
            else:
                # Если дата не указана, устанавливаем по умолчанию
                if reader.category == 'teacher':
                    due_date = timezone.now().date() + timedelta(days=30)
                else:
                    due_date = timezone.now().date() + timedelta(days=14)
            
            # Создание выдачи (без librarian)
            loan = Loan.objects.create(
                copy=copy,
                reader=reader,
                loan_date=timezone.now().date(),
                due_date=due_date,
                status='active'
            )
            
            # Обновляем статус экземпляра
            copy.status = 'borrowed'
            copy.save()
            
            messages.success(request, f'Книга выдана читателю {reader.get_full_name()}')
            return redirect('loans:loan_detail', pk=loan.pk)
            
        except Reader.DoesNotExist:
            messages.error(request, 'Читатель не найден')
        except BookCopy.DoesNotExist:
            messages.error(request, 'Экземпляр книги не найден')
        except ValueError as e:
            messages.error(request, f'Неверный формат даты: {str(e)}')
        except Exception as e:
            messages.error(request, f'Ошибка при создании выдачи: {str(e)}')
    
    # GET запрос - показываем форму
    readers = Reader.objects.filter(is_active=True)
    available_copies = BookCopy.objects.filter(status='available').select_related('book')
    
    # Если указан конкретный читатель
    reader_id = request.GET.get('reader')
    selected_reader = None
    if reader_id:
        try:
            selected_reader = Reader.objects.get(pk=reader_id)
        except Reader.DoesNotExist:
            pass
    
    context = {
        'readers': readers,
        'available_copies': available_copies,
        'default_due_date': timezone.now().date() + timedelta(days=14),
        'selected_reader': selected_reader,
    }
    return render(request, 'loans/loan_form.html', context)


@login_required
def loan_return(request, pk):
    """Оформление возврата книги"""
    loan = get_object_or_404(Loan, pk=pk, return_date__isnull=True)
    
    if request.method == 'POST':
        return_date = request.POST.get('return_date', timezone.now().date())
        condition = request.POST.get('condition', 'good')
        notes = request.POST.get('notes', '')
        
        try:
            # Обновление выдачи
            loan.return_date = return_date
            loan.notes = notes
            loan.save()
            
            # Обновление состояния экземпляра
            copy = loan.copy
            if condition != copy.condition:
                copy.condition = condition
            copy.status = 'available'
            copy.save()
            
            # Расчет штрафа при просрочке
            if return_date > loan.due_date:
                days_overdue = (return_date - loan.due_date).days
                fine_amount = days_overdue * 10  # 10 рублей в день
                
                fine = Fine.objects.create(
                    loan=loan,
                    amount=fine_amount,
                    reason='overdue',
                    notes=f'Просрочка {days_overdue} дней'
                )
                
                # Создаем уведомление о штрафе
                Notification.objects.create(
                    recipient=loan.reader,
                    notification_type='fine',
                    title='Начислен штраф за просрочку',
                    message=(
                        f'Уважаемый {loan.reader.get_full_name()}!\n\n'
                        f'За просрочку возврата книги "{loan.copy.book.title}" '
                        f'вам начислен штраф в размере {fine_amount} руб.'
                    ),
                    related_fine=fine
                )
                
                messages.warning(request, f'Книга возвращена с просрочкой. Начислен штраф: {fine_amount} руб.')
            else:
                messages.success(request, 'Книга успешно возвращена')
            
            return redirect('loans:loan_detail', pk=loan.pk)
            
        except Exception as e:
            messages.error(request, f'Ошибка при возврате: {str(e)}')
    
    context = {
        'loan': loan,
        'today': timezone.now().date(),
        'is_overdue': loan.is_overdue(),
        'days_overdue': loan.days_overdue(),
        'fine_amount': loan.days_overdue() * 10 if loan.is_overdue() else 0,
    }
    return render(request, 'loans/loan_return.html', context)


@login_required
def loan_renew(request, pk):
    """Продление срока выдачи"""
    loan = get_object_or_404(Loan, pk=pk, return_date__isnull=True)
    
    if request.method == 'POST':
        try:
            new_due_date = request.POST.get('new_due_date')
            
            if new_due_date:
                loan.due_date = new_due_date
                loan.save()
                messages.success(request, f'Срок продлен до {new_due_date}')
            else:
                # Продление на 14 дней по умолчанию
                loan.due_date += timedelta(days=14)
                loan.save()
                messages.success(request, f'Срок продлен до {loan.due_date.strftime("%d.%m.%Y")}')
            
            return redirect('loans:loan_detail', pk=loan.pk)
            
        except Exception as e:
            messages.error(request, f'Ошибка при продлении: {str(e)}')
    
    context = {
        'loan': loan,
        'max_due_date': loan.due_date + timedelta(days=30),
        'now': timezone.now().date(),
    }
    return render(request, 'loans/loan_renew.html', context)


@login_required
def overdue_loans(request):
    """Список просроченных выдач"""
    overdue = Loan.objects.filter(
        return_date__isnull=True,
        due_date__lt=timezone.now().date()
    ).select_related('reader', 'copy__book')
    
    context = {
        'loans': overdue,
        'count': overdue.count(),
        'today': timezone.now().date(),
    }
    return render(request, 'loans/overdue_loans.html', context)


@login_required
def reader_loans(request, reader_pk):
    """Все выдачи конкретного читателя"""
    reader = get_object_or_404(Reader, pk=reader_pk)
    
    active_loans = reader.loan_set.filter(return_date__isnull=True).select_related('copy__book')
    returned_loans = reader.loan_set.filter(return_date__isnull=False).select_related('copy__book').order_by('-return_date')[:20]
    
    context = {
        'reader': reader,
        'active_loans': active_loans,
        'returned_loans': returned_loans,
        'active_count': active_loans.count(),
        'overdue_count': active_loans.filter(due_date__lt=timezone.now().date()).count(),
    }
    return render(request, 'loans/reader_loans.html', context)


# ============== ФУНКЦИИ ДЛЯ УВЕДОМЛЕНИЙ ==============

@login_required
def notification_list(request):
    """Список уведомлений читателя"""
    try:
        reader = request.user.reader
        notifications = get_reader_notifications(reader)
        unread_count = get_unread_notifications_count(reader)
        
        context = {
            'notifications': notifications,
            'unread_count': unread_count,
        }
        return render(request, 'loans/notification_list.html', context)
    
    except Reader.DoesNotExist:
        messages.error(request, 'Профиль читателя не найден')
        return redirect('home')


@login_required
def notification_detail(request, pk):
    """Детальный просмотр уведомления"""
    try:
        reader = request.user.reader
        notification = get_object_or_404(Notification, pk=pk, recipient=reader)
        
        # Отмечаем как прочитанное
        if not notification.is_read:
            notification.is_read = True
            notification.read_at = timezone.now()
            notification.save()
        
        context = {
            'notification': notification
        }
        return render(request, 'loans/notification_detail.html', context)
    
    except Reader.DoesNotExist:
        messages.error(request, 'Профиль читателя не найден')
        return redirect('home')


@login_required
def mark_all_notifications_read(request):
    """Отметить все уведомления как прочитанные"""
    try:
        reader = request.user.reader
        Notification.objects.filter(recipient=reader, is_read=False).update(
            is_read=True,
            read_at=timezone.now()
        )
        messages.success(request, 'Все уведомления отмечены как прочитанные')
    except Reader.DoesNotExist:
        messages.error(request, 'Профиль читателя не найден')
    
    return redirect('loans:notification_list')


@login_required
def delete_notification(request, pk):
    """Удалить уведомление"""
    try:
        reader = request.user.reader
        notification = get_object_or_404(Notification, pk=pk, recipient=reader)
        
        if request.method == 'POST':
            notification.delete()
            messages.success(request, 'Уведомление удалено')
            return redirect('loans:notification_list')
        
        return render(request, 'loans/notification_confirm_delete.html', {
            'notification': notification
        })
    
    except Reader.DoesNotExist:
        messages.error(request, 'Профиль читателя не найден')
        return redirect('home')