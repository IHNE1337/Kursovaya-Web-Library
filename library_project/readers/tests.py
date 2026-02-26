from django.test import TestCase
from readers.models import Reader, LibraryCard
from django.utils import timezone
from datetime import timedelta

class ReaderModelTest(TestCase):
    def setUp(self):
        self.reader = Reader.objects.create(
            last_name='Иванов',
            first_name='Иван',
            middle_name='Иванович',
            email='ivanov@test.ru',
            phone='+7-999-123-45-67'
        )
    
    def test_reader_creation(self):
        self.assertEqual(self.reader.last_name, 'Иванов')
        self.assertEqual(self.reader.first_name, 'Иван')
    
    def test_get_full_name(self):
        self.assertEqual(self.reader.get_full_name(), 'Иванов Иван Иванович')
    
    def test_string_representation(self):
        self.assertEqual(str(self.reader), 'Иванов Иван')