"""
Admin → Connections: is each outside service set up, and does it answer?

overview() only looks at the settings, so opening the page costs nothing. The checks really call the service: a key that
is present but wrong, a sender that is not verified and a webhook that was never registered all look fine until then.
Keys are never sent to the browser, only what kind they are.
"""
from datetime import datetime
from urllib.parse import urlsplit

from django.utils import timezone

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import DatabaseError, connection
from django.db.migrations.executor import MigrationExecutor

from . import extras as X
from .api import Fail, money
from .models import Payment, Setting, User


def ago(at):
    d = timezone.now() - datetime.fromisoformat(at); h = int(d.total_seconds() // 3600)
    return 'within the hour' if h < 1 else f'{h} hour{"s" * (h != 1)} ago' if h < 48 else f'{d.days} days ago'


def payments_mode():
    if settings.PAYMENTS_LIVE:
        return 'test' if settings.PAYSTACK_SECRET_KEY.startswith('sk_test_') else 'paystack'
    return 'builtin' if settings.ALLOW_TEST_PAYMENTS else 'off'


def database_up():
    if not settings.DATABASE_READY:
        return False
    try:
        with connection.cursor() as c:
            c.execute('SELECT 1 FROM core_user LIMIT 1')
        return True
    except DatabaseError:
        return False


def webhook_url(request):
    return request.build_absolute_uri('/api/v1/webhooks/paystack/')


def item(key, name, state, detail, todo='', check=True):
    """state: ok | warn (works, but look at this) | off (not set up) | bad (set up wrongly)."""
    return {'key': key, 'name': name, 'state': state, 'detail': detail, 'todo': todo, 'check': check}


def overview(request):
    out, k = [], settings.PAYSTACK_SECRET_KEY
    pg = connection.vendor == 'postgresql'
    beat = Setting.objects.filter(key='heartbeat_at').values_list('value', flat=True).first()
    late = pg and settings.ON_VERCEL and (not beat or (timezone.now() - datetime.fromisoformat(beat)).days >= 2)
    where = 'Supabase' if 'supabase' in (connection.settings_dict.get('HOST') or '') else 'Postgres'
    out.append(item('database', 'Database', 'warn' if not pg or late else 'ok', (where if pg else 'A SQLite file on this machine') + (f'. Last heartbeat {ago(beat)}.' if beat else ''),
                    'Fine for development. On a server set DATABASE_URL.' if not pg else 'The daily heartbeat has not run for two days. A free Supabase project pauses after a week without activity: check Settings → Cron Jobs in the backend project on Vercel.' if late else ''))

    site, origin = urlsplit(settings.SITE_URL), (request.headers.get('Origin') or '').rstrip('/')
    todo = (f'You are on {origin}. Set SITE_URL to that, or links in emails go to the wrong place.' if origin and origin != f'{site.scheme}://{site.netloc}'
            else '' if site.scheme == 'https' or settings.DEBUG else 'Set SITE_URL to the https address of the site.')
    out.append(item('site', 'Site address', 'warn' if todo else 'ok', settings.SITE_URL, todo, check=False))

    heard = Setting.objects.filter(key='paystack_heard_at').values_list('value', flat=True).first()
    if not k:
        out.append(item('paystack', 'Paystack', 'off', 'The practice checkout is on. No money moves.' if settings.ALLOW_TEST_PAYMENTS else 'Customers cannot pay yet.', 'Set PAYSTACK_SECRET_KEY.', check=False))
    elif not k.startswith(('sk_test_', 'sk_live_')):
        out.append(item('paystack', 'Paystack', 'bad', 'That is the public key.' if k.startswith('pk_') else 'That does not look like a Paystack key.', 'PAYSTACK_SECRET_KEY must be the secret key, which starts with sk_test_ or sk_live_.', check=False))
    else:
        test = k.startswith('sk_test_')
        out.append(item('paystack', 'Paystack', 'warn' if test or not heard else 'ok', 'Test keys: no real money moves.' if test else 'Live keys: real payments.',
                        '' if heard else 'Paystack has not called the webhook yet. Add the address below in Paystack → Settings → API Keys & Webhooks, then make a payment.'))
    due = Payment.objects.filter(status='refund_due').count()
    if due:
        out.append(item('refunds', 'Refunds', 'bad', f'{due} refund{"s have" if due != 1 else " has"} not gone out.', 'Open Payments and press Send refund.', check=False))

    frm = settings.DEFAULT_FROM_EMAIL
    name = {'resend': 'Resend', 'brevo': 'Brevo', 'smtp': f'SMTP ({settings.EMAIL_HOST})', 'console': 'Printed to the console'}.get(settings.MAIL_MODE)
    if settings.MAIL_MODE == 'off':
        out.append(item('email', 'Email', 'off', 'No email is sent: no password resets, no order updates.', 'Set RESEND_API_KEY or BREVO_API_KEY, and DEFAULT_FROM_EMAIL.', check=False))
    else:
        out.append(item('email', 'Email', 'warn' if settings.MAIL_MODE == 'console' else 'ok', f'{name}, from {frm}'))

    g = settings.GOOGLE_CLIENT_ID
    if not g:
        out.append(item('google', 'Google sign-in', 'off', 'The Google button is hidden.', 'Set GOOGLE_CLIENT_ID.', check=False))
    elif not g.endswith('.apps.googleusercontent.com'):
        out.append(item('google', 'Google sign-in', 'bad', 'That does not look like a client ID.', 'It ends in .apps.googleusercontent.com. (The client secret is not needed.)', check=False))
    else:
        out.append(item('google', 'Google sign-in', 'ok', 'The button is on the sign-in page.'))
    out.append(item('photoreal', 'Photoreal try-on', 'ok' if settings.FASHN_API_KEY else 'off', 'FASHN' if settings.FASHN_API_KEY else 'Optional. The live try-on works without it.', check=False))
    return out


# ───────── the checks ─────────
def check_database(request):
    with connection.cursor() as c:
        c.execute('SELECT version()' if connection.vendor == 'postgresql' else 'SELECT sqlite_version()')
        version = c.fetchone()[0].split(' on ')[0].split(' (')[0]
    ex = MigrationExecutor(connection)
    waiting = len(ex.migration_plan(ex.loader.graph.leaf_nodes()))
    if waiting: return {'ok': False, 'message': f'{version} answers, but {waiting} updates to the tables are waiting. Redeploy, or run: python manage.py prepare'}
    return {'ok': True, 'message': f'{version if connection.vendor == "postgresql" else "SQLite " + version}. {User.objects.filter(sample=False).count()} accounts.'}


def check_paystack(request):
    try:
        balance = X.paystack('GET', '/balance') or []
    except Fail as e:
        return {'ok': False, 'message': f'Paystack said: {e.detail}'}
    ngn = next((b.get('balance', 0) for b in balance if b.get('currency') == 'NGN'), None)
    if ngn is None: return {'ok': False, 'message': 'The key works, but this Paystack account has no naira balance. The site charges in naira.'}
    return {'ok': True, 'message': f'The key works. Balance: {money(ngn / 100)}{" (test)" if payments_mode() == "test" else ""}. Payouts to tailors are paid from this.'}


def check_email(request):
    u = request.me
    m = EmailMultiAlternatives('Fashion Teller can send email', f'This is the test you asked for from Admin → Connections.\n\n{settings.SITE_URL}/admin\n', settings.DEFAULT_FROM_EMAIL, [u.email])
    m.attach_alternative(X.html_mail(m.subject, 'This is the test you asked for from Admin → Connections.', settings.SITE_URL + '/admin', 'Open the dashboard'), 'text/html')
    try:
        m.send(fail_silently=False)
    except Exception as e:                              # whatever the provider said is the useful part
        return {'ok': False, 'message': str(e)[:300]}
    return {'ok': True, 'message': f'Sent to {u.email}. If it is not in the inbox in a minute, look in spam.'}


def check_google(request):
    from . import google
    try:
        n = len(google.keys().get_signing_keys(refresh=True))
    except Exception:
        return {'ok': False, 'message': 'Google could not be reached from the server.'}
    return {'ok': n > 0, 'message': f"The server can check Google's signatures. Now press the Google button on the sign-in page: if Google says the origin is not allowed, add {settings.SITE_URL} to the client's Authorised JavaScript origins."}


CHECKS = {'database': check_database, 'paystack': check_paystack, 'email': check_email, 'google': check_google}
