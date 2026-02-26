from django.urls import path
from . import views

app_name = 'books'

urlpatterns = [
    path('', views.book_list, name='book_list'),
    path('<int:pk>/', views.book_detail, name='book_detail'),
    path('create/', views.book_create, name='book_create'),  # Этот маршрут должен быть
    path('<int:pk>/edit/', views.book_edit, name='book_edit'),
    path('<int:book_pk>/add-copy/', views.add_book_copy, name='add_book_copy'),
    path('copy/<int:copy_pk>/edit/', views.edit_book_copy, name='edit_book_copy'),
    path('copy/<int:copy_pk>/delete/', views.delete_book_copy, name='delete_book_copy'),
    path('<int:book_pk>/add-review/', views.add_review, name='add_review'),
    path('review/<int:review_pk>/edit/', views.edit_review, name='edit_review'),
    path('review/<int:review_pk>/delete/', views.delete_review, name='delete_review'),
]