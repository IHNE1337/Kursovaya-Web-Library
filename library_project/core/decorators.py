from django.shortcuts import redirect
from django.contrib import messages
from functools import wraps

def reader_required(view_func):
    """Декоратор для проверки, что пользователь является читателем"""
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated:
            messages.error(request, 'Для доступа к этой странице необходимо войти в систему')
            return redirect('login')
        
        # Проверяем, что у пользователя есть профиль читателя И он не админ
        if not hasattr(request.user, 'reader') or request.user.is_staff:
            messages.error(request, 'У вас нет прав для доступа к этой странице')
            return redirect('home')
        
        return view_func(request, *args, **kwargs)
    return _wrapped_view


def admin_required(view_func):
    """Декоратор для проверки, что пользователь является администратором"""
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated:
            messages.error(request, 'Для доступа к этой странице необходимо войти в систему')
            return redirect('login')
        
        if not request.user.is_staff:
            messages.error(request, 'У вас нет прав администратора')
            return redirect('home')
        
        return view_func(request, *args, **kwargs)
    return _wrapped_view