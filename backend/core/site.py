"""
Website controls: what an admin changes from Admin -> Website, without a deploy.

One Setting row (key 'site') keeps only what was changed; everything else comes from DEFAULTS. The same shape is read by
assets/js/switches.js, which hides what is off and puts the words in place. Hiding is for show: need() is the lock.
"""
import copy, re

from django.conf import settings

from .api import Fail, audit, now, txt
from .models import Setting

PICTURES = ('iro-buba', 'grand-agbada', 'ankara-jumpsuit', 'isiagu')        # assets/media/hero/<name>.webp
# switch -> what somebody is told when it is off
FEATURES = {
    'signup': 'New accounts are closed for now. Members can still sign in.',
    'google': 'Google sign-in is switched off. Sign in with your email and password.',
    'orders': 'We are not taking new orders right now. Orders already placed carry on as normal.',
    'deposit': 'Paying a deposit is not available right now. Pay in full instead.',
    'commissions': 'Designer commissions are paused for now. Work already agreed carries on as normal.',
    'applications': 'Tailor applications are closed for now.',
    'publishing': 'Publishing to Discover is paused for now. Your design is saved in your studio.',
    'messages': 'Messages are switched off for now.',
    'reviews': 'Reviews are switched off for now.',
    'photoreal': 'Photoreal try-on is switched off for now.',
    'contact': 'The contact form is switched off for now.',
    'discover': '', 'tryon': '', 'bag': '', 'streaks': '',                     # pages and buttons only: nothing for the API to refuse
}
SECTIONS = ('rail', 'walk', 'phases', 'film', 'community', 'compare', 'tailors', 'audiences', 'finale')
CONTACT = {'email': 120, 'phone': 30, 'whatsapp': 30, 'instagram': 60, 'tiktok': 60, 'x': 60}

DEFAULTS = {
    'maintenance': {'on': False, 'message': ''},
    'announce': {'on': False, 'text': '', 'label': '', 'link': ''},
    'features': {k: True for k in FEATURES},
    'hero': {
        'title': '', 'lead': '', 'cta': '',                                    # empty: the words in the page
        'looks': [
            {'word': 'Ilorin', 'look': 'grand-agbada', 'on': True}, {'word': 'Owambe', 'look': 'iro-buba', 'on': True},
            {'word': 'Lagos', 'look': 'ankara-jumpsuit', 'on': True}, {'word': 'Enugu', 'look': 'isiagu', 'on': True},
        ],
    },
    'sections': {k: {'on': True, 'title': ''} for k in SECTIONS},
    'hidden_templates': [],
    'contact': {**{k: '' for k in CONTACT}, 'email': 'fashiontellerco@gmail.com'},
    'limits': {'deposit_percent': None, 'photoreal_daily': None},              # None: the backend's own setting
}


def read():
    """The site as it is now: the defaults with the admin's changes on top."""
    out, saved = copy.deepcopy(DEFAULTS), Setting.objects.filter(key='site').values_list('value', flat=True).first()
    for group, v in (saved if isinstance(saved, dict) else {}).items():
        if group not in out: continue
        if group == 'sections':
            for k, s in v.items():
                if k in out[group]: out[group][k].update(s)
        elif isinstance(out[group], dict): out[group].update({k: x for k, x in v.items() if k in out[group]})
        else: out[group] = v
    if out['limits']['deposit_percent'] is None: out['limits']['deposit_percent'] = settings.DEPOSIT_PERCENT
    if out['limits']['photoreal_daily'] is None: out['limits']['photoreal_daily'] = settings.AI_TRYON_DAILY_LIMIT
    return out


def on(feature):
    return read()['features'][feature] is not False


def need(feature):
    if not on(feature): raise Fail(FEATURES[feature], 403)


def closed_to(user, path):
    """Maintenance: only admins get in, but people can still sign in (an admin has to), and Paystack is still heard."""
    if user is not None and user.role == 'admin': return None
    if re.search(r'/(auth/(login|google|refresh|logout|forgot|reset|verify)|config|heartbeat|(orders|commissions)/[\w-]+/pay|health|webhooks/\w+)/$', path) or path == '/': return None
    m = read()['maintenance']
    return (m['message'] or 'Fashion Teller is closed for a short while. Please come back soon.') if m['on'] else None


# ───────── changing it ─────────
def flag(v):
    if not isinstance(v, bool): raise Fail('A switch is either on or off.')
    return v


def part(v, what):
    if not isinstance(v, dict): raise Fail(f'Send {what} as an object.')
    return v


def link(v):
    v = txt(v, 200)
    if v and not (re.match(r'^/(?![/\\])[^\s\\]*$', v) or re.match(r'^https://[^\s"<>\\]+$', v)):
        raise Fail('A link starts with / for a page on this site, or https:// for another one.')
    return v


def number(v, lo, hi, what):
    try:
        n = int(v)
        if isinstance(v, bool) or n != float(v): raise ValueError
    except (TypeError, ValueError, OverflowError):
        raise Fail(f'{what} is a whole number from {lo} to {hi}.')
    if not lo <= n <= hi: raise Fail(f'{what} is a whole number from {lo} to {hi}.')
    return n


def looks(v):
    if not isinstance(v, list) or not 1 <= len(v) <= 8: raise Fail('Keep between 1 and 8 opening pictures.')
    out = []
    for x in v:
        x = part(x, 'each picture'); word = txt(x.get('word'), 14)
        if not word: raise Fail('Give every opening picture a word, such as a city.')
        if x.get('look') not in PICTURES: raise Fail('Choose one of the pictures.')
        out.append({'word': word, 'look': x['look'], 'on': flag(x.get('on', True))})
    if not any(x['on'] for x in out): raise Fail('Leave at least one opening picture showing.')
    return out


def clean(group, v, me):
    if group == 'hidden_templates':
        if not isinstance(v, list) or len(v) > 300: raise Fail('Send the hidden templates as a list.')
        return sorted({x for x in v if isinstance(x, str) and re.fullmatch(r'[a-z0-9-]{1,40}', x)})
    v, out = part(v, group), {}
    if group == 'features':
        for k, x in v.items():
            if k not in FEATURES: raise Fail('There is no such switch.')
            out[k] = flag(x)
        if out.get('google') is False and not me.has_usable_password():
            raise Fail('You sign in with Google yourself. Set a password under Account first, or you would be locked out.')
    elif group == 'sections':
        for k, x in v.items():
            if k not in SECTIONS: raise Fail('There is no such section.')
            x = part(x, 'the section'); out[k] = {**({'on': flag(x['on'])} if 'on' in x else {}), **({'title': txt(x['title'], 90)} if 'title' in x else {})}
    elif group == 'maintenance':
        if 'on' in v: out['on'] = flag(v['on'])
        if 'message' in v: out['message'] = txt(v['message'], 240)
    elif group == 'announce':
        if 'on' in v: out['on'] = flag(v['on'])
        for k, n in (('text', 140), ('label', 30)):
            if k in v: out[k] = txt(v[k], n)
        if 'link' in v: out['link'] = link(v['link'])
    elif group == 'hero':
        for k, n in (('title', 90), ('lead', 320), ('cta', 30)):
            if k in v: out[k] = txt(v[k], n)
        if 'looks' in v: out['looks'] = looks(v['looks'])
    elif group == 'contact':
        for k, n in CONTACT.items():
            if k in v: out[k] = txt(v[k], n)
        if out.get('email') and not re.fullmatch(r'[^@\s<>"]+@[^@\s<>"]+\.[^@\s<>"]+', out['email']): raise Fail('Enter a valid contact email.')
        if 'email' in out and not out['email']: raise Fail('Customers need an email address to reach you on.')
        for k in ('phone', 'whatsapp'):
            if out.get(k) and not re.fullmatch(r'\+?[\d\s()-]{7,30}', out[k]): raise Fail('Enter the number with its country code, such as +234 803 000 0000.')
        for k in ('instagram', 'tiktok', 'x'):
            if out.get(k):
                out[k] = out[k].lstrip('@')
                if not re.fullmatch(r'[A-Za-z0-9._]{1,40}', out[k]): raise Fail('Enter only the username for social accounts, not the whole link.')
    elif group == 'limits':
        if 'deposit_percent' in v: out['deposit_percent'] = number(v['deposit_percent'], 10, 90, 'The deposit')
        if 'photoreal_daily' in v: out['photoreal_daily'] = number(v['photoreal_daily'], 0, 100, 'The daily limit')
    return out


def change(data, me):
    """Save part of it. {group: {...}} changes only what is named; {reset: group} puts a group back as it shipped."""
    row = Setting.objects.select_for_update().filter(key='site').first()
    saved = copy.deepcopy(row.value) if row and isinstance(row.value, dict) else {}
    if 'reset' in data:
        if data['reset'] not in DEFAULTS: raise Fail('There is no such group.')
        saved.pop(data['reset'], None); audit('site:reset', data['reset'], me)
    for group, v in data.items():
        if group == 'reset': continue
        if group not in DEFAULTS: raise Fail('There is no such group.')
        new = clean(group, v, me)
        if group == 'hidden_templates': saved[group] = new
        elif group == 'sections':
            have = saved.setdefault(group, {})
            for k, x in new.items(): have.setdefault(k, {}).update(x)
        else: saved.setdefault(group, {}).update(new)
        bits = [f'{k} {"on" if x else "off"}' if isinstance(x, bool) else f'{k} {"on" if x["on"] else "off"}' if isinstance(x, dict) and 'on' in x else k for k, x in new.items()] if isinstance(new, dict) else [f'{len(new)} hidden']
        audit(f'site:{group}', ', '.join(bits)[:110], me)
    Setting.objects.update_or_create(key='site', defaults={'value': saved, 'updated_at': now(), 'updated_by': me})
    return read()
