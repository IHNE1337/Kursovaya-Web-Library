from django.contrib import admin
from .models import Loan, Fine

@admin.register(Loan)
class LoanAdmin(admin.ModelAdmin):
    list_display = ['reader', 'copy', 'loan_date', 'due_date', 'status']
    list_filter = ['status', 'loan_date']

@admin.register(Fine)
class FineAdmin(admin.ModelAdmin):
    list_display = ['loan', 'amount', 'status']