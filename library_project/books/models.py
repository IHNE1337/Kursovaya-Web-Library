from django.db import models
from django.urls import reverse
from django.core.validators import MinValueValidator, MaxValueValidator

class Book(models.Model):
    isbn = models.CharField('ISBN', max_length=17, unique=True)
    title = models.CharField('Название', max_length=255)
    author = models.CharField('Автор', max_length=255)
    publisher = models.CharField('Издательство', max_length=100, blank=True)
    publication_year = models.IntegerField('Год издания', null=True, blank=True)
    genre = models.CharField('Жанр', max_length=100, blank=True)
    description = models.TextField('Описание', blank=True)
    page_count = models.IntegerField('Количество страниц', null=True, blank=True)
    cover_image = models.ImageField('Обложка', upload_to='covers/', null=True, blank=True)
    total_copies = models.IntegerField('Всего экземпляров', default=1)
    available_copies = models.IntegerField('Доступно экземпляров', default=1)
    created_at = models.DateTimeField('Дата добавления', auto_now_add=True)
    updated_at = models.DateTimeField('Дата обновления', auto_now=True)
    
    class Meta:
        verbose_name = 'Книга'
        verbose_name_plural = 'Книги'
        ordering = ['title']
        indexes = [
            models.Index(fields=['title']),
            models.Index(fields=['author']),
            models.Index(fields=['isbn']),
        ]
    
    def __str__(self):
        return f"{self.title} - {self.author}"
    
    def get_absolute_url(self):
        return reverse('books:book_detail', args=[str(self.id)])
    
    def get_average_rating(self):
        """Получение среднего рейтинга книги"""
        reviews = self.review_set.all()
        if reviews:
            total = sum(review.rating for review in reviews)
            return total / len(reviews)
        return 0
    
    def update_available_copies(self):
        """Обновление количества доступных экземпляров"""
        self.available_copies = self.bookcopy_set.filter(status='available').count()
        self.save()
    


class BookCopy(models.Model):
    STATUS_CHOICES = [
        ('available', 'Доступен'),
        ('borrowed', 'Выдан'),
        ('reserved', 'Зарезервирован'),
        ('lost', 'Утерян'),
        ('written_off', 'Списан'),
    ]
    
    CONDITION_CHOICES = [
        ('excellent', 'Отличное'),
        ('good', 'Хорошее'),
        ('fair', 'Удовлетворительное'),
        ('poor', 'Плохое'),
        ('damaged', 'Повреждена'),
    ]
    
    book = models.ForeignKey(Book, on_delete=models.CASCADE, verbose_name='Книга')
    inventory_number = models.CharField('Инвентарный номер', max_length=50, unique=True)
    barcode = models.CharField('Штрих-код', max_length=50, unique=True)
    location = models.CharField('Местоположение', max_length=100, default='Основной фонд')
    status = models.CharField('Статус', max_length=20, choices=STATUS_CHOICES, default='available')
    condition = models.CharField('Состояние', max_length=20, choices=CONDITION_CHOICES, default='good')
    added_date = models.DateField('Дата добавления', auto_now_add=True)
    notes = models.TextField('Примечания', blank=True)
    
    class Meta:
        verbose_name = 'Экземпляр книги'
        verbose_name_plural = 'Экземпляры книг'
        ordering = ['book__title', 'inventory_number']
    
    def __str__(self):
        return f"{self.book.title} - {self.inventory_number}"
    
    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        self.book.update_available_copies()


class Review(models.Model):
    book = models.ForeignKey(Book, on_delete=models.CASCADE, verbose_name='Книга')
    reader = models.ForeignKey('readers.Reader', on_delete=models.CASCADE, verbose_name='Читатель')
    rating = models.IntegerField('Оценка', validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment = models.TextField('Комментарий', blank=True)
    review_date = models.DateTimeField('Дата отзыва', auto_now_add=True)
    
    class Meta:
        verbose_name = 'Отзыв'
        verbose_name_plural = 'Отзывы'
        unique_together = ['book', 'reader']
        ordering = ['-review_date']
    
    def __str__(self):
        return f"{self.reader} - {self.book.title} - {self.rating}★"