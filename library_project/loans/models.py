from django.db import models
from django.utils import timezone
from django.conf import settings
from books.models import BookCopy
from readers.models import Reader

class Loan(models.Model):
    STATUS_CHOICES = [
        ('active', 'Активна'),
        ('returned', 'Возвращена'),
        ('overdue', 'Просрочена'),
    ]
    
    copy = models.ForeignKey(BookCopy, on_delete=models.CASCADE, verbose_name='Экземпляр')
    reader = models.ForeignKey(Reader, on_delete=models.CASCADE, verbose_name='Читатель')
    librarian = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='Библиотекарь')
    loan_date = models.DateField('Дата выдачи', auto_now_add=True)
    due_date = models.DateField('Срок возврата')
    return_date = models.DateField('Дата возврата', null=True, blank=True)
    status = models.CharField('Статус', max_length=20, choices=STATUS_CHOICES, default='active')
    notes = models.TextField('Примечания', blank=True)
    created_at = models.DateTimeField('Дата создания', auto_now_add=True)
    updated_at = models.DateTimeField('Дата обновления', auto_now=True)
    
    class Meta:
        verbose_name = 'Выдача'
        verbose_name_plural = 'Выдачи'
        ordering = ['-loan_date']
    
    def __str__(self):
        return f"{self.reader} - {self.copy}"
    
    def is_overdue(self):
        """Проверка, является ли выдача просроченной"""
        if self.return_date is None and self.due_date < timezone.now().date():
            return True
        return False
    
    def days_overdue(self):
        """Количество дней просрочки"""
        if self.is_overdue():
            return (timezone.now().date() - self.due_date).days
        return 0
    
    def calculate_fine(self):
        """Расчёт суммы штрафа за просрочку (10 руб./день)"""
        if self.return_date and self.return_date > self.due_date:
            days = (self.return_date - self.due_date).days
            return days * 10
        return 0
    # =============================================
    
    def save(self, *args, **kwargs):
        # Обновляем статус выдачи
        if self.return_date:
            self.status = 'returned'
        elif self.is_overdue():
            self.status = 'overdue'
        else:
            self.status = 'active'
        
        # Определяем, создаётся ли новый объект или обновляется существующий
        is_new = self.pk is None
        
        # Сохраняем объект
        super().save(*args, **kwargs)
        
        # ОБНОВЛЯЕМ СТАТУС ЭКЗЕМПЛЯРА
        if is_new:
            # При создании новой выдачи - статус 'borrowed'
            self.copy.status = 'borrowed'
            self.copy.save()
        elif self.return_date:
            # При возврате - статус 'available'
            self.copy.status = 'available'
            self.copy.save()
        
        # Создаём штраф при просрочке
        if self.return_date and self.return_date > self.due_date:
            if not Fine.objects.filter(loan=self).exists():
                Fine.objects.create(
                    loan=self,
                    amount=self.calculate_fine(),
                    reason='overdue'
                )


class Fine(models.Model):
    REASON_CHOICES = [
        ('overdue', 'Просрочка'),
        ('damage', 'Повреждение'),
        ('loss', 'Утеря'),
    ]
    
    STATUS_CHOICES = [
        ('unpaid', 'Не оплачен'),
        ('paid', 'Оплачен'),
        ('cancelled', 'Отменён'),
    ]
    
    loan = models.OneToOneField(Loan, on_delete=models.CASCADE, verbose_name='Выдача', related_name='fine')
    amount = models.DecimalField('Сумма', max_digits=10, decimal_places=2)
    reason = models.CharField('Причина', max_length=20, choices=REASON_CHOICES, default='overdue')
    issued_date = models.DateField('Дата начисления', auto_now_add=True)
    paid_amount = models.DecimalField('Оплачено', max_digits=10, decimal_places=2, default=0)
    paid_date = models.DateField('Дата оплаты', null=True, blank=True)
    status = models.CharField('Статус', max_length=20, choices=STATUS_CHOICES, default='unpaid')
    notes = models.TextField('Примечания', blank=True)
    
    class Meta:
        verbose_name = 'Штраф'
        verbose_name_plural = 'Штрафы'
    
    def __str__(self):
        return f"Штраф {self.amount} руб. - {self.loan}"
    
    def remaining_amount(self):
        """Остаток к оплате"""
        return self.amount - self.paid_amount


class Notification(models.Model):
    """Модель для хранения уведомлений"""
    NOTIFICATION_TYPES = [
        ('overdue', 'Просрочка'),
        ('due_soon', 'Скоро срок'),
        ('fine', 'Штраф'),
        ('reservation', 'Бронирование'),
        ('info', 'Информация'),
    ]
    
    recipient = models.ForeignKey(Reader, on_delete=models.CASCADE, verbose_name='Получатель', related_name='notifications')
    notification_type = models.CharField('Тип', max_length=20, choices=NOTIFICATION_TYPES)
    title = models.CharField('Заголовок', max_length=200)
    message = models.TextField('Сообщение')
    related_loan = models.ForeignKey(Loan, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='Связанная выдача')
    related_fine = models.ForeignKey(Fine, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='Связанный штраф')
    
    is_read = models.BooleanField('Прочитано', default=False)
    is_email_sent = models.BooleanField('Email отправлен', default=False)
    is_telegram_sent = models.BooleanField('Telegram отправлен', default=False)
    
    created_at = models.DateTimeField('Создано', auto_now_add=True)
    read_at = models.DateTimeField('Прочитано', null=True, blank=True)
    
    class Meta:
        verbose_name = 'Уведомление'
        verbose_name_plural = 'Уведомления'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.get_notification_type_display()} - {self.recipient} - {self.created_at.strftime('%d.%m.%Y')}"
    
    def mark_as_read(self):
        self.is_read = True
        self.read_at = timezone.now()
        self.save()