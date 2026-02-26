from django.urls import path
from . import views

app_name = 'reports'

urlpatterns = [
    # Excel отчеты
    path('', views.index, name='index'),  # Главная страница отчетов
    path('books/excel/', views.books_report_excel, name='books_excel'),
    path('readers/excel/', views.readers_report_excel, name='readers_excel'),
    path('loans/excel/', views.loans_report_excel, name='loans_excel'),
    path('fines/excel/', views.fines_report_excel, name='fines_excel'),
    path('statistics/excel/', views.statistics_report_excel, name='statistics_excel'),
    
    # PDF отчеты
    path('books/pdf/', views.books_report_pdf, name='books_pdf'),
    path('readers/pdf/', views.readers_report_pdf, name='readers_pdf'),
    path('loans/pdf/', views.loans_report_pdf, name='loans_pdf'),
]