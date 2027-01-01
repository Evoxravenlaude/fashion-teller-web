"""
Sign in with Google. The site shows Google's own button; Google hands the browser a signed ID token; the browser sends
it here. Nothing in it is believed until the signature, the audience (our client ID), the issuer and the expiry hold.

Which account it opens:
  - the account already connected to that Google account (by Google's permanent ID, not by email);
  - else the account with that email, but only where Google speaks for the address (Gmail, or a Workspace domain).
    For any other address Google only knows that the person once had it, so they sign in with their password first and
    connect Google from their account;
  - else a new account.
An account nobody ever confirmed may have been opened by someone who does not own the address. When its real owner
arrives through Google, the password chosen back then, its sessions and any bank details stop working.
"""
import jwt
from django.conf import settings
from django.db import IntegrityError, transaction

from .api import Fail, audit, txt
from .models import PayoutAccount, User

ISSUERS = ['https://accounts.google.com', 'accounts.google.com']
_keys = None


def keys():
    global _keys
    if _keys is None or _keys.uri != settings.GOOGLE_CERTS_URL:
        from .net import AGENT
        _keys = jwt.PyJWKClient(settings.GOOGLE_CERTS_URL, cache_keys=True, lifespan=3600, timeout=10, headers={'User-Agent': AGENT})
    return _keys


def read(credential):
    """The claims of a genuine Google ID token made for this site. Raises Fail for anything else."""
    if not settings.GOOGLE_CLIENT_ID:
        raise Fail('Signing in with Google is not switched on yet. Use your email and password.', 503)
    if not isinstance(credential, str) or not 20 < len(credential) < 5000:
        raise Fail('Google sign-in did not go through. Try again.', 401)
    try:
        c = jwt.decode(credential, keys().get_signing_key_from_jwt(credential).key, algorithms=['RS256'], audience=settings.GOOGLE_CLIENT_ID, issuer=ISSUERS, leeway=30,
                       options={'require': ['exp', 'iat', 'iss', 'aud', 'sub']})
    except jwt.exceptions.PyJWKClientConnectionError:
        raise Fail('Google could not be reached. Try again in a moment, or use your email and password.', 502)
    except (jwt.exceptions.PyJWTError, ValueError):
        raise Fail('Google sign-in did not go through. Try again.', 401)
    email = txt(c.get('email'), 120).lower()
    if not email or c.get('email_verified') not in (True, 'true'):
        raise Fail('Your Google account has no confirmed email address, so it cannot be used here.', 401)
    return {'sub': txt(c['sub'], 64), 'email': email, 'name': txt(c.get('name'), 80), 'owns': email.endswith('@gmail.com') or bool(c.get('hd'))}


def claim(u, g):
    """Connect a Google account that proves ownership of u's address."""
    from .views import end_sessions
    reset = False
    if not u.email_verified and u.has_usable_password():
        u.set_unusable_password(); end_sessions(u); PayoutAccount.objects.filter(user=u).delete(); reset = True
    u.google_sub, u.email_verified = g['sub'], True
    u.save(update_fields=['google_sub', 'email_verified', 'password'])
    return reset


def sign_in(credential, role='customer'):
    """Returns (user, created, password_reset)."""
    from . import extras
    g = read(credential)
    u = User.objects.filter(google_sub=g['sub']).first()
    if u is not None:
        return u, False, False
    u = User.objects.select_for_update().filter(email=g['email']).first()
    if u is not None:
        if u.google_sub:
            raise Fail('This email belongs to an account that uses a different Google account. Sign in with that one, or with your password.', 409)
        if u.sample or not g['owns']:
            raise Fail('You already have an account with this email. Sign in with your password, then connect Google under Account → Sign-in.', 409)
        reset = claim(u, g)
        audit('google:connect', u.id, u); extras.settle(u)
        return u, False, reset
    from . import site
    site.need('signup')
    try:
        with transaction.atomic():
            u = User.objects.create_user(g['email'], None, name=g['name'] or txt(g['email'].split('@')[0], 80), role=role if role in ('customer', 'tailor') else 'customer', google_sub=g['sub'], email_verified=g['owns'])
    except IntegrityError:                               # two taps at once: the other one made the account
        raise Fail('Try that once more.', 409)
    audit('register', u.name, u)
    if u.email_verified: extras.send_welcome(u)
    else: extras.send_verification(u)
    return u, True, False


def connect(u, credential):
    """From the account page: a signed-in member adds Google."""
    g = read(credential)
    if User.objects.filter(google_sub=g['sub']).exclude(id=u.id).exists():
        raise Fail('That Google account is already connected to another Fashion Teller account.', 409)
    u.google_sub = g['sub']
    if g['owns'] and g['email'] == u.email: u.email_verified = True
    u.save(update_fields=['google_sub', 'email_verified']); audit('google:connect', u.id, u)
    return u


def disconnect(u):
    if not u.has_usable_password():
        raise Fail('Set a password first, or you would have no way to sign in.')
    u.google_sub = None; u.save(update_fields=['google_sub']); audit('google:disconnect', u.id, u)
    return u
