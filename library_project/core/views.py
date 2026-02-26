from django.shortcuts import render
from django.db.models import Count, Sum, Avg, Q
from django.utils import timezone
from datetime import timedelta
import json

from books.models import Book, BookCopy
from readers.models import Reader
from loans.models import Loan, Fine

def home(request):
    """Главная страница со статистикой"""
    
    # Общая статистика
    total_books = Book.objects.count()
    total_copies = BookCopy.objects.count()
    available_copies = BookCopy.objects.filter(status='available').count()
    total_readers = Reader.objects.filter(is_active=True).count()
    
    # Статистика по выдачам
    active_loans = Loan.objects.filter(return_date__isnull=True).count()
    overdue_loans = Loan.objects.filter(
        return_date__isnull=True,
        due_date__lt=timezone.now().date()
    ).count()
    
    # Статистика за сегодня
    today = timezone.now().date()
    today_loans = Loan.objects.filter(loan_date=today).count()
    today_returns = Loan.objects.filter(return_date=today).count()
    
    # Статистика за неделю
    week_ago = today - timedelta(days=7)
    week_loans = Loan.objects.filter(loan_date__gte=week_ago).count()
    week_returns = Loan.objects.filter(return_date__gte=week_ago).count()
    
    # Популярные книги (топ-5) - ИСПРАВЛЕНО: bookcopy__loan вместо copies__loans
    popular_books = Book.objects.annotate(
        loan_count=Count('bookcopy__loan')
    ).order_by('-loan_count')[:5]
    
    # Активные читатели (топ-5 по количеству выдач) - ИСПРАВЛЕНО: loan вместо loans
    active_readers = Reader.objects.annotate(
        loan_count=Count('loan')
    ).order_by('-loan_count')[:5]
    
    # Должники (читатели с просрочками) - ИСПРАВЛЕНО: loan__ вместо loans__
    debtors = Reader.objects.filter(
        loan__return_date__isnull=True,
        loan__due_date__lt=today
    ).annotate(
        overdue_count=Count('loan'),
        total_debt=Sum('loan__fine__amount')
    ).distinct()[:5]
    
    # Статистика по жанрам
    genres_stats = Book.objects.exclude(genre='').values('genre').annotate(
        count=Count('id')
    ).order_by('-count')[:5]
    
    # Недавние выдачи
    recent_loans = Loan.objects.select_related(
        'reader', 'copy__book'
    ).order_by('-loan_date')[:5]
    
    # Статистика по штрафам
    total_fines = Fine.objects.filter(status='unpaid').aggregate(
        total=Sum('amount')
    )['total'] or 0
    
    paid_fines = Fine.objects.filter(status='paid').aggregate(
        total=Sum('paid_amount')
    )['total'] or 0
    
    # График выдач за последние 7 дней
    days = []
    loans_data = []
    returns_data = []
    
    for i in range(6, -1, -1):
        date = today - timedelta(days=i)
        days.append(date.strftime('%d.%m'))
        loans_data.append(Loan.objects.filter(loan_date=date).count())
        returns_data.append(Loan.objects.filter(return_date=date).count())
    
    # Проверка, является ли текущий пользователь читателем
    is_reader = False
    unread_notifications = 0
    
    if request.user.is_authenticated and hasattr(request.user, 'reader'):
        is_reader = True
        reader = request.user.reader
        unread_notifications = reader.notifications.filter(is_read=False).count()
    
    context = {
        # Основные показатели
        'total_books': total_books,
        'total_copies': total_copies,
        'available_copies': available_copies,
        'total_readers': total_readers,
        'active_loans': active_loans,
        'overdue_loans': overdue_loans,
        
        # Статистика за сегодня/неделю
        'today_loans': today_loans,
        'today_returns': today_returns,
        'week_loans': week_loans,
        'week_returns': week_returns,
        
        # Списки
        'popular_books': popular_books,
        'active_readers': active_readers,
        'debtors': debtors,
        'genres_stats': genres_stats,
        'recent_loans': recent_loans,
        
        # Штрафы
        'total_fines': total_fines,
        'paid_fines': paid_fines,
        
        # Данные для графиков
        'now': timezone.now(),
        'days': json.dumps(days),
        'loans_data': json.dumps(loans_data),
        'returns_data': json.dumps(returns_data),
        
        # Для шаблона base.html
        'is_reader': is_reader,
        'unread_notifications': unread_notifications,
    }
    
    return render(request, 'core/home.html', context)