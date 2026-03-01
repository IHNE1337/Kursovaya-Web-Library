from django.urls import path
from . import views

app_name = 'loans'

urlpatterns = [
    # Маршруты для читателей
    path('my-loans/', views.reader_loans, name='reader_loans'),
    path('notifications/', views.notification_list, name='notification_list'),
    path('notifications/<int:pk>/', views.notification_detail, name='notification_detail'),
    path('notifications/mark-all-read/', views.mark_all_notifications_read, name='mark_all_notifications_read'),
    
    # ВСПОМОГАТЕЛЬНЫЕ МАРШРУТЫ ДЛЯ ПОИСКА (ДОБАВЬТЕ ЭТИ СТРОКИ)
    path('find-reader/', views.find_reader, name='find_reader'),
    path('find-book/', views.find_book, name='find_book'),
    path('book/<int:book_pk>/copies/', views.available_copies, name='available_copies'),
    
    # Маршруты для админа
    path('', views.loan_list, name='loan_list'),
    path('<int:pk>/', views.loan_detail, name='loan_detail'),
    path('create/', views.loan_create, name='loan_create'),
    path('<int:pk>/return/', views.loan_return, name='loan_return'),
    path('<int:pk>/renew/', views.loan_renew, name='loan_renew'),
    path('overdue/', views.overdue_loans, name='overdue_loans'),
]