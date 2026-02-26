from rest_framework import viewsets, filters, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticatedOrReadOnly, IsAuthenticated
from django_filters.rest_framework import DjangoFilterBackend
from django.db.models import Q, Avg, Count
from .models import Book, BookCopy, Review
from .serializers import (
    BookListSerializer, BookDetailSerializer, 
    BookCreateUpdateSerializer, BookCopySerializer,
    ReviewSerializer
)

class BookViewSet(viewsets.ModelViewSet):
    """
    ViewSet для работы с книгами
    """
    queryset = Book.objects.annotate(
        available_copies_count=Count('bookcopy', filter=Q(bookcopy__status='available')),
        average_rating_value=Avg('review__rating')
    )
    permission_classes = [IsAuthenticatedOrReadOnly]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['genre', 'publication_year']  # Убрали 'language'
    search_fields = ['title', 'author', 'isbn', 'publisher']
    ordering_fields = ['title', 'author', 'publication_year', 'created_at']
    ordering = ['title']
    
    def get_serializer_class(self):
        """Выбор сериализатора в зависимости от действия"""
        if self.action == 'list':
            return BookListSerializer
        elif self.action in ['create', 'update', 'partial_update']:
            return BookCreateUpdateSerializer
        return BookDetailSerializer
    
    @action(detail=True, methods=['get'])
    def copies(self, request, pk=None):
        """Получить все экземпляры книги"""
        book = self.get_object()
        copies = book.bookcopy_set.all()
        serializer = BookCopySerializer(copies, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['get'])
    def reviews(self, request, pk=None):
        """Получить все отзывы на книгу"""
        book = self.get_object()
        reviews = book.review_set.all()
        serializer = ReviewSerializer(reviews, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def add_review(self, request, pk=None):
        """Добавить отзыв на книгу"""
        book = self.get_object()
        reader = request.user.reader
        
        # Проверяем, не оставлял ли уже отзыв
        if book.review_set.filter(reader=reader).exists():
            return Response(
                {'error': 'Вы уже оставляли отзыв на эту книгу'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        serializer = ReviewSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(book=book, reader=reader)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# ДОБАВЛЯЕМ ЭТОТ КЛАСС
class BookCopyViewSet(viewsets.ModelViewSet):
    """
    ViewSet для работы с экземплярами книг
    """
    queryset = BookCopy.objects.all()
    serializer_class = BookCopySerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['status', 'condition', 'book']
    search_fields = ['inventory_number', 'barcode']
    
    def get_queryset(self):
        """Фильтрация по книге, если указан параметр book_id"""
        queryset = super().get_queryset()
        book_id = self.request.query_params.get('book')
        if book_id:
            queryset = queryset.filter(book_id=book_id)
        return queryset
    
    @action(detail=False, methods=['get'])
    def available(self, request):
        """Получить все доступные экземпляры"""
        copies = self.get_queryset().filter(status='available')
        serializer = self.get_serializer(copies, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def mark_lost(self, request, pk=None):
        """Отметить экземпляр как утерянный"""
        copy = self.get_object()
        copy.status = 'lost'
        copy.save()
        serializer = self.get_serializer(copy)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def mark_written_off(self, request, pk=None):
        """Отметить экземпляр как списанный"""
        copy = self.get_object()
        copy.status = 'written_off'
        copy.save()
        serializer = self.get_serializer(copy)
        return Response(serializer.data)