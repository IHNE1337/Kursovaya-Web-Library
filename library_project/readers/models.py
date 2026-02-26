from django.db import models
from django.contrib.auth.models import User
from django.urls import reverse

class Reader(models.Model):
    CATEGORY_CHOICES = [
        ('student', 'Студент'),
        ('teacher', 'Преподаватель'),
        ('external', 'Внешний читатель'),
    ]
    
    user = models.OneToOneField(User, on_delete=models.CASCADE, null=True, blank=True, verbose_name='Пользователь')
    last_name = models.CharField('Фамилия', max_length=50)
    first_name = models.CharField('Имя', max_length=50)
    middle_name = models.CharField('Отчество', max_length=50, blank=True)
    email = models.EmailField('Email', unique=True)
    phone = models.CharField('Телефон', max_length=20)
    category = models.CharField('Категория', max_length=20, choices=CATEGORY_CHOICES, default='student')
    registration_date = models.DateField('Дата регистрации', auto_now_add=True)
    is_active = models.BooleanField('Активен', default=True)
    
    class Meta:
        verbose_name = 'Читатель'
        verbose_name_plural = 'Читатели'
        ordering = ['last_name', 'first_name']
    
    def __str__(self):
        return f"{self.last_name} {self.first_name}"
    
    def get_full_name(self):
        return f"{self.last_name} {self.first_name} {self.middle_name}".strip()
    
    def get_absolute_url(self):
        return reverse('readers:reader_detail', args=[str(self.id)])
    
    def active_loans_count(self):
        return self.loan_set.filter(return_date__isnull=True).count()
    
    def overdue_loans_count(self):
        from django.utils import timezone
        return self.loan_set.filter(
            return_date__isnull=True,
            due_date__lt=timezone.now().date()
        ).count()
    
    def total_debt(self):
        from loans.models import Fine
        fines = Fine.objects.filter(loan__reader=self, status='unpaid')
        return sum(fine.remaining_amount() for fine in fines)


class LibraryCard(models.Model):
    STATUS_CHOICES = [
        ('active', 'Активен'),
        ('blocked', 'Заблокирован'),
        ('expired', 'Просрочен'),
    ]
    
    card_number = models.CharField('Номер карты', max_length=20, unique=True)
    reader = models.OneToOneField(Reader, on_delete=models.CASCADE, verbose_name='Читатель', related_name='library_card')
    issue_date = models.DateField('Дата выдачи', auto_now_add=True)
    expiry_date = models.DateField('Срок действия')
    status = models.CharField('Статус', max_length=20, choices=STATUS_CHOICES, default='active')
    
    class Meta:
        verbose_name = 'Читательский билет'
        verbose_name_plural = 'Читательские билеты'
    
    def __str__(self):
        return f"{self.card_number} - {self.reader}"
    
    def is_valid(self):
        from django.utils import timezone
        return self.status == 'active' and self.expiry_date >= timezone.now().date()
