from django.utils import timezone
from django.db import models  # ВАЖНО: добавляем этот импорт!
from datetime import timedelta
from .models import Loan, Notification, Fine
from readers.models import Reader

def check_overdue_loans():
    """Проверка просроченных выдач и создание уведомлений"""
    today = timezone.now().date()
    
    # Находим все просроченные выдачи
    overdue_loans = Loan.objects.filter(
        return_date__isnull=True,
        due_date__lt=today,
        status__in=['active', 'overdue']
    )
    
    notifications_created = 0
    
    for loan in overdue_loans:
        # Проверяем, не отправляли ли уже уведомление сегодня
        existing = Notification.objects.filter(
            recipient=loan.reader,
            notification_type='overdue',
            related_loan=loan,
            created_at__date=today
        ).exists()
        
        if not existing:
            days = (today - loan.due_date).days
            
            # Создаем уведомление
            Notification.objects.create(
                recipient=loan.reader,
                notification_type='overdue',
                title='Просрочка возврата книги',
                message=(
                    f'Уважаемый {loan.reader.get_full_name()}!\n\n'
                    f'Напоминаем, что вы должны были вернуть книгу '
                    f'"{loan.copy.book.title}" еще {loan.due_date.strftime("%d.%m.%Y")}.\n'
                    f'Просрочка составляет {days} дней.\n'
                    f'Пожалуйста, верните книгу как можно скорее.\n\n'
                    f'С уважением, Библиотека'
                ),
                related_loan=loan
            )
            notifications_created += 1
    
    return notifications_created


def check_due_soon_loans():
    """Проверка выдач, у которых скоро истекает срок"""
    today = timezone.now().date()
    warning_date = today + timedelta(days=3)  # За 3 дня до срока
    
    due_soon_loans = Loan.objects.filter(
        return_date__isnull=True,
        due_date=warning_date,
        status='active'
    )
    
    notifications_created = 0
    
    for loan in due_soon_loans:
        # Проверяем, не отправляли ли уже уведомление
        existing = Notification.objects.filter(
            recipient=loan.reader,
            notification_type='due_soon',
            related_loan=loan,
            created_at__date=today
        ).exists()
        
        if not existing:
            Notification.objects.create(
                recipient=loan.reader,
                notification_type='due_soon',
                title='Скоро срок возврата книги',
                message=(
                    f'Уважаемый {loan.reader.get_full_name()}!\n\n'
                    f'Напоминаем, что срок возврата книги '
                    f'"{loan.copy.book.title}" истекает '
                    f'{loan.due_date.strftime("%d.%m.%Y")} (через 3 дня).\n'
                    f'Пожалуйста, верните книгу вовремя или продлите срок.\n\n'
                    f'С уважением, Библиотека'
                ),
                related_loan=loan
            )
            notifications_created += 1
    
    return notifications_created


def check_fines():
    """Проверка неоплаченных штрафов"""
    today = timezone.now().date()
    
    # Используем models.F('amount') для сравнения с полем БД
    unpaid_fines = Fine.objects.filter(
        status='unpaid',
        paid_amount__lt=models.F('amount')  # Теперь models импортирован
    )
    
    notifications_created = 0
    
    for fine in unpaid_fines:
        # Проверяем, не отправляли ли уведомление за последние 7 дней
        week_ago = today - timedelta(days=7)
        existing = Notification.objects.filter(
            recipient=fine.loan.reader,
            notification_type='fine',
            related_fine=fine,
            created_at__date__gte=week_ago
        ).exists()
        
        if not existing:
            remaining = fine.remaining_amount()
            Notification.objects.create(
                recipient=fine.loan.reader,
                notification_type='fine',
                title='Неоплаченный штраф',
                message=(
                    f'Уважаемый {fine.loan.reader.get_full_name()}!\n\n'
                    f'У вас имеется неоплаченный штраф в размере {fine.amount} руб.\n'
                    f'Причина: {fine.get_reason_display()}\n'
                    f'Остаток к оплате: {remaining} руб.\n\n'
                    f'Пожалуйста, оплатите штраф в ближайшее время.\n\n'
                    f'С уважением, Библиотека'
                ),
                related_fine=fine
            )
            notifications_created += 1
    
    return notifications_created


def get_unread_notifications_count(reader):
    """Получить количество непрочитанных уведомлений для читателя"""
    return Notification.objects.filter(recipient=reader, is_read=False).count()


def get_reader_notifications(reader, limit=20):
    """Получить уведомления читателя"""
    return Notification.objects.filter(recipient=reader).order_by('-created_at')[:limit]