from django.test import TestCase
from books.models import Book, BookCopy, Review
from readers.models import Reader
# ==== Модульное тестирование ====
class BookModelTest(TestCase):
    def setUp(self):
        self.book = Book.objects.create(
            title='Тестовая книга',
            author='Тестовый автор',
            isbn='978-5-12345-678-9'
        )
    
    def test_book_creation(self):
        self.assertEqual(self.book.title, 'Тестовая книга')
        self.assertEqual(self.book.author, 'Тестовый автор')
    
    def test_string_representation(self):
        self.assertEqual(str(self.book), 'Тестовая книга - Тестовый автор')
    
    def test_average_rating_no_reviews(self):
        self.assertEqual(self.book.get_average_rating(), 0)
# ==== Интеграционное тестирование ====
class BookIntegrationTest(TestCase):
    def setUp(self):
        self.book = Book.objects.create(
            title='Тестовая книга',
            author='Тестовый автор',
            isbn='978-5-12345-678-9'
        )
        self.reader = Reader.objects.create(
            last_name='Иванов',
            first_name='Иван',
            email='ivanov@test.ru'
        )
    
    def test_book_copy_creation(self):
        """Тест создания экземпляра книги"""
        copy = BookCopy.objects.create(
            book=self.book,
            inventory_number='INV-001',
            barcode='978-5-12345-678-9-01',
            location='Зал 1'
        )
        self.assertEqual(copy.book, self.book)
        self.assertEqual(copy.status, 'available')
    
    def test_review_creation(self):
        """Тест создания отзыва"""
        review = Review.objects.create(
            book=self.book,
            reader=self.reader,
            rating=5,
            comment='Отличная книга!'
        )
        self.assertEqual(review.book, self.book)
        self.assertEqual(review.rating, 5)
