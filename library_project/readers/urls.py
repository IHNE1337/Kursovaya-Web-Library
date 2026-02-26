from django.urls import path
from . import views

app_name = 'readers'

urlpatterns = [
    # Публичные маршруты
    path('register/', views.reader_register, name='register'),
    
    # Маршруты для читателей
    path('cabinet/', views.personal_cabinet, name='personal_cabinet'),
    
    # Маршруты для админа
    path('', views.reader_list, name='reader_list'),
    path('<int:pk>/', views.reader_detail, name='reader_detail'),
    path('create/', views.reader_create, name='reader_create'),
    path('<int:pk>/edit/', views.reader_edit, name='reader_edit'),
    path('<int:pk>/toggle-active/', views.reader_toggle_active, name='reader_toggle_active'),
    path('<int:reader_pk>/block-card/', views.block_library_card, name='block_library_card'),
    path('<int:reader_pk>/unblock-card/', views.unblock_library_card, name='unblock_library_card'),
]