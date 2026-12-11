from django.core.management.base import BaseCommand

from rates.cache_service import restore_history


class Command(BaseCommand):
    help = "Restore historical rates from JSON files"

    def handle(self, *args, **options):
        count = restore_history()
        self.stdout.write(self.style.SUCCESS(f"Loaded {count} historical entries"))
