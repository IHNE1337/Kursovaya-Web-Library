from django.contrib import admin
from .models import Book, BookCopy

@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = ['title', 'author', 'isbn', 'genre']
    search_fields = ['title', 'author', 'isbn']

@admin.register(BookCopy)
class BookCopyAdmin(admin.ModelAdmin):
    list_display = ['book', 'inventory_number', 'status']
    list_filter = ['status']