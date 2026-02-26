from django.test import TestCase
from django.utils import timezone
from datetime import timedelta
from loans.models import Loan, Fine
from books.models import Book, BookCopy
from readers.models import Reader

# ========== МОДУЛЬНЫЕ ТЕСТЫ ==========

class LoanModelTest(TestCase):
    """Модульные тесты для модели Loan"""
    
    def setUp(self):
        """Подготовка данных перед каждым тестом"""
        self.reader = Reader.objects.create(
            last_name='Иванов',
            first_name='Иван',
            middle_name='Иванович',
            email='ivanov@test.ru',
            phone='+7-999-123-45-67'
        )
        
        self.book = Book.objects.create(
            title='Тестовая книга',
            author='Тестовый автор',
            isbn='978-5-12345-678-9'
        )
        
        self.copy = BookCopy.objects.create(
            book=self.book,
            inventory_number='INV-TEST-001',
            barcode='TEST-001',
            location='Тестовая локация'
        )
    
    def test_is_overdue_without_return(self):
        """Тест проверки просрочки без возврата"""
        loan = Loan.objects.create(
            copy=self.copy,
            reader=self.reader,
            due_date=timezone.now().date() - timedelta(days=5)
        )
        self.assertTrue(loan.is_overdue())
        self.assertEqual(loan.days_overdue(), 5)
    
    def test_is_overdue_with_return(self):
        """Тест проверки просрочки с возвратом"""
        loan = Loan.objects.create(
            copy=self.copy,
            reader=self.reader,
            due_date=timezone.now().date() - timedelta(days=5),
            return_date=timezone.now().date()
        )
        self.assertFalse(loan.is_overdue())
    
    def test_status_auto_update(self):
        """Тест автоматического обновления статуса"""
        # Создаём активную выдачу
        loan = Loan.objects.create(
            copy=self.copy,
            reader=self.reader,
            due_date=timezone.now().date() + timedelta(days=5)
        )
        self.assertEqual(loan.status, 'active')
        
        # Делаем её просроченной
        loan.due_date = timezone.now().date() - timedelta(days=1)
        loan.save()
        self.assertEqual(loan.status, 'overdue')
        
        # Возвращаем книгу
        loan.return_date = timezone.now().date()
        loan.save()
        self.assertEqual(loan.status, 'returned')
    
    def test_calculate_fine_no_overdue(self):
        """Тест расчёта штрафа без просрочки"""
        loan = Loan.objects.create(
            copy=self.copy,
            reader=self.reader,
            due_date=timezone.now().date() + timedelta(days=5),
            return_date=timezone.now().date()
        )
        self.assertEqual(loan.calculate_fine(), 0)
    
    def test_calculate_fine_with_overdue(self):
        """Тест расчёта штрафа с просрочкой"""
        loan = Loan.objects.create(
            copy=self.copy,
            reader=self.reader,
            due_date=timezone.now().date() - timedelta(days=3),
            return_date=timezone.now().date()
        )
        self.assertEqual(loan.calculate_fine(), 30)  # 3 дня * 10 руб.
    
    def test_string_representation(self):
        """Тест строкового представления"""
        loan = Loan.objects.create(
            copy=self.copy,
            reader=self.reader,
            due_date=timezone.now().date() + timedelta(days=14)
        )
        expected = f"{self.reader} - {self.copy}"
        self.assertEqual(str(loan), expected)


# ========== ИНТЕГРАЦИОННЫЕ ТЕСТЫ  ==========

class LoanFineIntegrationTest(TestCase):
    """Интеграционные тесты для проверки взаимодействия Loan и Fine"""
    
    def setUp(self):
        """Подготовка данных перед каждым тестом"""
        self.reader = Reader.objects.create(
            last_name='Иванов',
            first_name='Иван',
            middle_name='Иванович',
            email='ivanov@test.ru',
            phone='+7-999-123-45-67'
        )
        
        self.book = Book.objects.create(
            title='Тестовая книга',
            author='Тестовый автор',
            isbn='978-5-12345-678-9'
        )
        
        self.copy = BookCopy.objects.create(
            book=self.book,
            inventory_number='INV-TEST-001',
            barcode='TEST-001',
            location='Тестовая локация'
        )
    
    def test_fine_creation_on_overdue_return(self):
        """Тест создания штрафа при просрочке возврата"""
        # Создаём выдачу с истекшим сроком
        loan = Loan.objects.create(
            copy=self.copy,
            reader=self.reader,
            due_date=timezone.now().date() - timedelta(days=5)
        )
        
        # Оформляем возврат
        loan.return_date = timezone.now().date()
        loan.save()
        
        # Проверяем создание штрафа
        fine = Fine.objects.filter(loan=loan).first()
        self.assertIsNotNone(fine, "Штраф не был создан")
        self.assertEqual(fine.amount, 50)  # 5 дней * 10 руб.
        self.assertEqual(fine.reason, 'overdue')
        self.assertEqual(fine.status, 'unpaid')
    
    def test_no_fine_on_time_return(self):
        """Тест отсутствия штрафа при возврате вовремя"""
        # Создаём выдачу
        loan = Loan.objects.create(
            copy=self.copy,
            reader=self.reader,
            due_date=timezone.now().date() + timedelta(days=5)
        )
        
        # Оформляем возврат вовремя
        loan.return_date = timezone.now().date()
        loan.save()
        
        # Проверяем, что штраф не создан
        fine = Fine.objects.filter(loan=loan).first()
        self.assertIsNone(fine, "Штраф не должен быть создан при возврате вовремя")
    
    def test_copy_status_update_on_loan_creation(self):
        """Тест обновления статуса экземпляра при создании выдачи"""
        # Проверяем начальный статус
        self.assertEqual(self.copy.status, 'available')
        
        # Создаём выдачу
        loan = Loan.objects.create(
            copy=self.copy,
            reader=self.reader,
            due_date=timezone.now().date() + timedelta(days=14)
        )
        
        # Проверяем, что статус изменился
        self.copy.refresh_from_db()
        self.assertEqual(self.copy.status, 'borrowed')
    
    def test_copy_status_update_on_return(self):
        """Тест обновления статуса экземпляра при возврате"""
        # Создаём выдачу
        loan = Loan.objects.create(
            copy=self.copy,
            reader=self.reader,
            due_date=timezone.now().date() + timedelta(days=14)
        )
        
        # Проверяем статус после выдачи
        self.copy.refresh_from_db()
        self.assertEqual(self.copy.status, 'borrowed')
        
        # Оформляем возврат
        loan.return_date = timezone.now().date()
        loan.save()
        
        # Проверяем статус после возврата
        self.copy.refresh_from_db()
        self.assertEqual(self.copy.status, 'available')
    
    def test_reader_loans_relationship(self):
        """Тест связи читателя с выдачами"""
        # Создаём несколько выдач для одного читателя
        loan1 = Loan.objects.create(
            copy=self.copy,
            reader=self.reader,
            due_date=timezone.now().date() + timedelta(days=14)
        )
        
        # Создаём второй экземпляр для второй выдачи
        copy2 = BookCopy.objects.create(
            book=self.book,
            inventory_number='INV-TEST-002',
            barcode='TEST-002',
            location='Тестовая локация 2'
        )
        
        loan2 = Loan.objects.create(
            copy=copy2,
            reader=self.reader,
            due_date=timezone.now().date() + timedelta(days=14)
        )
        
        # Проверяем, что у читателя две выдачи
        self.assertEqual(self.reader.loan_set.count(), 2)
        self.assertIn(loan1, self.reader.loan_set.all())
        self.assertIn(loan2, self.reader.loan_set.all())
    
    def test_active_loans_filter(self):
        """Тест фильтрации активных выдач"""
        # Создаём активную выдачу
        active_loan = Loan.objects.create(
            copy=self.copy,
            reader=self.reader,
            due_date=timezone.now().date() + timedelta(days=14)
        )
        
        # Создаём возвращённую выдачу
        copy2 = BookCopy.objects.create(
            book=self.book,
            inventory_number='INV-TEST-002',
            barcode='TEST-002',
            location='Тестовая локация 2'
        )
        
        returned_loan = Loan.objects.create(
            copy=copy2,
            reader=self.reader,
            due_date=timezone.now().date() - timedelta(days=5),
            return_date=timezone.now().date()
        )
        
        # Проверяем фильтр активных выдач
        active_loans = Loan.objects.filter(return_date__isnull=True)
        self.assertEqual(active_loans.count(), 1)
        self.assertEqual(active_loans.first(), active_loan)
    
    def test_overdue_loans_filter(self):
        """Тест фильтрации просроченных выдач"""
        # Создаём просроченную выдачу
        overdue_loan = Loan.objects.create(
            copy=self.copy,
            reader=self.reader,
            due_date=timezone.now().date() - timedelta(days=5)
        )
        
        # Создаём активную выдачу (не просроченную)
        copy2 = BookCopy.objects.create(
            book=self.book,
            inventory_number='INV-TEST-002',
            barcode='TEST-002',
            location='Тестовая локация 2'
        )
        
        active_loan = Loan.objects.create(
            copy=copy2,
            reader=self.reader,
            due_date=timezone.now().date() + timedelta(days=14)
        )
        
        # Проверяем фильтр просроченных
        overdue_loans = Loan.objects.filter(
            return_date__isnull=True,
            due_date__lt=timezone.now().date()
        )
        self.assertEqual(overdue_loans.count(), 1)
        self.assertEqual(overdue_loans.first(), overdue_loan)