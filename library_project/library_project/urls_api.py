from django.urls import path, include
from rest_framework.routers import DefaultRouter
from books.views_api import BookViewSet, BookCopyViewSet  # Оба импортированы
from readers.views_api import ReaderViewSet, LibraryCardViewSet
from loans.views_api import LoanViewSet, FineViewSet, NotificationViewSet

# Создаем роутер
router = DefaultRouter()

# Регистрируем ViewSet'ы
router.register(r'books', BookViewSet, basename='book')
router.register(r'book-copies', BookCopyViewSet, basename='bookcopy')  # Теперь работает
router.register(r'readers', ReaderViewSet, basename='reader')
router.register(r'library-cards', LibraryCardViewSet, basename='librarycard')
router.register(r'loans', LoanViewSet, basename='loan')
router.register(r'fines', FineViewSet, basename='fine')
router.register(r'notifications', NotificationViewSet, basename='notification')

# Схема URL-адресов API
urlpatterns = [
    path('', include(router.urls)),
    path('auth/', include('rest_framework.urls')),  # Login/Logout для API браузера
]