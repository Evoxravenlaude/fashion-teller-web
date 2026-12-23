"""Try failed emails again (each at most four more times, over eight hours). The site also does this by itself whenever it
sends a new email, so this is for quiet hours: run it from a scheduler every ten minutes.

    python manage.py send_mail_queue
"""
from django.core.management.base import BaseCommand

from core.extras import retry_mail


class Command(BaseCommand):
    help = 'Send again the emails that could not be sent.'

    def handle(self, *args, **opts):
        self.stdout.write(f'{retry_mail(limit=200)} emails tried again.')
