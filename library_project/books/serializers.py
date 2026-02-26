from rest_framework import serializers
from .models import Book, BookCopy, Review

class BookCopySerializer(serializers.ModelSerializer):
    """Сериализатор для экземпляров книг"""
    
    class Meta:
        model = BookCopy
        fields = ['id', 'inventory_number', 'barcode', 'location', 'status', 'condition', 'added_date']


class ReviewSerializer(serializers.ModelSerializer):
    """Сериализатор для отзывов"""
    reader_name = serializers.CharField(source='reader.get_full_name', read_only=True)
    
    class Meta:
        model = Review
        fields = ['id', 'reader_name', 'rating', 'comment', 'review_date']


class BookListSerializer(serializers.ModelSerializer):
    """Сериализатор для списка книг (краткая информация)"""
    # Используем те же имена, что и в аннотациях
    available_copies = serializers.IntegerField(source='available_copies_count', read_only=True)
    average_rating = serializers.FloatField(source='average_rating_value', read_only=True)
    
    class Meta:
        model = Book
        fields = [
            'id', 'isbn', 'title', 'author', 'publisher', 
            'publication_year', 'genre', 'available_copies', 
            'average_rating', 'cover_image'
        ]


class BookDetailSerializer(serializers.ModelSerializer):
    """Сериализатор для детальной информации о книге"""
    copies = BookCopySerializer(many=True, read_only=True, source='bookcopy_set')
    reviews = ReviewSerializer(many=True, read_only=True, source='review_set')
    available_copies = serializers.IntegerField(source='available_copies_count', read_only=True)
    average_rating = serializers.FloatField(source='average_rating_value', read_only=True)
    
    class Meta:
        model = Book
        fields = [
            'id', 'isbn', 'title', 'author', 'publisher', 
            'publication_year', 'genre', 'description', 'page_count',
            'available_copies', 'average_rating', 'copies', 'reviews',
            'cover_image', 'created_at', 'updated_at'
        ]


class BookCreateUpdateSerializer(serializers.ModelSerializer):
    """Сериализатор для создания/обновления книг"""
    
    class Meta:
        model = Book
        fields = [
            'isbn', 'title', 'author', 'publisher', 'publication_year',
            'genre', 'description', 'page_count', 'cover_image'
        ]
    
    def validate_isbn(self, value):
        """Валидация ISBN"""
        if value and len(value) < 10:
            raise serializers.ValidationError("ISBN должен содержать минимум 10 символов")
        return value