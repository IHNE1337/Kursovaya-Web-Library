from django import forms

class SearchForm(forms.Form):
    """Общая форма поиска"""
    
    query = forms.CharField(
        label='Поиск',
        max_length=100,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Введите запрос...'
        })
    )
    
    def clean_query(self):
        query = self.cleaned_data.get('query', '')
        return query.strip()