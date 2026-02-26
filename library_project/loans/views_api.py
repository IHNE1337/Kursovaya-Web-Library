from rest_framework import viewsets, filters, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django_filters.rest_framework import DjangoFilterBackend
from django.utils import timezone
from django.db.models import Q
from .models import Loan, Fine, Notification
from readers.models import Reader
from .serializers import (
    LoanListSerializer, LoanDetailSerializer,
    LoanCreateSerializer, FineSerializer,
    NotificationSerializer
)
from .notifications import check_overdue_loans, check_due_soon_loans

class LoanViewSet(viewsets.ModelViewSet):
    """
    ViewSet для работы с выдачами
    """
    queryset = Loan.objects.all()
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['status']
    search_fields = ['reader__last_name', 'reader__first_name', 'copy__book__title']
    ordering_fields = ['loan_date', 'due_date', 'return_date']
    ordering = ['-loan_date']
    
    def get_serializer_class(self):
        if self.action == 'list':
            return LoanListSerializer
        elif self.action == 'create':
            return LoanCreateSerializer
        return LoanDetailSerializer
    
    @action(detail=True, methods=['post'])
    def return_book(self, request, pk=None):
        """Возврат книги"""
        loan = self.get_object()
        
        if loan.return_date:
            return Response(
                {'error': 'Книга уже возвращена'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        return_date = request.data.get('return_date', timezone.now().date())
        condition = request.data.get('condition', 'good')
        
        # Обновляем выдачу
        loan.return_date = return_date
        loan.save()
        
        # Обновляем экземпляр
        copy = loan.copy
        copy.status = 'available'
        if condition != copy.condition:
            copy.condition = condition
        copy.save()
        
        # Создаем штраф если просрочка
        if return_date > loan.due_date:
            days = (return_date - loan.due_date).days
            fine = Fine.objects.create(
                loan=loan,
                amount=days * 10,
                reason='overdue'
            )
            
            serializer = FineSerializer(fine)
            return Response({
                'message': 'Книга возвращена с просрочкой',
                'fine': serializer.data
            })
        
        return Response({'message': 'Книга успешно возвращена'})
    
    @action(detail=True, methods=['post'])
    def renew(self, request, pk=None):
        """Продление срока выдачи"""
        loan = self.get_object()
        
        if loan.return_date:
            return Response(
                {'error': 'Книга уже возвращена'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if loan.is_overdue():
            return Response(
                {'error': 'Нельзя продлить просроченную книгу'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        days = request.data.get('days', 14)
        loan.due_date += timedelta(days=days)
        loan.save()
        
        serializer = self.get_serializer(loan)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def overdue(self, request):
        """Список просроченных выдач"""
        overdue = self.queryset.filter(
            return_date__isnull=True,
            due_date__lt=timezone.now().date()
        )
        serializer = self.get_serializer(overdue, many=True)
        return Response(serializer.data)


class FineViewSet(viewsets.ModelViewSet):
    """
    ViewSet для работы со штрафами
    """
    queryset = Fine.objects.all()
    serializer_class = FineSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['status', 'reason']
    
    @action(detail=True, methods=['post'])
    def pay(self, request, pk=None):
        """Оплата штрафа"""
        fine = self.get_object()
        
        if fine.status == 'paid':
            return Response(
                {'error': 'Штраф уже оплачен'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        amount = request.data.get('amount', fine.remaining_amount())
        
        if amount > fine.remaining_amount():
            return Response(
                {'error': 'Сумма превышает остаток'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        fine.paid_amount += amount
        if fine.paid_amount >= fine.amount:
            fine.status = 'paid'
            fine.paid_date = timezone.now().date()
        
        fine.save()
        
        serializer = self.get_serializer(fine)
        return Response(serializer.data)


class NotificationViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet для просмотра уведомлений (только чтение)
    """
    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        """Возвращает только уведомления текущего читателя"""
        try:
            reader = self.request.user.reader
            return Notification.objects.filter(recipient=reader)
        except Reader.DoesNotExist:
            return Notification.objects.none()
    
    @action(detail=True, methods=['post'])
    def mark_read(self, request, pk=None):
        """Отметить уведомление как прочитанное"""
        notification = self.get_object()
        notification.is_read = True
        notification.read_at = timezone.now()
        notification.save()
        return Response({'status': 'marked as read'})
    
    @action(detail=False, methods=['post'])
    def mark_all_read(self, request):
        """Отметить все уведомления как прочитанные"""
        try:
            reader = request.user.reader
            Notification.objects.filter(recipient=reader, is_read=False).update(
                is_read=True,
                read_at=timezone.now()
            )
            return Response({'status': 'all marked as read'})
        except Reader.DoesNotExist:
            return Response(
                {'error': 'Reader not found'},
                status=status.HTTP_404_NOT_FOUND
            )
    
    @action(detail=False, methods=['get'])
    def unread_count(self, request):
        """Количество непрочитанных уведомлений"""
        try:
            reader = request.user.reader
            count = Notification.objects.filter(recipient=reader, is_read=False).count()
            return Response({'unread_count': count})
        except Reader.DoesNotExist:
            return Response({'unread_count': 0})