from rest_framework import viewsets, filters, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly
from django_filters.rest_framework import DjangoFilterBackend
from django.db.models import Q, Count
from .models import Reader, LibraryCard
from .serializers import (
    ReaderListSerializer, ReaderDetailSerializer,
    ReaderCreateUpdateSerializer, LibraryCardSerializer
)

class ReaderViewSet(viewsets.ModelViewSet):
    """
    ViewSet для работы с читателями
    """
    queryset = Reader.objects.annotate(
        active_loans_count=Count('loan', filter=Q(loan__return_date__isnull=True))
    )
    permission_classes = [IsAuthenticatedOrReadOnly]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['category', 'is_active']
    search_fields = ['last_name', 'first_name', 'email', 'phone']
    ordering_fields = ['last_name', 'first_name', 'registration_date']
    ordering = ['last_name', 'first_name']
    
    def get_serializer_class(self):
        if self.action == 'list':
            return ReaderListSerializer
        elif self.action in ['create', 'update', 'partial_update']:
            return ReaderCreateUpdateSerializer
        return ReaderDetailSerializer
    
    @action(detail=True, methods=['get'])
    def loans(self, request, pk=None):
        """Получить все выдачи читателя"""
        reader = self.get_object()
        from loans.serializers import LoanListSerializer
        
        active = reader.loan_set.filter(return_date__isnull=True)
        history = reader.loan_set.filter(return_date__isnull=False)[:10]
        
        return Response({
            'active': LoanListSerializer(active, many=True).data,
            'history': LoanListSerializer(history, many=True).data
        })
    
    @action(detail=True, methods=['get'])
    def fines(self, request, pk=None):
        """Получить все штрафы читателя"""
        reader = self.get_object()
        from loans.serializers import FineSerializer
        
        fines = reader.loan_set.filter(fine__isnull=False).values_list('fine', flat=True)
        from loans.models import Fine
        fines = Fine.objects.filter(id__in=fines)
        
        serializer = FineSerializer(fines, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated])
    def me(self, request):
        """Получить информацию о текущем читателе"""
        try:
            reader = request.user.reader
            serializer = self.get_serializer(reader)
            return Response(serializer.data)
        except Reader.DoesNotExist:
            return Response(
                {'error': 'Профиль читателя не найден'},
                status=status.HTTP_404_NOT_FOUND
            )


class LibraryCardViewSet(viewsets.ModelViewSet):
    """
    ViewSet для работы с читательскими билетами
    """
    queryset = LibraryCard.objects.all()
    serializer_class = LibraryCardSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [filters.SearchFilter]
    search_fields = ['card_number']