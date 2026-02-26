from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.contrib.admin.views.decorators import staff_member_required
from django.http import HttpResponse
from django.db.models import Count, Sum, Avg, Q
from django.utils import timezone
from datetime import timedelta
import csv
import io

from books.models import Book, BookCopy, Review
from readers.models import Reader
from loans.models import Loan, Fine
from .utils import generate_excel_file, generate_pdf_report


@staff_member_required
def books_report_excel(request):
    """Отчет по книгам в Excel"""
    # Получаем данные - ИСПРАВЛЕНО: переименованы аннотации
    books = Book.objects.annotate(
        total_copies_count=Count('bookcopy'),  # Изменено с total_copies
        available_copies_count=Count('bookcopy', filter=Q(bookcopy__status='available')),  # Изменено
        borrowed_copies_count=Count('bookcopy', filter=Q(bookcopy__status='borrowed')),  # Изменено
        reviews_count=Count('review'),
        avg_rating=Avg('review__rating')
    ).order_by('title')
    
    # Подготавливаем данные для Excel
    data = []
    headers = ['ID', 'ISBN', 'Название', 'Автор', 'Жанр', 'Год', 'Всего экз.', 'Доступно', 'Выдано', 'Отзывов', 'Рейтинг']
    
    for book in books:
        data.append([
            book.id,
            book.isbn or '-',
            book.title,
            book.author,
            book.genre or '-',
            book.publication_year or '-',
            book.total_copies_count,  # Изменено
            book.available_copies_count,  # Изменено
            book.borrowed_copies_count,  # Изменено
            book.reviews_count,
            round(book.avg_rating, 1) if book.avg_rating else '-',
        ])
    
    return generate_excel_file(data, headers, 'Книги', 'books_report')


@staff_member_required
def readers_report_excel(request):
    """Отчет по читателям в Excel"""
    readers = Reader.objects.annotate(
        total_loans=Count('loan'),
        active_loans=Count('loan', filter=Q(loan__return_date__isnull=True)),
        overdue_loans=Count('loan', filter=Q(
            loan__return_date__isnull=True,
            loan__due_date__lt=timezone.now().date()
        )),
        total_fines=Sum('loan__fine__amount')
    ).order_by('last_name', 'first_name')
    
    data = []
    headers = ['ID', 'ФИО', 'Email', 'Телефон', 'Категория', 'Дата рег.', 'Всего выдач', 'Активных', 'Просрочек', 'Штрафы']
    
    for reader in readers:
        data.append([
            reader.id,
            reader.get_full_name(),
            reader.email,
            reader.phone or '-',
            reader.get_category_display(),
            reader.registration_date.strftime('%d.%m.%Y'),
            reader.total_loans,
            reader.active_loans,
            reader.overdue_loans,
            f"{reader.total_fines or 0} ₽",
        ])
    
    return generate_excel_file(data, headers, 'Читатели', 'readers_report')


@staff_member_required
def loans_report_excel(request):
    """Отчет по выдачам в Excel"""
    loans = Loan.objects.select_related('reader', 'copy__book').order_by('-loan_date')
    
    data = []
    headers = ['ID', 'Читатель', 'Книга', 'Дата выдачи', 'Срок', 'Дата возврата', 'Статус']
    
    for loan in loans:
        data.append([
            loan.id,
            loan.reader.get_full_name(),
            loan.copy.book.title,
            loan.loan_date.strftime('%d.%m.%Y'),
            loan.due_date.strftime('%d.%m.%Y'),
            loan.return_date.strftime('%d.%m.%Y') if loan.return_date else '-',
            loan.get_status_display(),
        ])
    
    return generate_excel_file(data, headers, 'Выдачи', 'loans_report')


@staff_member_required
def fines_report_excel(request):
    """Отчет по штрафам в Excel"""
    fines = Fine.objects.select_related('loan__reader', 'loan__copy__book').order_by('-issued_date')
    
    data = []
    headers = ['ID', 'Читатель', 'Книга', 'Сумма', 'Причина', 'Оплачено', 'Остаток', 'Статус', 'Дата']
    
    for fine in fines:
        data.append([
            fine.id,
            fine.loan.reader.get_full_name(),
            fine.loan.copy.book.title,
            f"{fine.amount} ₽",
            fine.get_reason_display(),
            f"{fine.paid_amount} ₽",
            f"{fine.remaining_amount()} ₽",
            fine.get_status_display(),
            fine.issued_date.strftime('%d.%m.%Y'),
        ])
    
    return generate_excel_file(data, headers, 'Штрафы', 'fines_report')


@staff_member_required
def statistics_report_excel(request):
    """Статистический отчет в Excel"""
    today = timezone.now().date()
    week_ago = today - timedelta(days=7)
    month_ago = today - timedelta(days=30)
    
    # Общая статистика
    stats_data = []
    stats_headers = ['Показатель', 'Значение']
    
    stats_data.append(['Всего книг', Book.objects.count()])
    stats_data.append(['Всего экземпляров', BookCopy.objects.count()])
    stats_data.append(['Доступно экземпляров', BookCopy.objects.filter(status='available').count()])
    stats_data.append(['Всего читателей', Reader.objects.count()])
    stats_data.append(['Активных читателей', Reader.objects.filter(is_active=True).count()])
    stats_data.append(['Всего выдач', Loan.objects.count()])
    stats_data.append(['Активных выдач', Loan.objects.filter(return_date__isnull=True).count()])
    stats_data.append(['Просроченных выдач', Loan.objects.filter(return_date__isnull=True, due_date__lt=today).count()])
    stats_data.append(['Выдач за неделю', Loan.objects.filter(loan_date__gte=week_ago).count()])
    stats_data.append(['Выдач за месяц', Loan.objects.filter(loan_date__gte=month_ago).count()])
    stats_data.append(['Всего штрафов', Fine.objects.count()])
    stats_data.append(['Сумма штрафов', Fine.objects.aggregate(total=Sum('amount'))['total'] or 0])
    stats_data.append(['Оплачено штрафов', Fine.objects.filter(status='paid').aggregate(total=Sum('paid_amount'))['total'] or 0])
    
    return generate_excel_file(stats_data, stats_headers, 'Статистика', 'statistics_report')


@staff_member_required
def books_report_pdf(request):
    """Отчет по книгам в PDF"""
    books = Book.objects.annotate(
        total_copies=Count('bookcopy'),
        available_copies=Count('bookcopy', filter=Q(bookcopy__status='available')),
        avg_rating=Avg('review__rating')
    ).order_by('title')[:50]  # Ограничим 50 книгами для PDF
    
    headers = ['ID', 'Название', 'Автор', 'Жанр', 'Год', 'Всего', 'Доступно', 'Рейтинг']
    data = []
    
    for book in books:
        data.append([
            str(book.id),
            book.title[:40] + ('...' if len(book.title) > 40 else ''),
            book.author[:30] + ('...' if len(book.author) > 30 else ''),
            book.genre or '-',
            str(book.publication_year) if book.publication_year else '-',
            str(book.total_copies),
            str(book.available_copies),
            str(round(book.avg_rating, 1)) if book.avg_rating else '-',
        ])
    
    return generate_pdf_report(books, headers, data, 'Отчет по книгам', 'books_report')


@staff_member_required
def readers_report_pdf(request):
    """Отчет по читателям в PDF"""
    readers = Reader.objects.annotate(
        total_loans=Count('loan'),
        active_loans=Count('loan', filter=Q(loan__return_date__isnull=True))
    ).order_by('last_name', 'first_name')[:50]
    
    headers = ['ID', 'ФИО', 'Email', 'Категория', 'Всего выдач', 'Активных']
    data = []
    
    for reader in readers:
        data.append([
            str(reader.id),
            reader.get_full_name()[:40] + ('...' if len(reader.get_full_name()) > 40 else ''),
            reader.email,
            reader.get_category_display(),
            str(reader.total_loans),
            str(reader.active_loans),
        ])
    
    return generate_pdf_report(readers, headers, data, 'Отчет по читателям', 'readers_report')


@staff_member_required

def loans_report_pdf(request):
    """Отчет по выдачам в PDF"""
    loans = Loan.objects.select_related('reader', 'copy__book').order_by('-loan_date')[:50]
    
    headers = ['ID', 'Читатель', 'Книга', 'Дата выдачи', 'Срок', 'Статус']
    data = []
    
    for loan in loans:
        data.append([
            str(loan.id),
            loan.reader.get_full_name()[:30] + ('...' if len(loan.reader.get_full_name()) > 30 else ''),
            loan.copy.book.title[:30] + ('...' if len(loan.copy.book.title) > 30 else ''),
            loan.loan_date.strftime('%d.%m.%Y'),
            loan.due_date.strftime('%d.%m.%Y'),
            loan.get_status_display(),
        ])

    return generate_pdf_report(loans, headers, data, 'Отчет по выдачам', 'loans_report')

@staff_member_required
def index(request):
    """Главная страница отчетов"""
    return render(request, 'reports/index.html')