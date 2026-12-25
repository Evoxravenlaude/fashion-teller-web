"""
One way out to other services (Paystack, the email provider, the try-on service).

Every request says who is calling. Paystack, Resend and others sit behind a firewall that refuses Python's default
name ("Python-urllib/3.x") with a 403 before the request reaches them, whatever key it carries.
"""
import json, urllib.error, urllib.request

from django.conf import settings

AGENT = f'FashionTeller/1.0 (+{settings.SITE_URL})'


class Unreachable(Exception):
    """No answer at all: a network fault or a timeout. The other side may or may not have acted."""


def call(method, url, body=None, headers=None, timeout=20):
    """Returns (status, data). data is the JSON body, or {} when the answer was not JSON. Raises Unreachable."""
    req = urllib.request.Request(url, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={'User-Agent': AGENT, 'Accept': 'application/json', 'Content-Type': 'application/json', **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            status, raw = r.status, r.read()
    except urllib.error.HTTPError as e:
        status, raw = e.code, e.read()
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise Unreachable(str(getattr(e, 'reason', e)))
    try:
        data = json.loads(raw or b'{}')
    except ValueError:
        data = {}
    return status, data if isinstance(data, (dict, list)) else {}
