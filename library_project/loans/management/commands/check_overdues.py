from django.core.management.base import BaseCommand
from loans.notifications import check_overdue_loans, check_due_soon_loans, check_fines

class Command(BaseCommand):
    help = 'Проверка просроченных выдач и создание уведомлений'

    def handle(self, *args, **options):
        overdue_count = check_overdue_loans()
        due_soon_count = check_due_soon_loans()
        fines_count = check_fines()
        
        self.stdout.write(
            self.style.SUCCESS(
                f'Создано уведомлений:\n'
                f'  Просрочки: {overdue_count}\n'
                f'  Скоро срок: {due_soon_count}\n'
                f'  Штрафы: {fines_count}'
            )
        )