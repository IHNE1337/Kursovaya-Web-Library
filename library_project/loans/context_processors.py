from .notifications import get_unread_notifications_count

def notifications_count(request):
    """Добавляет количество непрочитанных уведомлений в контекст"""
    if request.user.is_authenticated and hasattr(request.user, 'reader'):
        try:
            reader = request.user.reader
            count = get_unread_notifications_count(reader)
            return {'unread_notifications': count}
        except:
            pass
    return {'unread_notifications': 0}