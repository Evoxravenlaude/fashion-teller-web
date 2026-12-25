"""
    python manage.py prepare

Everything the database needs before the API can run: the tables, and the shared cache table for sign-in limits.
Safe to repeat; every deployment runs it.
"""
from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = 'Create or update the tables. Run on every deployment.'

    def handle(self, *args, **kw):
        if not settings.DATABASE_READY:
            self.stdout.write(self.style.WARNING('No database is connected yet, so there are no tables to make. Connect one (DATABASE_URL) and deploy again.')); return
        call_command('migrate', interactive=False)
        if settings.DATABASE_URL:
            call_command('createcachetable')
        self.stdout.write(self.style.SUCCESS('The database is ready.'))
