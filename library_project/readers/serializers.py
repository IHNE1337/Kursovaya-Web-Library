from rest_framework import serializers
from .models import Reader, LibraryCard
# Убираем импорт loans.serializers сверху

class LibraryCardSerializer(serializers.ModelSerializer):
    """Сериализатор для читательского билета"""
    
    class Meta:
        model = LibraryCard
        fields = ['id', 'card_number', 'issue_date', 'expiry_date', 'status']


class ReaderListSerializer(serializers.ModelSerializer):
    """Сериализатор для списка читателей"""
    
    class Meta:
        model = Reader
        fields = [
            'id', 'last_name', 'first_name', 'middle_name', 
            'email', 'phone', 'category', 'is_active'
        ]


class ReaderDetailSerializer(serializers.ModelSerializer):
    """Сериализатор для детальной информации о читателе"""
    library_card = LibraryCardSerializer(read_only=True)
    active_loans = serializers.SerializerMethodField()
    loan_history = serializers.SerializerMethodField()
    
    class Meta:
        model = Reader
        fields = [
            'id', 'last_name', 'first_name', 'middle_name', 'email',
            'phone', 'category', 'registration_date', 'is_active',
            'library_card', 'active_loans', 'loan_history'
        ]
    
    def get_active_loans(self, obj):
        # Импортируем здесь, внутри метода
        from loans.serializers import LoanListSerializer
        active_loans = obj.loan_set.filter(return_date__isnull=True)
        return LoanListSerializer(active_loans, many=True, context=self.context).data
    
    def get_loan_history(self, obj):
        # Импортируем здесь, внутри метода
        from loans.serializers import LoanListSerializer
        history = obj.loan_set.filter(return_date__isnull=False).order_by('-return_date')[:10]
        return LoanListSerializer(history, many=True, context=self.context).data


class ReaderCreateUpdateSerializer(serializers.ModelSerializer):
    """Сериализатор для создания/обновления читателя"""
    
    class Meta:
        model = Reader
        fields = [
            'last_name', 'first_name', 'middle_name', 'email',
            'phone', 'category', 'is_active'
        ]