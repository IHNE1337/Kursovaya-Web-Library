from rest_framework import serializers
from django.utils import timezone
from .models import Loan, Fine, Notification
from books.serializers import BookCopySerializer
# Убираем импорт readers.serializers сверху

class FineSerializer(serializers.ModelSerializer):
    """Сериализатор для штрафов"""
    remaining_amount = serializers.SerializerMethodField()
    
    class Meta:
        model = Fine
        fields = [
            'id', 'amount', 'reason', 'issued_date', 
            'paid_amount', 'paid_date', 'status', 'remaining_amount'
        ]
    
    def get_remaining_amount(self, obj):
        return obj.remaining_amount()


class LoanListSerializer(serializers.ModelSerializer):
    """Сериализатор для списка выдач"""
    reader_name = serializers.SerializerMethodField()
    book_title = serializers.CharField(source='copy.book.title', read_only=True)
    book_author = serializers.CharField(source='copy.book.author', read_only=True)
    
    class Meta:
        model = Loan
        fields = [
            'id', 'reader_name', 'book_title', 'book_author',
            'loan_date', 'due_date', 'return_date', 'status'
        ]
    
    def get_reader_name(self, obj):
        return obj.reader.get_full_name()


class LoanDetailSerializer(serializers.ModelSerializer):
    """Сериализатор для детальной информации о выдаче"""
    reader = serializers.SerializerMethodField()
    copy = BookCopySerializer(read_only=True)
    fine = FineSerializer(read_only=True)
    days_overdue = serializers.SerializerMethodField()
    is_overdue = serializers.SerializerMethodField()
    
    class Meta:
        model = Loan
        fields = [
            'id', 'reader', 'copy', 'loan_date', 'due_date',
            'return_date', 'status', 'is_overdue', 'days_overdue', 'fine'
        ]
    
    def get_reader(self, obj):
        # Импортируем здесь, внутри метода
        from readers.serializers import ReaderListSerializer
        return ReaderListSerializer(obj.reader, context=self.context).data
    
    def get_is_overdue(self, obj):
        return obj.is_overdue()
    
    def get_days_overdue(self, obj):
        return obj.days_overdue()


class LoanCreateSerializer(serializers.ModelSerializer):
    """Сериализатор для создания выдачи"""
    
    class Meta:
        model = Loan
        fields = ['reader', 'copy', 'due_date']
    
    def validate(self, data):
        """Валидация данных перед созданием"""
        reader = data.get('reader')
        copy = data.get('copy')
        
        if not reader.is_active:
            raise serializers.ValidationError("Читатель не активен")
        
        if copy.status != 'available':
            raise serializers.ValidationError("Экземпляр книги недоступен")
        
        if reader.loan_set.filter(return_date__isnull=True, due_date__lt=timezone.now().date()).exists():
            raise serializers.ValidationError("У читателя есть просроченные книги")
        
        return data


class NotificationSerializer(serializers.ModelSerializer):
    """Сериализатор для уведомлений"""
    notification_type_display = serializers.CharField(source='get_notification_type_display', read_only=True)
    
    class Meta:
        model = Notification
        fields = [
            'id', 'notification_type', 'notification_type_display',
            'title', 'message', 'is_read', 'created_at', 'read_at'
        ]