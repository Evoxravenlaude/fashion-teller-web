"""
Stand-ins for Paystack, Resend, Brevo and Google's public keys, for tests that must not touch the real ones.
They answer in the shape those services document and refuse what those services refuse, including any caller that
gives Python's default name (their firewall does: 403, "error code: 1010").

    python3 standins.py [port=8798]

    PAYSTACK_API_URL=http://127.0.0.1:8798/paystack  PAYSTACK_SECRET_KEY=sk_test_standin
    RESEND_API_URL=http://127.0.0.1:8798/resend      RESEND_API_KEY=re_standin
    BREVO_API_URL=http://127.0.0.1:8798/brevo        BREVO_API_KEY=xkeysib-standin
    GOOGLE_CERTS_URL=http://127.0.0.1:8798/certs     GOOGLE_CLIENT_ID=standin.apps.googleusercontent.com

For the tests themselves:  GET /state   everything received
                           POST /control {"pay": ref}            the customer completes that payment
                                         {"refuse": "/refund"}   answer that Paystack path with an error ("" to stop)
                           GET /token?email=&sub=&name=&hd=&aud=&verified=&exp=   an ID token as Google would sign it
"""
import base64, http.server, json, sys, threading, time
from urllib.parse import parse_qs, unquote, urlsplit

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
KID = 'standin-1'
AUD = 'standin.apps.googleusercontent.com'
S = {'transactions': {}, 'refunds': [], 'transfers': [], 'mails': [], 'calls': [], 'refuse': ''}
LOCK = threading.Lock()


def jwk():
    n = KEY.public_key().public_numbers(); b = lambda i: base64.urlsafe_b64encode(i.to_bytes((i.bit_length() + 7) // 8, 'big')).rstrip(b'=').decode()
    return {'keys': [{'kty': 'RSA', 'alg': 'RS256', 'use': 'sig', 'kid': KID, 'n': b(n.n), 'e': b(n.e)}]}


def token(email, sub=None, name='', hd='', aud=AUD, verified='1', exp=3600, key=None, iss='https://accounts.google.com'):
    now = int(time.time())
    c = {'iss': iss, 'aud': aud, 'azp': aud, 'sub': sub or str(abs(hash(email)) % 10 ** 20), 'email': email, 'email_verified': verified != '0', 'name': name or email.split('@')[0].title(), 'iat': now - 5, 'exp': now + int(exp)}
    if hd: c['hd'] = hd
    return jwt.encode(c, key or KEY, algorithm='RS256', headers={'kid': KID})


class H(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def out(self, code, data, plain=False):
        b = data.encode() if plain else json.dumps(data).encode()
        self.send_response(code); self.send_header('Content-Type', 'text/plain' if plain else 'application/json'); self.send_header('Content-Length', str(len(b))); self.send_header('Access-Control-Allow-Origin', '*'); self.end_headers(); self.wfile.write(b)

    def log_message(self, *a): pass
    def do_GET(self): self.go('GET')
    def do_POST(self): self.go('POST')

    def go(self, method):
        u = urlsplit(self.path); path = u.path; q = {k: v[0] for k, v in parse_qs(u.query).items()}
        raw = self.rfile.read(int(self.headers.get('Content-Length') or 0))
        try: body = json.loads(raw or b'{}')
        except ValueError: body = {}
        if path == '/state': return self.out(200, {k: v for k, v in S.items()})
        if path == '/token': return self.out(200, {'token': token(**q)})
        if path == '/control':
            with LOCK:
                if body.get('pay'): S['transactions'][body['pay']]['status'] = 'success'
                if 'refuse' in body: S['refuse'] = body['refuse']
            return self.out(200, {'ok': True})
        if (self.headers.get('User-Agent') or 'Python-urllib').startswith('Python-urllib'): return self.out(403, 'error code: 1010', plain=True)
        if path == '/certs': return self.out(200, jwk())
        with LOCK:
            S['calls'].append([method, path])
            if path.startswith('/paystack/'): return self.paystack(method, path[9:], q, body)
            if path == '/resend/emails': return self.resend(body)
            if path == '/brevo/smtp/email': return self.brevo(body)
        self.out(404, {'message': 'Not found'})

    def paystack(self, method, path, q, b):
        no = lambda code, msg: self.out(code, {'status': False, 'message': msg}); yes = lambda data, msg='ok': self.out(200, {'status': True, 'message': msg, 'data': data})
        if self.headers.get('Authorization') != 'Bearer sk_test_standin': return no(401, 'Invalid key')
        if S['refuse'] and path.startswith(S['refuse']): return no(400, 'Your balance is not enough to fulfil this request')
        T = S['transactions']
        if path == '/balance': return yes([{'currency': 'NGN', 'balance': 150000000}])
        if path == '/transaction/initialize':
            if not b.get('email') or not isinstance(b.get('amount'), int) or b['amount'] < 100: return no(400, 'Invalid amount')
            if b['reference'] in T: return no(400, 'Duplicate Transaction Reference')
            T[b['reference']] = {'amount': b['amount'], 'currency': b.get('currency', 'NGN'), 'email': b['email'], 'status': 'abandoned', 'access_code': 'ac_' + b['reference'].lower(), 'metadata': b.get('metadata')}
            return yes({'authorization_url': 'https://checkout.paystack.com/ac_' + b['reference'].lower(), 'access_code': 'ac_' + b['reference'].lower(), 'reference': b['reference']})
        if path.startswith('/transaction/verify/'):
            t = T.get(unquote(path.rsplit('/', 1)[1]))
            return yes({'status': t['status'], 'amount': t['amount'], 'currency': t['currency'], 'reference': path.rsplit('/', 1)[1]}) if t else no(400, 'Transaction reference not found.')
        if path == '/refund':
            t = T.get(b.get('transaction'))
            if not t or t['status'] not in ('success', 'reversed'): return no(400, 'Transaction not found')
            if t['status'] == 'reversed': return no(400, 'Transaction has been fully reversed')
            t['status'] = 'reversed'; S['refunds'].append({'reference': b['transaction'], 'amount': t['amount'], 'note': b.get('merchant_note')})
            return yes({'status': 'pending', 'amount': t['amount']})
        if path == '/bank': return yes([{'code': '058', 'name': 'Guaranty Trust Bank', 'active': True}, {'code': '044', 'name': 'Access Bank', 'active': True}])
        if path == '/bank/resolve': return yes({'account_name': 'TEST ACCOUNT', 'account_number': q.get('account_number')})
        if path == '/transferrecipient': return yes({'recipient_code': 'RCP_' + b.get('account_number', '')})
        if path == '/transfer':
            S['transfers'].append(b); return yes({'status': 'pending', 'transfer_code': f'TRF_{len(S["transfers"])}', 'reference': b['reference']})
        no(404, 'Not found')

    def resend(self, b):
        if self.headers.get('Authorization') != 'Bearer re_standin': return self.out(401, {'statusCode': 401, 'name': 'validation_error', 'message': 'API key is invalid'})
        if '@unverified.' in b.get('from', ''): return self.out(403, {'statusCode': 403, 'name': 'validation_error', 'message': 'The unverified.com domain is not verified. Please, add and verify your domain on https://resend.com/domains'})
        key = self.headers.get('Idempotency-Key')
        if key and any(m['key'] == key for m in S['mails']): return self.out(200, {'id': 'same'})
        S['mails'].append({'via': 'resend', 'key': key, 'to': b['to'], 'from': b['from'], 'subject': b['subject'], 'text': b.get('text'), 'html': bool(b.get('html'))}); self.out(200, {'id': f'm{len(S["mails"])}'})

    def brevo(self, b):
        if self.headers.get('api-key') != 'xkeysib-standin': return self.out(401, {'code': 'unauthorized', 'message': 'Key not found'})
        S['mails'].append({'via': 'brevo', 'key': None, 'to': [t['email'] for t in b['to']], 'from': b['sender']['email'], 'subject': b['subject'], 'text': b.get('textContent'), 'html': bool(b.get('htmlContent'))}); self.out(201, {'messageId': '<x>'})


def serve(port=8798):
    s = http.server.ThreadingHTTPServer(('127.0.0.1', port), H); s.daemon_threads = True
    return s


if __name__ == '__main__':
    serve(int(sys.argv[1]) if len(sys.argv) > 1 else 8798).serve_forever()
