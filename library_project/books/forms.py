from django import forms
from .models import Book, BookCopy, Review

class BookForm(forms.ModelForm):
    """Форма для добавления/редактирования книги"""
    
    class Meta:
        model = Book
        fields = ['isbn', 'title', 'author', 'publisher', 'publication_year', 
                  'genre', 'description', 'page_count', 'cover_image']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 4}),
        }
        labels = {
            'isbn': 'ISBN',
            'title': 'Название',
            'author': 'Автор',
            'publisher': 'Издательство',
            'publication_year': 'Год издания',
            'genre': 'Жанр',
            'description': 'Описание',
            'page_count': 'Количество страниц',
            'cover_image': 'Обложка',
        }

    def clean_isbn(self):
        isbn = self.cleaned_data.get('isbn')
        if isbn and len(isbn) < 10:
            raise forms.ValidationError('ISBN должен содержать минимум 10 символов')
        return isbn


class BookCopyForm(forms.ModelForm):
    """Форма для добавления экземпляра книги"""
    
    class Meta:
        model = BookCopy
        fields = ['inventory_number', 'barcode', 'location', 'status', 'condition', 'notes']
        widgets = {
            'notes': forms.Textarea(attrs={'rows': 2}),
        }
        labels = {
            'inventory_number': 'Инвентарный номер',
            'barcode': 'Штрих-код',
            'location': 'Местоположение',
            'status': 'Статус',
            'condition': 'Состояние',
            'notes': 'Примечания',
        }


class ReviewForm(forms.ModelForm):
    """Форма для отзыва о книге"""
    
    class Meta:
        model = Review
        fields = ['rating', 'comment']
        widgets = {
            'rating': forms.Select(choices=[(i, i) for i in range(1, 6)]),
            'comment': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Ваш отзыв...'}),
        }
        labels = {
            'rating': 'Оценка',
            'comment': 'Комментарий',
        }