"""
Sending email over HTTPS instead of SMTP. Several hosts block SMTP on their cheaper plans (Railway below Pro, Render's
free tier), and there an SMTP send only times out. Resend and Brevo both take the same message as one web request.
settings.py picks one of these when RESEND_API_KEY or BREVO_API_KEY is set.
"""
from email.utils import parseaddr

from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend

from . import net


class MailRefused(Exception):
    """The provider answered and said no: a wrong key, a sender it does not know, a daily limit."""


class ApiBackend(BaseEmailBackend):
    def send_messages(self, messages):
        n = 0
        for m in messages or []:
            try:
                self.send_one(m); n += 1
            except Exception:
                if not self.fail_silently:
                    raise
        return n

    @staticmethod
    def html(m):
        return next((a[0] for a in getattr(m, 'alternatives', []) if a[1] == 'text/html'), None)

    @staticmethod
    def check(status, data, name):
        if 200 <= status < 300:
            return
        said = (data.get('message') or data.get('error') or '') if isinstance(data, dict) else ''
        raise MailRefused(f'{name} answered {status}: {said}' if said else f'{name} answered {status}.')


class ResendBackend(ApiBackend):
    def send_one(self, m):
        headers = {'Authorization': f'Bearer {settings.RESEND_API_KEY}'}
        if getattr(m, 'once', ''):                      # the same email tried again after a timeout is delivered once
            headers['Idempotency-Key'] = m.once
        body = {'from': m.from_email, 'to': list(m.to), 'subject': m.subject, 'text': m.body}
        if self.html(m): body['html'] = self.html(m)
        self.check(*net.call('POST', settings.RESEND_API_URL + '/emails', body, headers, settings.EMAIL_TIMEOUT), 'Resend')


class BrevoBackend(ApiBackend):
    def send_one(self, m):
        name, address = parseaddr(m.from_email)
        body = {'sender': {'name': name or 'Fashion Teller', 'email': address}, 'to': [{'email': a} for a in m.to], 'subject': m.subject, 'textContent': m.body}
        if self.html(m): body['htmlContent'] = self.html(m)
        self.check(*net.call('POST', settings.BREVO_API_URL + '/smtp/email', body, {'api-key': settings.BREVO_API_KEY}, settings.EMAIL_TIMEOUT), 'Brevo')
