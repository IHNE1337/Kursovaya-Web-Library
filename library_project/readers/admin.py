from django.contrib import admin
from .models import Reader

@admin.register(Reader)
class ReaderAdmin(admin.ModelAdmin):
    list_display = ['last_name', 'first_name', 'email', 'category', 'is_active']
    list_filter = ['category', 'is_active']
    search_fields = ['last_name', 'first_name', 'email']