from django import forms
from .models import Loan, Fine

class LoanForm(forms.ModelForm):
    """Форма для создания выдачи"""
    
    class Meta:
        model = Loan
        fields = ['copy', 'reader', 'due_date', 'notes']
        widgets = {
            'due_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'notes': forms.Textarea(attrs={'rows': 2, 'class': 'form-control'}),
            'copy': forms.Select(attrs={'class': 'form-control'}),
            'reader': forms.Select(attrs={'class': 'form-control'}),
        }
        labels = {
            'copy': 'Экземпляр книги',
            'reader': 'Читатель',
            'due_date': 'Срок возврата',
            'notes': 'Примечания',
        }


class LoanReturnForm(forms.Form):
    """Форма для возврата книги"""
    
    return_date = forms.DateField(
        label='Дата возврата',
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'})
    )
    condition = forms.ChoiceField(
        label='Состояние книги',
        choices=[
            ('excellent', 'Отличное'),
            ('good', 'Хорошее'),
            ('fair', 'Удовлетворительное'),
            ('poor', 'Плохое'),
            ('damaged', 'Повреждена'),
        ],
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    notes = forms.CharField(
        label='Примечания',
        required=False,
        widget=forms.Textarea(attrs={'rows': 2, 'class': 'form-control'})
    )


class FinePaymentForm(forms.Form):
    """Форма для оплаты штрафа"""
    
    amount = forms.DecimalField(
        label='Сумма штрафа',
        max_digits=10,
        decimal_places=2,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'readonly': 'readonly'})
    )
    payment_amount = forms.DecimalField(
        label='Сумма к оплате',
        max_digits=10,
        decimal_places=2,
        widget=forms.NumberInput(attrs={'class': 'form-control'})
    )
    payment_method = forms.ChoiceField(
        label='Способ оплаты',
        choices=[
            ('cash', 'Наличные'),
            ('card', 'Банковская карта'),
            ('online', 'Онлайн'),
        ],
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    
    def clean(self):
        cleaned_data = super().clean()
        amount = cleaned_data.get('amount')
        payment = cleaned_data.get('payment_amount')
        
        if amount and payment and payment > amount:
            raise forms.ValidationError('Сумма оплаты не может превышать сумму штрафа')
        
        return cleaned_data