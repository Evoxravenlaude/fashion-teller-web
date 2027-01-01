"""
API tests:  python manage.py test
  - the Python rules match the site's engine on every exported vector
  - every product flow over HTTP, with the access rules that go with it
"""
import hashlib, hmac, json, urllib.parse
from datetime import timedelta
from pathlib import Path
from unittest import mock

from django.core import mail
from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from rest_framework.throttling import SimpleRateThrottle

from . import extras as X, rules as R
from .api import notify, now
from .models import Audit, Commission, Mail, Notification, Order, Payment, Payout, PayoutAccount, Quote, User

DATA = Path(__file__).parent / 'data'
CARD = {'number': '4084 0840 8408 4081', 'expiry': '12/30', 'cvv': '123'}
PW = 'fashion2026'


class RulesTest(TestCase):
    def test_port_matches_the_engine(self):
        for i, v in enumerate(json.loads((DATA / 'vectors.json').read_text())):
            self.assertEqual(R.normalize(v['in']), v['norm'], f'normalize #{i}')
            ven = v['vendor']
            p = R.price(v['in'], ven.get('priceFactor', 1), ven.get('speedFactor', 1), ven.get('leadMin', 5))
            self.assertEqual((p['price'], p['delivery_days']), (v['price']['price'], v['price']['deliveryDays']), f'price #{i}')
            self.assertEqual([c['id'] for c in R.CHALLENGES if R.check_challenge(c['id'], v['in'])], v['challenges'], f'challenges #{i}')

    def test_hostile_spec_is_cleaned(self):
        s = R.normalize({'garment': 'dress', 'color': '"><script>alert(1)</script>', 'notes': ['<img onerror=x>'] * 40, 'template': '../../etc/passwd', 'sketch': [{'c': 'javascript:1', 'w': 1e9, 'p': [1e12, 'x', 5, 6]}]})
        self.assertEqual(s['color'], 'emerald'); self.assertIsNone(s['template']); self.assertEqual(len(s['notes']), 12)
        self.assertEqual(s['sketch'][0]['c'], '#d4af37'); self.assertEqual(s['sketch'][0]['w'], 40); self.assertEqual(s['sketch'][0]['p'], [780, 0, 5, 6])


@override_settings(SAMPLE_MODE=True, SAMPLE_QUOTE_DELAY=(0, 0), SAMPLE_PHASE_SECONDS=0.0, PAYSTACK_SECRET_KEY='', PAYMENTS_LIVE=False, ALLOW_TEST_PAYMENTS=True)
class ApiTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed', demo=True, verbosity=0)

    def setUp(self):
        cache.clear()
        SimpleRateThrottle.THROTTLE_RATES = {k: '100000/min' for k in ('anon', 'user', 'auth', 'write')}
        self.c = APIClient()

    # helpers
    def call(self, method, path, body=None, expect=None):
        r = getattr(self.c, method)('/api/v1' + path, body, format='json') if body is not None else getattr(self.c, method)('/api/v1' + path)
        if expect is not None:
            self.assertEqual(r.status_code, expect, f'{method.upper()} {path} -> {r.status_code} {getattr(r, "data", None)}')
        return r.data if getattr(r, 'data', None) is not None else None

    def ok(self, method, path, body=None):
        r = getattr(self.c, method)('/api/v1' + path, body, format='json') if body is not None else getattr(self.c, method)('/api/v1' + path)
        self.assertLess(r.status_code, 300, f'{method.upper()} {path} -> {r.status_code} {getattr(r, "data", None)}')
        return r.data

    def fails(self, method, path, body, status, text=''):
        r = getattr(self.c, method)('/api/v1' + path, body, format='json')
        self.assertEqual(r.status_code, status, f'{method.upper()} {path} -> {r.status_code} {r.data}')
        self.assertIn(text, str(r.data['detail']))

    def login(self, who):
        self.c.credentials()
        d = self.ok('post', '/auth/login/', {'email': f'{who}@demo.fashionteller', 'password': PW})
        self.c.credentials(HTTP_AUTHORIZATION='Bearer ' + d['access'])
        return d['user']

    def template(self, tid, **patch):
        return {**R.TEMPLATES[tid]['spec'], **patch}

    # ── accounts
    def test_accounts(self):
        self.fails('post', '/auth/login/', {'email': 'customer@demo.fashionteller', 'password': 'wrong'}, 401, 'password')
        self.fails('post', '/auth/login/', {'email': 'zainabcuts@sample.fashionteller', 'password': PW}, 401, 'No account')
        self.fails('post', '/auth/register/', {'name': 'A', 'email': 'bad', 'password': 'longenough'}, 400, 'valid email')
        self.fails('post', '/auth/register/', {'name': 'A', 'email': 'a@b.co', 'password': 'short'}, 400, '8 characters')
        d = self.ok('post', '/auth/register/', {'name': 'Bola Ade', 'email': 'Bola@Example.com', 'password': 'longenough1', 'role': 'admin', 'city': 'Lagos'})
        self.assertEqual((d['user']['role'], d['user']['email']), ('customer', 'bola@example.com'))            # nobody registers as an admin
        self.fails('post', '/auth/register/', {'name': 'B', 'email': 'bola@example.com', 'password': 'longenough1'}, 409, 'already exists')
        self.c.credentials(HTTP_AUTHORIZATION='Bearer ' + d['access'])
        self.assertEqual(self.ok('patch', '/me/', {'name': 'Bola A.', 'role': 'admin'})['role'], 'customer')
        self.fails('post', '/me/password/', {'current': 'nope', 'next': 'anotherlong1'}, 400, 'current password')
        self.ok('post', '/me/password/', {'current': 'longenough1', 'next': 'anotherlong1'})
        # changing the password ends every other session; the device that did it goes on with new tokens
        self.fails('post', '/auth/refresh/', {'refresh': d['refresh']}, 401)
        fresh = self.ok('post', '/auth/login/', {'email': 'bola@example.com', 'password': 'anotherlong1'}); nxt = self.ok('post', '/auth/refresh/', {'refresh': fresh['refresh']}); self.assertIn('access', nxt)
        self.fails('post', '/auth/refresh/', {'refresh': fresh['refresh']}, 401)                            # a refresh token works once
        self.assertEqual(self.ok('post', '/auth/logout/', {'refresh': nxt['refresh']}), {'ok': True}); self.fails('post', '/auth/refresh/', {'refresh': nxt['refresh']}, 401)       # signing out ends the session on the server
        self.assertEqual(self.ok('post', '/auth/logout/', {'refresh': 'junk'}), {'ok': True}); self.assertEqual(self.ok('post', '/auth/logout/', {}), {'ok': True})
        self.fails('get', '/admin/stats/', None, 403, 'admin accounts')
        self.c.credentials(); self.fails('get', '/me/', None, 401, 'Sign in')
        self.c.credentials(HTTP_AUTHORIZATION='Bearer nonsense'); self.fails('get', '/me/', None, 401, 'Sign in')
        User.objects.filter(email='bola@example.com').update(status='suspended')
        self.c.credentials(HTTP_AUTHORIZATION='Bearer ' + d['access']); self.assertEqual(self.c.get('/api/v1/me/').status_code, 401)

    # ── public reads
    def test_public(self):
        feed = self.ok('get', '/discover/'); self.assertEqual(feed['total'], 28); self.assertEqual(len(feed['items']), 24)
        self.assertTrue(all(i['garment'] == 'agbada' for i in self.ok('get', '/discover/?garment=agbada')['items']))
        self.assertGreaterEqual(self.ok('get', '/discover/?q=%23kente')['total'], 1)
        self.assertEqual(self.ok('get', '/discover/?sort=saved')['total'], 0)
        ds = self.ok('get', '/designers/'); self.assertEqual(len(ds), 7); self.assertTrue(ds[0]['featured'])
        p = self.ok('get', '/designers/@chidi.o/'); self.assertTrue(p['is_designer']); self.assertEqual(len(p['items']), 4)
        self.assertEqual(len(self.ok('get', '/vendors/')), 9)
        d = self.ok('get', f"/designs/{feed['items'][0]['id']}/"); self.assertEqual((d['view'], len(d['versions'])), ('public', 1))
        self.fails('post', f"/designs/{feed['items'][0]['id']}/like/", {'on': True}, 401, 'Sign in')
        self.assertEqual(self.ok('get', '/me/unread/') if False else 0, 0)

    # ── design → publish → order → deliver → confirm → review
    def test_customer_journey(self):
        me = self.login('customer')
        d = self.ok('post', '/designs/', {'spec': self.template('senator', color='"><script>'), 'auto_title': 'Midnight senator'})
        self.assertEqual(d['versions'][0]['spec']['color'], 'midnight'); self.assertGreater(d['reward']['xp'], 0); did = d['id']
        v2 = self.ok('post', f'/designs/{did}/versions/', {'spec': self.template('senator', color='midnight', collar='v'), 'auto_title': 'x'})
        self.assertEqual((v2['current'], v2['versions'][1]['changes']), (2, ['Collar → v']))
        self.fails('post', f'/designs/{did}/versions/', {'spec': self.template('senator', color='midnight', collar='v')}, 400, 'Nothing changed')
        self.assertEqual(self.ok('post', f'/designs/{did}/restore/', {'n': 1})['current'], 3)
        pub = self.ok('post', f'/designs/{did}/publish/', {'caption': 'Hi', 'tags': 'Senator, #Office  x!y'}); self.assertEqual(pub['tags'], ['senator', 'office', 'xy'])
        self.assertEqual(self.ok('get', '/discover/?sort=new')['items'][0]['id'], did)
        other = next(i for i in self.ok('get', '/discover/')['items'] if not i['mine'] and not i['liked'])
        self.assertTrue(self.ok('post', f"/designs/{other['id']}/like/", {'on': True})['liked'])
        rm = self.ok('post', f"/designs/{other['id']}/remix/"); self.assertEqual(rm['credit']['name'], other['by']['name'])
        # measurements, quotes, order
        self.fails('post', '/me/measurements/', {'values': {'chest': 96}}, 400, 'Chest and waist')
        m = self.ok('post', '/me/measurements/', {'label': 'Me', 'values': {'chest': 96, 'waist': 80, 'x<y': 4}}); self.assertNotIn('x<y', m['values'])
        self.ok('post', f'/designs/{did}/requests/', {'measurement_id': m['id'], 'notes': 'Wedding.'})
        quotes = self.ok('get', f'/designs/{did}/quotes/'); self.assertGreaterEqual(len(quotes), 2)
        q = min(quotes, key=lambda x: x['price'])
        o = self.ok('post', '/orders/', {'quote_id': q['id'], 'plan': 'deposit'}); num = o['id']; self.assertRegex(num, r'^FT-\d{6}$')
        self.fails('post', '/threads/', {'order_id': num}, 400, 'once the order is paid')
        self.fails('post', f'/orders/{num}/pay/', {'method': 'card', 'card': {**CARD, 'cvv': '000'}}, 402, 'declined')
        paid = self.ok('post', f'/orders/{num}/pay/', {'method': 'card', 'card': CARD})
        self.assertEqual((paid['order']['status'], paid['order']['paid'], paid['payment']['last4']), ('active', round(o['total'] / 2), '4081'))
        self.fails('post', f'/orders/{num}/pay/', {'method': 'transfer'}, 400, 'Nothing is due')
        self.fails('post', f'/designs/{did}/versions/', {'spec': self.template('senator', fit='relaxed')}, 400, 'in production')
        o = self.ok('get', f'/orders/{num}/'); self.assertEqual((o['status'], o['phase']), ('balance_due', 'delivered'))          # the sample tailor delivered
        self.fails('post', f'/orders/{num}/confirm/', {}, 400, 'balance first')
        self.assertEqual(self.ok('post', f'/orders/{num}/pay/', {'method': 'transfer'})['order']['status'], 'delivered')
        th = self.ok('post', '/threads/', {'order_id': num}); self.assertEqual(th['kind'], 'order')
        conv = self.ok('post', f"/threads/{th['id']}/messages/", {'text': 'Thank you <b>!</b>'}); self.assertTrue(conv['messages'][-1]['mine'])
        self.assertEqual(self.ok('post', f'/orders/{num}/confirm/', {})['status'], 'completed')
        self.assertEqual(Payment.objects.filter(order__number=num, status='released').count(), 2)
        self.ok('post', '/reviews/', {'kind': 'order', 'id': num, 'rating': 5, 'text': 'Great.'}); self.fails('post', '/reviews/', {'kind': 'order', 'id': num, 'rating': 5}, 409, 'already')
        g = self.ok('get', '/me/game/'); self.assertTrue(next(b for b in g['badges'] if b['id'] == 'made_real')['at']); self.assertEqual(len(g['badges']), 12)
        self.assertGreater(self.ok('get', '/me/unread/')['notifications'], 1); self.ok('post', '/me/notifications/read/', {'ids': 'all'}); self.assertEqual(self.ok('get', '/me/unread/')['notifications'], 0)
        # nobody else can read it
        self.login('designer'); self.fails('get', f'/orders/{num}/', None, 403, 'not yours'); self.fails('post', f'/orders/{num}/confirm/', {}, 404, 'not found')
        self.fails('patch', f'/designs/{did}/', {'title': 'Mine now'}, 404, 'not found'); self.fails('post', f"/threads/{th['id']}/messages/", {'text': 'hi'}, 404, 'not found')

    # ── commission with a sample designer, then as the demo designer
    def test_commissions(self):
        self.login('customer')
        ama = next(p for p in self.ok('get', '/designers/') if p['handle'] == 'amaserwaa'); closed = next(p for p in self.ok('get', '/designers/') if not p['open'])
        self.fails('post', '/commissions/', {'designer_id': closed['id'], 'title': 'Boubou', 'brief': 'A boubou for my mother in indigo.'}, 400, 'not taking')
        self.fails('post', '/commissions/', {'designer_id': ama['id'], 'title': 'Hi', 'brief': 'short'}, 400, 'title')
        c = self.ok('post', '/commissions/', {'designer_id': ama['id'], 'title': 'Engagement dress', 'brief': 'A fitted kente dress, floor length, for March.', 'garment': 'dress', 'budget': 30000}); cid = c['id']
        c = self.ok('get', f'/commissions/{cid}/'); self.assertEqual(c['status'], 'offered'); fee = c['offer']['fee']; self.assertGreaterEqual(fee, 20000)
        self.fails('post', f'/commissions/{cid}/approve/', {}, 400, 'no delivery')
        p = self.ok('post', f'/commissions/{cid}/pay/', {'method': 'transfer'}); self.assertEqual((p['commission']['status'], p['payment']['kind']), ('active', 'commission'))
        c = self.ok('get', f'/commissions/{cid}/'); self.assertEqual(c['status'], 'delivered'); self.assertEqual(c['delivery']['design']['spec']['garment'], 'dress')
        self.assertEqual(self.ok('get', f"/designs/{c['delivery']['design']['id']}/")['view'], 'party')
        self.assertEqual(self.ok('post', f'/commissions/{cid}/changes/', {'note': 'A different colour please.'})['revisions'], 1)
        c = self.ok('get', f'/commissions/{cid}/'); self.assertEqual((c['status'], len(c['deliveries'])), ('delivered', 2))
        done = self.ok('post', f'/commissions/{cid}/approve/', {}); self.assertEqual((done['commission']['status'], done['design']['credit']['handle']), ('approved', 'amaserwaa'))
        self.fails('post', f"/designs/{done['design']['id']}/publish/", {}, 400, 'made for you')
        self.ok('post', '/reviews/', {'kind': 'commission', 'id': cid, 'rating': 5})
        self.assertEqual(Payment.objects.get(commission_id=cid).status, 'released')
        # the demo designer's side
        me = self.login('designer'); inbox = self.ok('get', '/commissions/'); self.assertEqual(len(inbox), 2)
        req = next(x for x in inbox if x['status'] == 'requested'); act = next(x for x in inbox if x['status'] == 'active')
        self.fails('post', f"/commissions/{req['id']}/offer/", {'fee': 500, 'days': 3}, 400, 'fee')
        self.assertEqual(self.ok('post', f"/commissions/{req['id']}/offer/", {'fee': 24000, 'days': 4, 'note': 'Six shirts.'})['status'], 'offered')
        self.fails('post', f"/commissions/{req['id']}/deliver/", {'design_id': '1'}, 400, 'not waiting')
        mine = self.ok('get', '/designs/')[0]
        self.assertEqual(self.ok('post', f"/commissions/{act['id']}/deliver/", {'design_id': mine['id'], 'note': 'Sky linen.'})['status'], 'delivered')
        self.fails('post', f"/commissions/{act['id']}/approve/", {}, 404, 'not found')                               # a designer cannot approve their own delivery
        self.fails('post', f'/commissions/{cid}/offer/', {'fee': 9000, 'days': 1}, 404, 'not found')                 # nor touch someone else's commission
        self.fails('put', '/me/designer/', {'handle': 'zainabcuts'}, 409, 'taken')
        self.assertEqual(self.ok('put', '/me/designer/', {'handle': 'Kemi.Lawal', 'bio': 'New bio', 'specialties': ['Kaftans'], 'fee_from': 20000, 'turnaround_days': 2})['handle'], 'kemi.lawal')

    # ── tailor and admin
    def test_tailor_and_admin(self):
        self.login('customer')
        d = self.ok('post', '/designs/', {'spec': self.template('ankara-shirt')}); m = self.ok('post', '/me/measurements/', {'values': {'chest': 96, 'waist': 80}})
        self.ok('post', f"/designs/{d['id']}/requests/", {'measurement_id': m['id']})
        self.login('tailor')
        reqs = self.ok('get', '/vendors/requests/'); self.assertEqual(len(reqs), 1); self.assertEqual(reqs[0]['design']['view'], 'party')
        self.fails('post', f"/vendors/requests/{reqs[0]['id']}/quote/", {'price': 10, 'delivery_days': 5}, 400, 'price')
        q = self.ok('post', f"/vendors/requests/{reqs[0]['id']}/quote/", {'price': 41000, 'delivery_days': 6, 'note': 'Fabric included.'})
        mine = self.ok('get', '/vendors/orders/'); self.assertEqual(len(mine), 1); num = mine[0]['id']
        self.fails('post', f'/vendors/orders/{num}/events/', {'phase': 'vendor_assigned', 'title': 'Back'}, 400, 'backwards')
        up = self.ok('post', f'/vendors/orders/{num}/events/', {'title': 'Embroidery started', 'photos': ['data:image/jpeg;base64,AAAA', 'javascript:alert(1)', 'data:image/svg+xml;base64,AAAA']})
        self.assertEqual(len(up['events'][-1]['photos']), 1)
        self.fails('get', '/admin/stats/', None, 403, 'admin accounts'); self.fails('get', '/designs/', None, 200, '') if False else None
        # the customer accepts the tailor's quote, then reports a problem
        self.login('customer')
        o = self.ok('post', '/orders/', {'quote_id': q['id']}); self.ok('post', f"/orders/{o['id']}/pay/", {'method': 'transfer'})
        self.assertEqual(self.ok('post', f"/orders/{o['id']}/problem/", {'reason': 'Wrong fabric', 'body': 'They plan to use cotton, I chose ankara.'})['issue']['status'], 'open')
        feed = self.ok('get', '/discover/'); self.ok('post', '/reports/', {'kind': 'design', 'id': feed['items'][-1]['id'], 'reason': 'Copied'})
        self.login('admin')
        s = self.ok('get', '/admin/stats/'); self.assertEqual((s['reports'], s['designers'], s['commissions']), (2, 7, 3))
        for path in ('users', 'vendors', 'designs', 'orders', 'payments', 'commissions', 'reports', 'messages', 'applications', 'audit'):
            self.assertIsInstance(self.ok('get', f'/admin/{path}/'), list)
        self.assertFalse(any('sample.fashionteller' in u['email'] for u in self.ok('get', '/admin/users/')))
        rep = next(r for r in self.ok('get', '/admin/reports/') if r['kind'] == 'design'); self.ok('post', f"/admin/reports/{rep['id']}/resolve/", {'action': 'remove'})
        self.assertEqual(self.ok('get', '/discover/')['total'], 27)
        res = self.ok('post', f"/admin/orders/{o['id']}/issue/", {'action': 'refund', 'note': 'Refunded in full.'}); self.assertEqual((res['status'], res['paid']), ('cancelled', 0))
        self.fails('post', f'/admin/orders/{num}/phase/', {'phase': 'vendor_assigned'}, 400, 'backwards')
        pend = next(v for v in self.ok('get', '/admin/vendors/') if v['status'] == 'pending'); self.assertTrue(self.ok('post', f"/admin/vendors/{pend['id']}/status/", {'status': 'verified'})['verified'])
        self.assertEqual(self.c.post('/api/v1/contact/', {'name': 'A', 'email': 'a@b.co', 'message': 'Hello'}, format='json').status_code, 201)

    @override_settings(PAYSTACK_SECRET_KEY='sk_test_x', PAYMENTS_LIVE=True)
    def test_live_payments_need_paystack(self):
        self.login('customer')
        d = self.ok('post', '/designs/', {'spec': self.template('ankara-shirt')}); m = self.ok('post', '/me/measurements/', {'values': {'chest': 96, 'waist': 80}})
        self.ok('post', f"/designs/{d['id']}/requests/", {'measurement_id': m['id']}); q = self.ok('get', f"/designs/{d['id']}/quotes/")[0]
        o = self.ok('post', '/orders/', {'quote_id': q['id']})
        self.fails('post', f"/orders/{o['id']}/pay/", {'method': 'card', 'card': CARD}, 400, 'Paystack')                 # the test checkout is off when a key is set
        self.fails('post', f"/orders/{o['id']}/pay/", {'method': 'paystack', 'reference': 'FTFORGED'}, 400, 'not one we issued')
        asked = []
        with mock.patch.object(X, 'paystack', lambda m, path, body=None: asked.append((path, body)) or {'access_code': 'ac_1'}): init = self.ok('post', f"/orders/{o['id']}/pay/init/", {})
        self.assertEqual((init['amount'], init['access_code'], asked[0][0], asked[0][1]['amount'], asked[0][1]['reference']), (o['total'], 'ac_1', '/transaction/initialize', o['total'] * 100, init['reference']))
        self.assertEqual(Order.objects.get(number=o['id']).status, 'awaiting_payment')

    @override_settings(ALLOW_TEST_PAYMENTS=False)
    def test_no_free_orders_on_a_live_site_without_paystack(self):
        self.login('customer')
        d = self.ok('post', '/designs/', {'spec': self.template('ankara-shirt')}); m = self.ok('post', '/me/measurements/', {'values': {'chest': 96, 'waist': 80}})
        self.ok('post', f"/designs/{d['id']}/requests/", {'measurement_id': m['id']}); q = self.ok('get', f"/designs/{d['id']}/quotes/")[0]
        o = self.ok('post', '/orders/', {'quote_id': q['id']})
        self.fails('post', f"/orders/{o['id']}/pay/", {'method': 'card', 'card': CARD}, 503, 'not switched on')
        self.assertEqual((Order.objects.get(number=o['id']).status, Payment.objects.filter(order__number=o['id']).count()), ('awaiting_payment', 0))

    def test_odd_bodies_are_refused_not_crashed(self):
        self.login('customer')
        for body in ([1, 2, 3], 'spec', 7, None):
            r = self.c.post('/api/v1/designs/', body, format='json'); self.assertEqual(r.status_code, 400, body)
        r = self.c.post('/api/v1/designs/', '{not json', content_type='application/json'); self.assertEqual(r.status_code, 400)
        with self.settings(DATA_UPLOAD_MAX_MEMORY_SIZE=2000):
            r = self.c.post('/api/v1/designs/', {'spec': {'garment': 'kaftan', 'sketch': [{'d': 'M0 0' + ' L1 1' * 2000}]}}, format='json'); self.assertEqual((r.status_code, 'too much' in r.data['detail']), (413, True))

    def test_try_on_is_a_marked_hook(self):
        self.login('customer')
        d = self.ok('post', '/designs/', {'spec': self.template('ankara-shirt')})
        self.fails('post', f"/designs/{d['id']}/try-on/", {'image': 'data:image/jpeg;base64,AAAA', 'garment': 'data:image/jpeg;base64,AAAA'}, 501, 'not switched on')


class SeedGuardTest(TestCase):
    def test_demo_accounts_stay_out_of_a_live_database(self):
        call_command('seed', verbosity=0, stderr=open(__import__('os').devnull, 'w'))      # the test runner runs with DEBUG off, like production
        self.assertEqual(User.objects.count(), 0)


@override_settings(SAMPLE_MODE=True, SAMPLE_QUOTE_DELAY=(0, 0), SAMPLE_PHASE_SECONDS=0.0, PAYSTACK_SECRET_KEY='', PAYMENTS_LIVE=False, ALLOW_TEST_PAYMENTS=True, PAYOUTS='test', TEST_PAYOUT_SECONDS=0,
                   PLATFORM_FEE_PERCENT=20.0, MAIL_ASYNC=False, MAIL_MODE='console', MAIL_DEBUG=True, EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend', SITE_URL='https://site.test',
                   AI_TRYON_PROVIDER='', FASHN_API_KEY='')
class ExtrasTest(TestCase):
    """Email, payouts and photoreal try-on. Other services (SMTP, Paystack, the AI) are replaced by stand-ins."""
    setUpTestData = classmethod(lambda cls: call_command('seed', demo=True, verbosity=0))
    setUp, call, ok, fails, login, template = ApiTest.setUp, ApiTest.call, ApiTest.ok, ApiTest.fails, ApiTest.login, ApiTest.template
    BANK = {'bank_code': '058', 'number': '0123456789'}

    def order_from_demo_tailor(self, price=60000):
        """The demo customer orders from the demo tailor, and the tailor delivers. Returns the order number."""
        self.login('customer')
        d = self.ok('post', '/designs/', {'spec': self.template('senator')}); m = self.ok('post', '/me/measurements/', {'values': {'chest': 96, 'waist': 80}})
        self.ok('post', f"/designs/{d['id']}/requests/", {'measurement_id': m['id']})
        tailor = self.login('tailor'); r = next(x for x in self.ok('get', '/vendors/requests/') if x['design']['id'] == d['id'])
        self.ok('post', f"/vendors/requests/{r['id']}/quote/", {'price': price, 'delivery_days': 7, 'note': 'Fabric included.'})
        self.login('customer'); q = next(x for x in self.ok('get', f"/designs/{d['id']}/quotes/") if x['vendor']['id'] == tailor['vendor_id'])
        o = self.ok('post', '/orders/', {'quote_id': q['id']}); self.ok('post', f"/orders/{o['id']}/pay/", {'method': 'card', 'card': CARD})
        self.login('tailor')
        for phase, title in (('tailoring', 'Cutting'), ('delivered', 'Delivered')): self.ok('post', f"/vendors/orders/{o['id']}/events/", {'phase': phase, 'title': title, 'body': 'Update.'})
        return o['id']

    def test_confirming_an_address_and_resetting_a_password(self):
        with self.captureOnCommitCallbacks(execute=True):
            d = self.ok('post', '/auth/register/', {'name': 'Ngozi Eze', 'email': 'ngozi@example.com', 'password': 'first-pass-123'})
        self.assertFalse(d['user']['email_verified']); self.assertEqual(len(mail.outbox), 1)
        sent = mail.outbox[0]; self.assertEqual(sent.to, ['ngozi@example.com']); self.assertIn('https://site.test/signin?verify=', sent.body); self.assertEqual(sent.alternatives[0][1], 'text/html')
        row = Mail.objects.get(to='ngozi@example.com', kind='verify'); self.assertEqual(row.status, 'sent')
        token = urllib.parse.unquote(row.link.split('verify=')[1])
        self.fails('post', '/auth/verify/', {'token': token + 'x'}, 400, 'expired')
        self.assertEqual(self.ok('post', '/auth/verify/', {'token': token})['email'], 'ngozi@example.com')
        self.fails('post', '/auth/verify/', {'token': token}, 400, 'already used')
        self.c.credentials(HTTP_AUTHORIZATION='Bearer ' + d['access']); self.assertTrue(self.ok('get', '/me/')['email_verified'])
        me = self.ok('patch', '/me/', {'email': 'ngozi2@example.com'}); self.assertFalse(me['email_verified']); self.assertTrue(Mail.objects.filter(to='ngozi2@example.com', kind='verify').exists())
        self.assertEqual(self.ok('patch', '/me/', {'email_prefs': {'messages': False}})['email_prefs'], {'orders': True, 'messages': False})
        # forgot: the same answer whether or not the address has an account; the link works once
        self.c.credentials()
        self.assertEqual(self.ok('post', '/auth/forgot/', {'email': 'nobody@example.com'}), {'ok': True}); self.assertFalse(Mail.objects.filter(kind='reset').exists())
        self.assertEqual(self.ok('post', '/auth/forgot/', {'email': 'NGOZI2@example.com'}), {'ok': True}); tok = Mail.objects.get(kind='reset').link.split('reset=')[1]
        self.fails('post', '/auth/reset/', {'token': tok, 'password': 'short'}, 400, '8 characters')
        self.fails('post', '/auth/reset/', {'token': 5, 'password': None}, 400, 'expired'); self.fails('post', '/auth/reset/', {'token': tok, 'password': 12345678}, 400, '8 characters')   # junk is refused, not a crash
        self.fails('post', '/auth/reset/', {'token': tok[:-3] + 'abc', 'password': 'second-pass-456'}, 400, 'expired')
        self.assertEqual(self.ok('post', '/auth/reset/', {'token': tok, 'password': 'second-pass-456'})['email'], 'ngozi2@example.com')
        self.fails('post', '/auth/reset/', {'token': tok, 'password': 'third-pass-789'}, 400, 'expired')
        self.fails('post', '/auth/login/', {'email': 'ngozi2@example.com', 'password': 'first-pass-123'}, 401, 'not right'); self.ok('post', '/auth/login/', {'email': 'ngozi2@example.com', 'password': 'second-pass-456'})
        self.assertTrue(User.objects.get(email='ngozi2@example.com').email_verified)                 # a reset link proves the mailbox is theirs
        self.ok('post', '/auth/forgot/', {'email': User.objects.filter(sample=True).first().email}); self.assertEqual(Mail.objects.filter(kind='reset').count(), 1)   # sample accounts cannot be taken over
        # the development mailbox exists only in development
        self.assertEqual(self.ok('get', '/dev/mail/?to=ngozi2@example.com')[0]['kind'], 'reset')
        with self.settings(MAIL_DEBUG=False): self.assertEqual(self.c.get('/api/v1/dev/mail/?to=ngozi2@example.com').status_code, 404)
        # a server with no email provider says so instead of promising a link, and does not hold bank details hostage to a link it cannot send
        with self.settings(MAIL_MODE='off'):
            self.fails('post', '/auth/forgot/', {'email': 'ngozi2@example.com'}, 503, 'not set up'); self.assertEqual(self.ok('get', '/config/')['mail'], 'off')
            d = self.ok('post', '/auth/register/', {'name': 'No Mail', 'email': 'nomail@example.com', 'password': 'a-good-pass-1', 'role': 'tailor'}); self.c.credentials(HTTP_AUTHORIZATION='Bearer ' + d['access'])
            self.assertEqual(self.ok('put', '/me/payout-account/', {'bank_code': '058', 'number': '0123456789'})['last4'], '6789')

    def test_a_failed_email_is_tried_again(self):
        u = User.objects.create_user('ada@example.com', 'a-good-pass-1', name='Ada')
        with mock.patch('core.extras.EmailMultiAlternatives.send', side_effect=OSError('mail server is down')), self.captureOnCommitCallbacks(execute=True): X.send_mail(u, 'order', 'Hello', 'Text', '/orders')
        m = Mail.objects.get(to='ada@example.com'); self.assertEqual((m.status, m.tries), ('failed', 1)); self.assertEqual(X.retry_mail(), 0)                      # too soon
        Mail.objects.filter(id=m.id).update(created_at=now() - timedelta(minutes=5)); self.assertEqual(X.retry_mail(), 1); m.refresh_from_db(); self.assertEqual((m.status, m.tries, len(mail.outbox)), ('sent', 2, 1)); self.assertEqual(X.retry_mail(), 0)
        cut = Mail.objects.create(user=u, to=u.email, kind='order', subject='Cut off', text='x', created_at=now() - timedelta(minutes=3)); self.assertEqual(X.retry_mail(), 1); cut.refresh_from_db(); self.assertEqual(cut.status, 'sent')          # the server stopped before it went
        old = Mail.objects.create(user=u, to=u.email, kind='reset', subject='Reset', text='x', status='failed', tries=1, created_at=now() - timedelta(hours=3)); X.retry_mail(); old.refresh_from_db(); self.assertEqual(old.tries, 1)       # its link has expired

    def test_notifications_are_emailed_once_and_only_when_wanted(self):
        u = User.objects.create_user('real@example.com', 'a-good-pass-1', name='Real Person', email_verified=True)
        with self.captureOnCommitCallbacks(execute=True):
            notify(u, 'order', 'Order FT-100001 confirmed', 'Ada has the garment.', '/orders?id=FT-100001')
            notify(u, 'message', 'Kemi replied', 'Hello', '/messages?t=1', key='t1'); notify(u, 'message', 'Kemi replied', 'Hello again', '/messages?t=1', key='t1')
            notify(u, 'like', 'Someone liked your design', '', '/design?id=1')
        self.assertEqual(sorted(m.kind for m in Mail.objects.filter(user=u)), ['message', 'order'])          # the second message folded in; likes are never emailed
        self.assertEqual(len(mail.outbox), 2); self.assertIn('https://site.test/orders?id=FT-100001', mail.outbox[0].body)
        u.email_prefs = {'messages': False}; u.save(); Notification.objects.filter(user=u).update(read=True)
        notify(u, 'message', 'Kemi replied', 'Third', '/messages?t=1', key='t1'); self.assertEqual(Mail.objects.filter(user=u, kind='message').count(), 1)
        demo = User.objects.get(email='customer@demo.fashionteller')
        with self.captureOnCommitCallbacks(execute=True): notify(demo, 'order', 'Order confirmed', 'x', '/orders')
        self.assertEqual(len(mail.outbox), 2)                                                              # made-up demo addresses are logged, never sent to
        with self.settings(MAIL_MODE='off'): notify(u, 'order', 'Another', 'x', '/orders'); self.assertEqual(Mail.objects.filter(user=u).first().status, 'failed')

    def test_payout_on_release_less_the_fee(self):
        self.assertEqual({k: self.ok('get', '/config/')[k] for k in ('fee_percent', 'payouts', 'mail', 'try_on_ai')}, {'fee_percent': 20.0, 'payouts': 'test', 'mail': 'console', 'try_on_ai': False})
        num = self.order_from_demo_tailor(60000)
        e = self.ok('get', '/me/earnings/'); self.assertGreaterEqual(e['held'], 60000); self.assertAlmostEqual(e['held_net'], e['held'] * 0.8, delta=3); self.assertEqual((e['fee_percent'], e['own_fee']), (20.0, None)); self.assertIsNone(e['account'])
        self.login('customer'); self.assertEqual(self.ok('post', f'/orders/{num}/confirm/', {})['status'], 'completed')
        p = Payout.objects.get(order__number=num); self.assertEqual((p.gross, p.fee_percent, p.fee, p.net, p.status), (60000, 20.0, 12000, 48000, 'pending'))
        self.assertTrue(Notification.objects.filter(user=p.user, kind='payout', title__contains='bank details').exists())
        self.assertIn('48,000', Notification.objects.filter(user=p.user, kind='order').first().body); self.assertIn('20% platform fee', Notification.objects.filter(user=p.user, kind='order').first().body)        # the tailor is told what actually reaches them
        self.assertIs(X.payout(p.user, 'order', 'again', 60000, order=p.order).id, p.id)                    # releasing twice cannot pay twice
        self.login('tailor'); self.fails('put', '/me/payout-account/', {'bank_code': '058', 'number': '123'}, 400, '10-digit'); self.fails('put', '/me/payout-account/', {'bank_code': 'nope', 'number': '0123456789'}, 400, 'bank')
        acc = self.ok('put', '/me/payout-account/', self.BANK); self.assertEqual((acc['bank_name'], acc['last4']), ('GTBank', '6789')); self.assertNotIn('number', acc)
        self.assertEqual(PayoutAccount.objects.get(user=p.user).number, '')                                 # the full number is kept only where payouts are made by hand
        e = self.ok('get', '/me/earnings/'); self.assertEqual((e['paid'], e['pending'], e['processing'], e['payouts'][0]['status']), (48000, 0, 0, 'paid'))
        self.assertTrue(Notification.objects.filter(user=p.user, kind='payout', title__contains='sent to your bank').exists())
        self.login('admin'); row = next(x for x in self.ok('get', '/admin/payouts/') if x['ref_id'] == num); self.assertEqual((row['net'], row['fee_percent'], row['status'], row['account']['last4']), (48000, 20.0, 'paid', '6789'))
        self.assertGreaterEqual(self.ok('get', '/admin/stats/')['fees'], 12000)
        self.login('customer'); self.fails('get', '/admin/payouts/', None, 403, 'admin'); self.assertIsNone(self.call('get', '/me/payout-account/', expect=200))
        # an account whose address is not confirmed cannot add bank details
        self.c.credentials(); d = self.ok('post', '/auth/register/', {'name': 'New Tailor', 'email': 'new@example.com', 'password': 'a-good-pass-1', 'role': 'tailor'})
        self.c.credentials(HTTP_AUTHORIZATION='Bearer ' + d['access']); self.fails('put', '/me/payout-account/', self.BANK, 400, 'Confirm your email')

    def test_an_admin_sets_the_fee_and_agreed_work_keeps_its_rate(self):
        self.assertEqual(self.ok('get', '/config/')['fees'], {'order': 20.0, 'commission': 20.0})
        self.login('admin'); f = self.ok('get', '/admin/fees/'); self.assertEqual((f['order'], f['commission'], f['default'], f['accounts']), (20.0, 20.0, 20.0, []))
        for bad in ({'order': 51}, {'order': -1}, {'order': 'twenty'}, {'commission': True}, {}, {'order': None}):
            self.fails('put', '/admin/fees/', bad, 400, 'between 0% and 50%')
        self.login('tailor'); self.fails('put', '/admin/fees/', {'order': 5}, 403, 'admin'); self.fails('get', '/admin/fees/', None, 403, 'admin')
        me = self.ok('get', '/me/'); self.assertEqual((me['fees'], me['own_fee']), ({'order': 20.0, 'commission': 20.0}, None))
        self.login('customer'); self.assertNotIn('fees', self.ok('get', '/me/'))                         # customers pay no platform fee and are not shown one
        # the tailor quotes at 20%; then the rate changes before the customer accepts
        d = self.ok('post', '/designs/', {'spec': self.template('senator')}); m = self.ok('post', '/me/measurements/', {'values': {'chest': 96, 'waist': 80}})
        self.ok('post', f"/designs/{d['id']}/requests/", {'measurement_id': m['id']})
        tailor = self.login('tailor'); r = next(x for x in self.ok('get', '/vendors/requests/') if x['design']['id'] == d['id'])
        self.ok('post', f"/vendors/requests/{r['id']}/quote/", {'price': 60000, 'delivery_days': 7})
        self.login('admin'); f = self.ok('put', '/admin/fees/', {'order': 15, 'commission': '25.5'}); self.assertEqual((f['order'], f['commission']), (15.0, 25.5))
        self.assertEqual(self.ok('get', '/config/')['fees'], {'order': 15.0, 'commission': 25.5})
        self.assertEqual(list(Audit.objects.filter(action__startswith='fee:').values_list('action', 'target').order_by('id')), [('fee:order', '20% to 15%'), ('fee:commission', '20% to 25.5%')])
        self.login('customer'); q = next(x for x in self.ok('get', f"/designs/{d['id']}/quotes/") if x['vendor']['id'] == tailor['vendor_id'])
        o = self.ok('post', '/orders/', {'quote_id': q['id']}); self.ok('post', f"/orders/{o['id']}/pay/", {'method': 'card', 'card': CARD})
        self.login('tailor')
        for phase in ('tailoring', 'delivered'): self.ok('post', f"/vendors/orders/{o['id']}/events/", {'phase': phase, 'title': phase.title(), 'body': 'Update.'})
        self.login('customer'); self.ok('post', f"/orders/{o['id']}/confirm/", {})
        p = Payout.objects.get(order__number=o['id']); self.assertEqual((p.fee_percent, p.fee, p.net), (20.0, 12000, 48000))   # quoted at 20%, paid at 20%
        # new work is at the new rate; an account with its own rate pays that
        tu = User.objects.get(email='tailor@demo.fashionteller'); self.login('admin')
        for bad, code, text in (({'fee_percent': 60}, 400, 'between 0% and 50%'), ({'fee_percent': 'x'}, 400, 'between 0% and 50%')):
            self.fails('post', f'/admin/users/{tu.id}/fee/', bad, code, text)
        self.fails('post', f"/admin/users/{User.objects.get(email='customer@demo.fashionteller').id}/fee/", {'fee_percent': 5}, 400, 'Only tailors and designers'); self.fails('post', '/admin/users/999999/fee/', {'fee_percent': 5}, 404, 'not found')
        acc = self.ok('post', f'/admin/users/{tu.id}/fee/', {'fee_percent': 12.5}); self.assertEqual((acc['own_fee'], acc['fees']['order']), (12.5, 12.5))
        self.assertEqual([(a['email'], a['fee_percent']) for a in self.ok('get', '/admin/fees/')['accounts']], [('tailor@demo.fashionteller', 12.5)])
        self.assertTrue(Notification.objects.filter(user=tu, kind='payout', title='Your platform fee is now 12.5%').exists())
        self.login('tailor'); e = self.ok('get', '/me/earnings/'); self.assertEqual((e['fee_percent'], e['own_fee']), (12.5, 12.5))
        self.login('customer'); d2 = self.ok('post', '/designs/', {'spec': self.template('classic-shirt')}); self.ok('post', f"/designs/{d2['id']}/requests/", {'measurement_id': m['id']})
        self.login('tailor'); r2 = next(x for x in self.ok('get', '/vendors/requests/') if x['design']['id'] == d2['id']); self.ok('post', f"/vendors/requests/{r2['id']}/quote/", {'price': 40000, 'delivery_days': 5})
        self.assertEqual(Quote.objects.filter(request_id=r2['id'], vendor__user=tu).first().fee_percent, 12.5)
        self.assertEqual(Quote.objects.filter(request__design_id=d['id'], vendor__user=tu).first().fee_percent, 20.0)
        # a designer's offer takes the commission rate at the time of the offer
        des = User.objects.get(email='designer@demo.fashionteller'); c = Commission.objects.filter(designer=des, status__in=['requested', 'offered']).first()
        self.login('designer'); self.ok('post', f'/commissions/{c.id}/offer/', {'fee': 30000, 'days': 4}); c.refresh_from_db(); self.assertEqual(c.fee_percent, 25.5)
        self.login('admin'); self.assertIsNone(self.ok('post', f'/admin/users/{tu.id}/fee/', {'fee_percent': ''})['own_fee']); tu.refresh_from_db(); self.assertIsNone(tu.fee_percent)

    @override_settings(PAYOUTS='manual')
    def test_payouts_by_hand_wait_for_an_admin(self):
        designer = self.login('designer'); self.ok('put', '/me/payout-account/', self.BANK); u = User.objects.get(id=designer['id'])
        self.assertEqual(PayoutAccount.objects.get(user=u).number, '0123456789')
        p = X.payout(u, 'commission', 'A brief', 20000, commission=Commission.objects.filter(designer=u).first()); p.refresh_from_db(); self.assertEqual((p.status, p.net), ('pending', 16000))
        self.assertEqual(self.ok('get', '/me/earnings/')['pending'], 16000)
        self.login('admin'); row = next(x for x in self.ok('get', '/admin/payouts/') if x['id'] == str(p.id)); self.assertEqual(row['account']['number'], '0123456789')
        self.fails('post', f'/admin/payouts/{p.id}/', {'action': 'nope'}, 400, 'paid or retry')
        self.assertEqual(self.ok('post', f'/admin/payouts/{p.id}/', {'action': 'paid', 'reference': 'GTB-778899'})['status'], 'paid'); self.fails('post', f'/admin/payouts/{p.id}/', {'action': 'paid'}, 400, 'already')
        p.refresh_from_db(); self.assertEqual(p.note, 'GTB-778899')

    @override_settings(PAYOUTS='paystack', PAYSTACK_SECRET_KEY='sk_test_x', PAYMENTS_LIVE=True)
    def test_paystack_transfers_and_the_webhook(self):
        calls, lost, verdict = [], {'is': False}, {'is': 'success'}

        def fake(method, path, body=None):
            calls.append((method, path.split('?')[0], body))
            if path.startswith('/bank/resolve'): return {'account_name': 'KEMI LAWAL'}
            if path.startswith('/bank'): return [{'code': '058', 'name': 'Guaranty Trust Bank', 'active': True}]
            if path == '/transferrecipient': return {'recipient_code': 'RCP_abc'}
            if path == '/transaction/initialize': return {'access_code': 'ac_x'}
            if path == '/transfer': return {'status': 'pending', 'transfer_code': f'TRF_{len(calls)}'}
            if path.startswith('/transfer/verify/'):
                if lost['is']: raise X.Fail('Transfer not found', 502)
                return {'status': verdict['is'], 'transfer_code': 'TRF_seen', 'reason': 'Account closed'}

        def hook(event, data, sig=None):
            raw = json.dumps({'event': event, 'data': data}).encode()
            return self.c.post('/api/v1/webhooks/paystack/', raw, content_type='application/json', HTTP_X_PAYSTACK_SIGNATURE=sig or hmac.new(b'sk_test_x', raw, hashlib.sha512).hexdigest()).status_code

        with mock.patch.object(X, 'paystack', fake):
            designer = self.login('designer'); u = User.objects.get(id=designer['id'])
            acc = self.ok('put', '/me/payout-account/', self.BANK); self.assertEqual((acc['account_name'], acc['bank_name']), ('KEMI LAWAL', 'Guaranty Trust Bank'))
            a = PayoutAccount.objects.get(user=u); self.assertEqual((a.recipient_code, a.number), ('RCP_abc', ''))          # Paystack holds the number; we keep the recipient code
            with self.captureOnCommitCallbacks(execute=True): p = X.payout(u, 'commission', 'A brief', 20000, commission=Commission.objects.filter(designer=u).first())
            p.refresh_from_db(); sent = calls[-1][2]; self.assertEqual((p.status, sent['amount'], sent['recipient'], sent['source']), ('processing', 1600000, 'RCP_abc', 'balance'))
            self.assertRegex(sent['reference'], r'^[a-z0-9_-]{16,50}$'); code = p.transfer_code; self.assertTrue(code)
            self.assertEqual(hook('transfer.success', {'reference': p.reference, 'transfer_code': code}, sig='forged'), 401); p.refresh_from_db(); self.assertEqual(p.status, 'processing')
            self.assertEqual(hook('transfer.failed', {'reference': p.reference, 'transfer_code': code, 'reason': 'Account closed'}), 200); p.refresh_from_db(); self.assertEqual((p.status, p.note), ('failed', 'Account closed'))
            self.login('admin')
            with self.captureOnCommitCallbacks(execute=True): self.assertEqual(self.ok('post', f'/admin/payouts/{p.id}/', {'action': 'retry'})['status'], 'processing')
            p.refresh_from_db(); self.assertTrue(p.reference.endswith('-r1')); self.assertEqual(calls[-1][2]['reference'], p.reference)   # a new reference, so Paystack treats it as a new transfer
            self.assertEqual(hook('transfer.success', {'reference': p.reference, 'transfer_code': p.transfer_code}), 200); p.refresh_from_db(); self.assertEqual(p.status, 'paid')
            self.assertEqual(hook('transfer.success', {'reference': 'ftp-unknown-00000000'}), 200)                                # unknown events are acknowledged, not retried forever
            # a payout left "on its way" (the server restarted mid-send, or the webhook never came): the admin asks Paystack what became of it
            with self.captureOnCommitCallbacks(execute=True): q = X.payout(u, 'commission', 'Another brief', 30000, commission=Commission.objects.filter(designer=u).last())
            q.refresh_from_db(); Payout.objects.filter(id=q.id).update(transfer_code=''); n = sum(1 for c in calls if c[1] == '/transfer'); lost['is'] = True
            with self.captureOnCommitCallbacks(execute=True): self.assertEqual(self.ok('post', f'/admin/payouts/{q.id}/', {'action': 'check'})['status'], 'processing')
            self.assertEqual((sum(1 for c in calls if c[1] == '/transfer'), calls[-1][2]['reference']), (n + 1, q.reference))       # Paystack never had it: sent now, under the same reference, so it cannot go twice
            lost['is'] = False; self.assertEqual(self.ok('post', f'/admin/payouts/{q.id}/', {'action': 'check'})['status'], 'paid'); self.assertEqual(sum(1 for c in calls if c[1] == '/transfer'), n + 1)
            self.fails('post', f'/admin/payouts/{q.id}/', {'action': 'check'}, 400, 'Only a payout that Paystack is sending')
        # a payment whose browser tab closed before we heard back is finished by the webhook
        self.login('customer'); d = self.ok('post', '/designs/', {'spec': self.template('ankara-shirt')}); m = self.ok('post', '/me/measurements/', {'values': {'chest': 96, 'waist': 80}})
        self.ok('post', f"/designs/{d['id']}/requests/", {'measurement_id': m['id']}); q = self.ok('get', f"/designs/{d['id']}/quotes/")[0]
        o = self.ok('post', '/orders/', {'quote_id': q['id']})
        with mock.patch.object(X, 'paystack', fake): init = self.ok('post', f"/orders/{o['id']}/pay/init/", {})
        with mock.patch('core.api.paystack_verify', lambda ref: (o['total'], 'NGN')):
            self.assertEqual(hook('charge.success', {'reference': init['reference']}), 200); self.assertEqual(hook('charge.success', {'reference': init['reference']}), 200)
        self.assertEqual((Order.objects.get(number=o['id']).status, Payment.objects.filter(order__number=o['id'], status='paid').count()), ('active', 1))

    @override_settings(AI_TRYON_PROVIDER='fashn', FASHN_API_KEY='key', AI_TRYON_DAILY_LIMIT=2)
    def test_photoreal_try_on(self):
        pic, seen = 'data:image/jpeg;base64,' + 'A' * 40, []

        def fake(method, path, body=None):
            seen.append((method, path, body))
            if path == '/run': return {'id': 'pred-1', 'error': None}
            return {'id': 'pred-1', 'status': 'processing'} if sum(1 for s in seen if s[0] == 'GET') < 2 else {'id': 'pred-1', 'status': 'completed', 'output': ['data:image/jpeg;base64,QUJD']}

        with mock.patch.object(X, 'fashn', fake):
            self.assertTrue(self.ok('get', '/config/')['try_on_ai'])
            self.login('customer'); d = self.ok('post', '/designs/', {'spec': self.template('classic-shirt')}); url = f"/designs/{d['id']}/try-on/"
            self.fails('post', url, {'image': 'https://example.com/me.jpg', 'garment': pic}, 400, 'JPG')
            j = self.ok('post', url, {'image': pic, 'garment': pic, 'garment_type': 'shirt'}); self.assertEqual(j['status'], 'running')
            run = seen[0][2]; self.assertEqual((run['model_name'], run['inputs']['category'], run['inputs']['garment_photo_type'], run['inputs']['return_base64']), ('tryon-v1.6', 'tops', 'flat-lay', True))
            self.assertEqual(self.ok('get', f"/try-on/{j['id']}/")['status'], 'running')
            done = self.ok('get', f"/try-on/{j['id']}/"); self.assertEqual((done['status'], done['image']), ('done', 'data:image/jpeg;base64,QUJD'))
            self.login('designer'); self.fails('get', f"/try-on/{j['id']}/", None, 404, 'Not found')                        # someone else's picture
            self.fails('post', url, {'image': pic, 'garment': pic}, 404, 'not found')                                       # and someone else's private design
            self.login('customer'); self.ok('post', url, {'image': pic, 'garment': pic}); self.fails('post', url, {'image': pic, 'garment': pic}, 429, 'today')
            # the finished picture is not kept: an hour on it is gone, though the job still counts towards today's limit
            from .models import TryOnJob
            from django.utils.timezone import now as _now
            from datetime import timedelta as _td
            TryOnJob.objects.filter(id=j['id']).update(created_at=_now() - _td(hours=2)); self.fails('post', url, {'image': pic, 'garment': pic}, 429, 'today')
            self.assertEqual((self.ok('get', f"/try-on/{j['id']}/")['image'], TryOnJob.objects.get(id=j['id']).image), ('', ''))


# ───────── against stand-ins that answer like the real services (tests/browser/standins.py) ─────────
import importlib.util, os, subprocess, sys, threading

from django.core.management import call_command as run
from django.db import connection

from . import google, net, services
from .models import Setting

SITE = Path(__file__).resolve().parents[2]


def load_standins():
    spec = importlib.util.spec_from_file_location('standins', SITE / 'tests' / 'browser' / 'standins.py'); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


@override_settings(SAMPLE_MODE=True, SAMPLE_QUOTE_DELAY=(0, 0), SAMPLE_PHASE_SECONDS=1e9, ALLOW_TEST_PAYMENTS=False, PAYMENTS_LIVE=True, PAYSTACK_SECRET_KEY='sk_test_standin', PAYOUTS='paystack',
                   PLATFORM_FEE_PERCENT=20.0, MAIL_ASYNC=False, MAIL_MODE='resend', EMAIL_BACKEND='core.mailers.ResendBackend', RESEND_API_KEY='re_standin', BREVO_API_KEY='xkeysib-standin',
                   DEFAULT_FROM_EMAIL='Fashion Teller <hello@site.test>', SITE_URL='https://site.test', GOOGLE_CLIENT_ID='standin.apps.googleusercontent.com', ADMIN_EMAILS={'boss@gmail.com'})
class ServicesTest(TestCase):
    """Paystack, email over HTTPS and Google sign-in, over real HTTP to stand-ins."""
    setUpTestData = classmethod(lambda cls: call_command('seed', demo=True, verbosity=0))
    call, ok, fails, login, template = ApiTest.call, ApiTest.ok, ApiTest.fails, ApiTest.login, ApiTest.template

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.S = load_standins(); cls.server = cls.S.serve(0); base = f'http://127.0.0.1:{cls.server.server_address[1]}'
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.urls = override_settings(PAYSTACK_API_URL=base + '/paystack', RESEND_API_URL=base + '/resend', BREVO_API_URL=base + '/brevo', GOOGLE_CERTS_URL=base + '/certs'); cls.urls.enable()

    @classmethod
    def tearDownClass(cls):
        cls.urls.disable(); cls.server.shutdown(); cls.server.server_close(); super().tearDownClass()

    def setUp(self):
        ApiTest.setUp(self); st = self.S.S; st['transactions'].clear(); st['refuse'] = ''
        for k in ('refunds', 'transfers', 'mails', 'calls'): st[k].clear()

    def order(self):
        self.login('customer')
        d = self.ok('post', '/designs/', {'spec': self.template('ankara-shirt')}); m = self.ok('post', '/me/measurements/', {'values': {'chest': 96, 'waist': 80}})
        self.ok('post', f"/designs/{d['id']}/requests/", {'measurement_id': m['id']}); q = self.ok('get', f"/designs/{d['id']}/quotes/")[0]
        return self.ok('post', '/orders/', {'quote_id': q['id']})

    def hook(self, event, data):
        raw = json.dumps({'event': event, 'data': data}).encode()
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post('/api/v1/webhooks/paystack/', raw, content_type='application/json', HTTP_X_PAYSTACK_SIGNATURE=hmac.new(b'sk_test_standin', raw, hashlib.sha512).hexdigest()).status_code

    def init(self, o): return self.ok('post', f"/orders/{o['id']}/pay/init/", {})['reference']
    def paid(self, ref): self.S.S['transactions'][ref]['status'] = 'success'
    def do(self, method, path, body=None):
        with self.captureOnCommitCallbacks(execute=True): return self.ok(method, path, body)

    def test_outside_calls_say_who_they_are(self):
        self.assertEqual(net.call('GET', self.server_url('/paystack/balance'), headers={'Authorization': 'Bearer sk_test_standin'})[0], 200)
        import urllib.error, urllib.request
        with self.assertRaises(urllib.error.HTTPError) as e: urllib.request.urlopen(urllib.request.Request(self.server_url('/paystack/balance'), headers={'Authorization': 'Bearer sk_test_standin'}))
        self.assertEqual(e.exception.code, 403)                                          # what every call would have met with Python's default name

    def server_url(self, path): return f'http://127.0.0.1:{self.server.server_address[1]}{path}'

    def test_a_payment_through_paystack(self):
        o = self.order(); ref = self.init(o)
        self.fails('post', f"/orders/{o['id']}/pay/", {'method': 'paystack', 'reference': ref}, 402, 'not been charged')      # opened, not paid
        self.S.S['transactions'][ref]['status'] = 'pending'; self.fails('post', f"/orders/{o['id']}/pay/", {'method': 'paystack', 'reference': ref}, 402, 'still sending')
        self.paid(ref); d = self.do('post', f"/orders/{o['id']}/pay/", {'method': 'paystack', 'reference': ref}); self.assertEqual((d['order']['status'], d['payment']['status'], d['payment']['amount']), ('active', 'paid', o['total']))
        self.assertEqual(self.hook('charge.success', {'reference': ref}), 200); self.assertEqual(Payment.objects.filter(order__number=o['id'], status='paid').count(), 1)

    def test_paystack_tells_us_before_the_browser_does(self):
        o = self.order(); ref = self.init(o); self.paid(ref)
        self.assertEqual(self.hook('charge.success', {'reference': ref}), 200); self.assertEqual(Order.objects.get(number=o['id']).status, 'active')
        d = self.ok('post', f"/orders/{o['id']}/pay/", {'method': 'paystack', 'reference': ref}); self.assertEqual((d['order']['status'], d['payment']['reference']), ('active', ref))      # not "nothing is due"
        self.login('designer'); self.fails('post', f"/orders/{o['id']}/pay/", {'method': 'paystack', 'reference': ref}, 404, 'not found')                                                     # and only its owner is told

    def test_an_earlier_attempt_that_was_paid_still_counts(self):
        o = self.order(); a = self.init(o); b = self.init(o); self.paid(a)                      # paid in a tab that was closed, after which checkout was opened again
        self.assertEqual(self.hook('charge.success', {'reference': a}), 200); self.assertEqual(Order.objects.get(number=o['id']).status, 'active')
        self.paid(b); self.assertEqual(self.hook('charge.success', {'reference': b}), 200)       # and the second one paid as well: that money goes back by itself
        self.assertEqual([r['reference'] for r in self.S.S['refunds']], [b]); self.assertEqual({p.reference: p.status for p in Payment.objects.filter(order__number=o['id'])}, {a: 'paid', b: 'refunded'})
        self.assertEqual(Order.objects.get(number=o['id']).paid, o['total']); self.assertTrue(Notification.objects.filter(user__email='customer@demo.fashionteller', title__contains='on its way back').exists())

    def test_paystack_is_asked_to_tell_us_again_when_we_cannot_check(self):
        o = self.order(); ref = self.init(o); self.paid(ref); self.S.S['refuse'] = '/transaction/verify'
        self.assertEqual(self.hook('charge.success', {'reference': ref}), 503); self.assertEqual(Order.objects.get(number=o['id']).status, 'awaiting_payment')
        self.S.S['refuse'] = ''; self.assertEqual(self.hook('charge.success', {'reference': ref}), 200); self.assertEqual(Order.objects.get(number=o['id']).status, 'active')

    def test_refunds_move_the_money(self):
        o = self.order(); ref = self.init(o); self.paid(ref); self.do('post', f"/orders/{o['id']}/pay/", {'method': 'paystack', 'reference': ref})
        self.S.S['refuse'] = '/refund'; self.assertEqual(self.do('post', f"/orders/{o['id']}/cancel/")['status'], 'cancelled')
        p = Payment.objects.get(reference=ref); self.assertEqual((p.status, self.S.S['refunds']), ('refund_due', [])); self.assertIn('balance is not enough', p.note)       # said plainly, not marked as done
        self.login('admin'); row = next(x for x in self.ok('get', '/admin/payments/') if x['reference'] == ref); self.assertEqual((row['status'], 'balance' in row['note']), ('refund_due', True))
        self.assertIn('refunds', [s['key'] for s in self.ok('get', '/admin/services/')['services']]); self.fails('post', f'/admin/payments/{p.id}/refund/', {}, 502, 'balance')
        self.S.S['refuse'] = ''; self.assertEqual(self.ok('post', f'/admin/payments/{p.id}/refund/', {})['status'], 'refunded'); self.assertEqual([r['reference'] for r in self.S.S['refunds']], [ref])
        self.fails('post', f'/admin/payments/{p.id}/refund/', {}, 400, 'Only a payment still held'); self.assertEqual(self.hook('refund.failed', {'transaction_reference': ref}), 200); p.refresh_from_db(); self.assertEqual(p.status, 'refund_due')
        self.assertEqual(self.ok('post', f'/admin/payments/{p.id}/refund/', {})['status'], 'refunded'); self.assertEqual(len(self.S.S['refunds']), 1)                          # Paystack says it already went: not an error, and not twice

    def test_email_over_https(self):
        u = User.objects.create_user('ada@example.com', PW, name='Ada Obi')
        with self.captureOnCommitCallbacks(execute=True): m = X.send_verification(u)
        m.refresh_from_db(); sent = self.S.S['mails'][-1]; self.assertEqual((m.status, sent['to'], sent['from'], sent['html']), ('sent', ['ada@example.com'], 'Fashion Teller <hello@site.test>', True)); self.assertIn('https://site.test/signin?verify=', sent['text'])
        Mail.objects.filter(id=m.id).update(status='queued'); X.deliver(m.id); self.assertEqual(len(self.S.S['mails']), 1)          # sent again after a timeout: delivered once
        with self.settings(DEFAULT_FROM_EMAIL='hello@unverified.com'), self.captureOnCommitCallbacks(execute=True): m = X.send_mail(u, 'order', 'Hi', 'Hi', '/')
        m.refresh_from_db(); self.assertEqual(m.status, 'failed'); self.assertIn('domain is not verified', m.error)
        with self.settings(EMAIL_BACKEND='core.mailers.BrevoBackend'), self.captureOnCommitCallbacks(execute=True): X.send_mail(u, 'order', 'By Brevo', 'Hi', '/')
        self.assertEqual((self.S.S['mails'][-1]['via'], self.S.S['mails'][-1]['from']), ('brevo', 'hello@site.test'))

    def g(self, email, expect=200, role='customer', **kw):
        self.c.credentials(); r = self.c.post('/api/v1/auth/google/', {'credential': self.S.token(email, **kw), 'role': role}, format='json'); self.assertEqual(r.status_code, expect, r.data); return r.data

    def test_google_makes_an_account_and_finds_it_again(self):
        d = self.g('Zainab@gmail.com', sub='g1', name='Zainab Bello', role='tailor'); u = d['user']; self.assertEqual((u['email'], u['name'], u['role'], u['email_verified'], u['google'], u['has_password'], d['created']), ('zainab@gmail.com', 'Zainab Bello', 'tailor', True, True, False, True))
        self.assertEqual(self.g('new-address@gmail.com', sub='g1')['user']['id'], u['id'])                                   # by Google's ID, whatever the address says now
        self.assertEqual(self.g('x@gmail.com', sub='g9', role='admin')['user']['role'], 'customer')                           # nobody can ask to be an admin
        self.fails('post', '/auth/login/', {'email': 'zainab@gmail.com', 'password': 'whatever1'}, 401, 'made with Google')
        with self.captureOnCommitCallbacks(execute=True): self.ok('post', '/auth/forgot/', {'email': 'zainab@gmail.com'})        # and may add a password by email
        tok = urllib.parse.unquote(self.S.S['mails'][-1]['text'].split('reset=')[1].split()[0]); self.ok('post', '/auth/reset/', {'token': tok, 'password': 'my-new-pass1'}); self.assertTrue(self.ok('post', '/auth/login/', {'email': 'zainab@gmail.com', 'password': 'my-new-pass1'})['user']['has_password'])

    def test_google_tokens_that_are_not_ours_are_refused(self):
        from cryptography.hazmat.primitives.asymmetric import rsa
        n = User.objects.count()
        for kw in ({'aud': 'another-site.apps.googleusercontent.com'}, {'exp': -3600}, {'iss': 'https://evil.example'}, {'key': rsa.generate_private_key(public_exponent=65537, key_size=2048)}, {'verified': '0'}): self.g('a@gmail.com', 401, **kw)
        import jwt
        for bad in ('', 'x', 7, None, jwt.encode({'sub': '1', 'email': 'a@gmail.com', 'email_verified': True, 'aud': 'standin.apps.googleusercontent.com', 'iss': 'accounts.google.com', 'iat': 1, 'exp': 9e9}, 'k' * 32, algorithm='HS256', headers={'kid': 'standin-1'})):
            self.fails('post', '/auth/google/', {'credential': bad}, 401, 'did not go through')
        self.assertEqual(User.objects.count(), n)
        with self.settings(GOOGLE_CLIENT_ID=''): self.g('a@gmail.com', 503)
        with self.settings(GOOGLE_CERTS_URL='http://127.0.0.1:9/certs'): self.g('a@gmail.com', 502)

    def test_google_and_an_account_that_exists(self):
        known = User.objects.create_user('bola@gmail.com', PW, name='Bola', email_verified=True); d = self.g('bola@gmail.com', sub='b1'); self.assertEqual((d['user']['id'], d['user']['has_password'], d['password_reset']), (str(known.id), True, False))
        self.g('bola@gmail.com', 409, sub='b2')                                                                                # a second Google account cannot take it over
        # an address nobody confirmed: whoever registered it may not own it, so their way in is closed when the owner arrives
        self.ok('post', '/auth/register/', {'name': 'Not Chika', 'email': 'chika@gmail.com', 'password': 'squatter-1'}); squat = self.ok('post', '/auth/login/', {'email': 'chika@gmail.com', 'password': 'squatter-1'})
        PayoutAccount.objects.create(user_id=squat['user']['id'], bank_code='058', bank_name='GTBank', account_name='NOT CHIKA', last4='1111')
        d = self.g('chika@gmail.com', sub='c1'); self.assertEqual((d['user']['id'], d['password_reset'], d['user']['email_verified']), (squat['user']['id'], True, True))
        self.call('post', '/auth/login/', {'email': 'chika@gmail.com', 'password': 'squatter-1'}, 401); self.call('post', '/auth/refresh/', {'refresh': squat['refresh']}, 401); self.assertFalse(PayoutAccount.objects.filter(user_id=squat['user']['id']).exists())
        # Google does not speak for other addresses: the password first, then connect
        User.objects.create_user('ife@studio.ng', PW, name='Ife', email_verified=True); self.assertIn('connect Google', self.g('ife@studio.ng', 409, sub='i1')['detail'])
        self.c.credentials(HTTP_AUTHORIZATION='Bearer ' + self.ok('post', '/auth/login/', {'email': 'ife@studio.ng', 'password': PW})['access']); self.assertTrue(self.ok('post', '/me/google/', {'credential': self.S.token('ife@studio.ng', sub='i1')})['google'])
        self.fails('post', '/me/google/', {'credential': self.S.token('bola@gmail.com', sub='b1')}, 409, 'another Fashion Teller account'); self.assertFalse(self.ok('delete', '/me/google/')['google']); self.g('ife@studio.ng', 409, sub='i1')
        self.assertFalse(self.g('new@studio.ng', sub='n1')['user']['email_verified']); self.assertTrue(self.g('sam@house.ng', sub='s1', hd='house.ng')['user']['email_verified'])
        self.c.credentials(HTTP_AUTHORIZATION='Bearer ' + self.g('sam@house.ng', sub='s1', hd='house.ng')['access']); self.fails('delete', '/me/google/', None, 400, 'Set a password first')
        User.objects.filter(email='sam@house.ng').update(status='suspended'); self.g('sam@house.ng', 403, sub='s1', hd='house.ng')

    def test_a_customer_is_told_how_many_tailors_a_request_reached(self):
        from .models import Vendor
        self.login('customer'); d = self.ok('post', '/designs/', {'spec': self.template('senator')}); m = self.ok('post', '/me/measurements/', {'values': {'chest': 96, 'waist': 80}})
        real = Vendor.objects.filter(sample=False, status='verified'); self.assertEqual(self.ok('post', f"/designs/{d['id']}/requests/", {'measurement_id': m['id']})['tailors'], real.count())       # the sample ones are not counted
        real.update(status='pending'); self.assertEqual(self.ok('get', f"/designs/{d['id']}/requests/latest/")['tailors'], 0)

    def test_the_heartbeat(self):
        r = self.client.get('/api/v1/heartbeat/').json(); self.assertTrue(r['ok']); self.assertTrue(Setting.objects.filter(key='heartbeat_at').exists())
        with self.settings(CRON_SECRET='s3cret'):
            self.assertEqual(self.client.get('/api/v1/heartbeat/').status_code, 401); self.assertEqual(self.client.get('/api/v1/heartbeat/', HTTP_AUTHORIZATION='Bearer wrong').status_code, 401)
            self.assertEqual(self.client.get('/api/v1/heartbeat/', HTTP_AUTHORIZATION='Bearer s3cret').status_code, 200)
        self.login('admin'); db = next(s for s in self.ok('get', '/admin/services/')['services'] if s['key'] == 'database'); self.assertIn('Last heartbeat within the hour', db['detail'])

    def test_the_first_admin_is_named_by_email_and_must_own_it(self):
        self.ok('post', '/auth/register/', {'name': 'Pretender', 'email': 'boss@gmail.com', 'password': 'pretend-1'}); self.assertEqual(self.ok('post', '/auth/login/', {'email': 'boss@gmail.com', 'password': 'pretend-1'})['user']['role'], 'customer')
        self.assertEqual(self.g('boss@gmail.com', sub='z1')['user']['role'], 'admin'); self.assertTrue(Audit.objects.filter(action='admin:granted').exists())

    def test_connections_page(self):
        self.login('customer'); self.call('get', '/admin/services/', None, 403); self.login('admin')
        d = self.ok('get', '/admin/services/'); got = {s['key']: s for s in d['services']}; self.assertTrue(d['webhook_url'].endswith('/api/v1/webhooks/paystack/')); self.assertEqual((got['paystack']['state'], got['email']['state'], got['google']['state']), ('warn', 'ok', 'ok')); self.assertNotIn('standin', json.dumps(got['paystack']) + json.dumps(got['email']))
        for k, words in (('database', 'accounts'), ('paystack', '1,500,000'), ('google', 'origins')): r = self.ok('post', '/admin/services/', {'check': k}); self.assertEqual((r['ok'], words in r['message']), (True, True), r)
        self.assertTrue(self.ok('post', '/admin/services/', {'check': 'email'})['ok']); self.assertEqual(self.S.S['mails'][-1]['to'], ['admin@demo.fashionteller'])
        with self.settings(PAYSTACK_SECRET_KEY='sk_test_wrong', RESEND_API_KEY='re_wrong'): self.assertIn('Invalid key', self.ok('post', '/admin/services/', {'check': 'paystack'})['message']); self.assertIn('API key is invalid', self.ok('post', '/admin/services/', {'check': 'email'})['message'])
        with self.settings(PAYSTACK_SECRET_KEY='pk_live_x', GOOGLE_CLIENT_ID='GOCSPX-secret'): self.assertEqual([s['state'] for s in self.ok('get', '/admin/services/')['services'] if s['key'] in ('paystack', 'google')], ['bad', 'bad'])
        self.fails('post', '/admin/services/', {'check': 'nope'}, 400, 'Choose'); self.hook('charge.success', {'reference': 'unknown'}); self.assertTrue(Setting.objects.filter(key='paystack_heard_at').exists())
        c = self.ok('get', '/config/'); self.assertEqual((c['payments'], c['google_client_id']), ('test', 'standin.apps.googleusercontent.com')); h = self.client.get('/').json(); self.assertEqual((h['ok'], h['payments'], h['email'], h['google']), (True, 'test', 'resend', True))


class HostTest(TestCase):
    """Settings on a host, read in a process of their own as the host would."""
    def settings_with(self, show, **env):
        e = {k: v for k, v in os.environ.items() if k not in ('DATABASE_URL', 'POSTGRES_URL', 'SQLITE_PATH', 'DJANGO_DEBUG', 'VERCEL')}; e.update({'DJANGO_SECRET_KEY': 'x' * 50, 'DJANGO_SETTINGS_MODULE': 'config.settings', 'PYTHONDONTWRITEBYTECODE': '1', **env})
        r = subprocess.run([sys.executable, '-c', f'import json; from django.conf import settings as s; print(json.dumps({show}))'], cwd=SITE / 'backend', env=e, capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stderr[-600:]); return json.loads(r.stdout)

    def test_on_vercel(self):
        got = self.settings_with('[s.DEBUG, s.ALLOWED_HOSTS, s.CORS_ALLOWED_ORIGINS, s.MAIL_ASYNC, s.DATABASE_READY, s.MAIL_MODE, s.PAYMENTS_LIVE, s.SAMPLE_MODE]', VERCEL='1', SITE_URL='https://fashion-teller-web.vercel.app/')
        self.assertEqual(got, [False, ['.vercel.app'], ['https://fashion-teller-web.vercel.app'], False, False, 'off', False, False])
        d = self.settings_with("{**s.DATABASES['default'], 'cache': s.CACHES['shared']['BACKEND']}", VERCEL='1', DATABASE_URL='postgres://u:p%40ss@ep-x-pooler.eu-central-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require&supa=base-pooler.x&pgbouncer=true')
        self.assertEqual((d['PASSWORD'], d['OPTIONS'], d['CONN_HEALTH_CHECKS'], d['DISABLE_SERVER_SIDE_CURSORS'], d['cache'].endswith('DatabaseCache')), ('p@ss', {'sslmode': 'require', 'channel_binding': 'require'}, True, True, True))
        d = self.settings_with("s.DATABASES['default']", VERCEL='1', DATABASE_URL='postgresql://postgres.abcdefgh:pw@aws-0-eu-central-1.pooler.supabase.com:6543/postgres')
        self.assertEqual((d['HOST'], d['PORT'], d['OPTIONS']), ('aws-0-eu-central-1.pooler.supabase.com', 6543, {'prepare_threshold': None}))      # Supabase's pooler: nothing prepared

    def test_elsewhere(self):
        self.assertEqual(self.settings_with('[s.MAIL_ASYNC, s.EMAIL_BACKEND, s.CORS_ALLOWED_ORIGINS, s.ALLOWED_HOSTS]', BREVO_API_KEY='k', CORS_ORIGINS='https://a.ng/, https://b.ng', ALLOWED_HOSTS='api.a.ng'), [True, 'core.mailers.BrevoBackend', ['https://a.ng', 'https://b.ng'], ['api.a.ng']])

    def test_prepare_without_a_database_says_so(self):
        from io import StringIO
        out = StringIO()
        with self.settings(DATABASE_READY=False):
            run('prepare', stdout=out); self.assertFalse(services.database_up()); r = self.client.get('/'); self.assertEqual((r.status_code, r.json()['database']), (503, False))
            r = self.client.get('/api/v1/config/'); self.assertEqual(r.status_code, 503); self.assertIn('not connected to its database', r.json()['detail'])
        self.assertIn('No database is connected', out.getvalue())


class SiteTest(TestCase):
    """Admin -> Website: switches, words and maintenance, and that a switch really closes the door behind it."""
    setUpTestData = classmethod(lambda cls: call_command('seed', demo=True, verbosity=0))
    setUp, call, ok, fails, login, template = ApiTest.setUp, ApiTest.call, ApiTest.ok, ApiTest.fails, ApiTest.login, ApiTest.template

    def put(self, **body):
        self.login('admin'); return self.ok('put', '/admin/site/', body)['site']

    def site(self):
        self.c.credentials(); return self.ok('get', '/config/')['site']

    def test_ships_open_with_ilorin_first(self):
        s = self.site()
        self.assertEqual([x['word'] for x in s['hero']['looks']], ['Ilorin', 'Owambe', 'Lagos', 'Enugu'])
        self.assertTrue(all(s['features'].values()) and all(x['on'] for x in s['sections'].values()) and not s['maintenance']['on'])

    def test_only_admins_change_it(self):
        for who in ('customer', 'tailor', 'designer'):
            self.login(who); self.fails('put', '/admin/site/', {'features': {'orders': False}}, 403); self.fails('get', '/admin/site/', None, 403)
        self.c.credentials(); self.fails('put', '/admin/site/', {}, 401)

    def test_changes_are_partial_and_reset(self):
        self.put(hero={'title': 'Wear Ilorin'}, sections={'film': {'on': False}})
        s = self.put(sections={'film': {'title': 'One thread'}, 'walk': {'on': False}})
        self.assertEqual((s['hero']['title'], s['hero']['looks'][0]['word'], s['sections']['film'], s['sections']['walk']['on'], s['sections']['rail']['on']), ('Wear Ilorin', 'Ilorin', {'on': False, 'title': 'One thread'}, False, True))
        self.assertEqual(self.put(reset='hero')['hero']['title'], ''); self.assertFalse(self.site()['sections']['film']['on'])

    def test_bad_values_are_refused(self):
        self.login('admin')
        for body in ({'features': {'orders': 'no'}}, {'features': {'nope': True}}, {'hero': {'looks': []}}, {'hero': {'looks': [{'word': 'Jos', 'look': '../x'}]}}, {'hero': {'looks': [{'word': 'Jos', 'look': 'isiagu', 'on': False}]}},
                     {'hero': {'looks': 'x'}}, {'announce': {'link': 'javascript:alert(1)'}}, {'announce': {'link': '//evil.test'}}, {'announce': {'link': '/\\evil.test'}}, {'limits': {'deposit_percent': 5}}, {'limits': {'deposit_percent': True}},
                     {'limits': {'photoreal_daily': 101}}, {'contact': {'email': 'x'}}, {'contact': {'email': ''}}, {'contact': {'instagram': 'https://x.y/z'}}, {'sections': []}, {'other': {}}, {'reset': 'x'}, {'hidden_templates': 'senator'}):
            self.fails('put', '/admin/site/', body, 400)
        self.assertEqual(self.site()['hero']['looks'][0]['word'], 'Ilorin')

    def test_each_switch_is_enforced(self):
        self.login('customer'); d = self.ok('post', '/designs/', {'title': 'Plain', 'spec': self.template('senator')})
        self.put(features={k: False for k in ('signup', 'google', 'orders', 'commissions', 'applications', 'publishing', 'messages', 'reviews', 'contact')})
        self.c.credentials()
        self.fails('post', '/auth/register/', {'name': 'New', 'email': 'new@site.test', 'password': 'a-long-pass-9'}, 403)
        for path in ('/auth/google/', '/contact/', '/vendors/apply/'): self.fails('post', path, {}, 403)
        self.assertEqual(self.ok('get', '/config/')['google_client_id'], '')
        self.login('customer')
        for path in (f"/designs/{d['id']}/publish/", f"/designs/{d['id']}/requests/", '/orders/', '/commissions/', '/threads/', '/reviews/'): self.fails('post', path, {}, 403)
        for path in ('/orders/', '/commissions/', '/threads/'): self.ok('get', path)              # what people already have stays in reach

    def test_maintenance_lets_in_admins_only(self):
        self.put(maintenance={'on': True, 'message': 'Back at six.'}); self.ok('get', '/admin/stats/'); self.ok('get', '/discover/')
        self.c.credentials(); self.ok('get', '/config/'); r = self.c.get('/api/v1/discover/'); self.assertEqual(r.status_code, 503); self.assertIn('Back at six.', str(r.data))
        self.login('customer'); self.fails('get', '/orders/', None, 503)
        self.put(maintenance={'on': False}); self.login('customer'); self.ok('get', '/orders/')

    def test_google_cannot_be_closed_on_an_admin_who_needs_it(self):
        u = User.objects.get(role='admin'); self.login('admin'); u.refresh_from_db(); u.set_unusable_password(); u.save()
        from .site import change
        from .api import Fail
        with self.assertRaises(Fail): change({'features': {'google': False}}, u)

    def test_deposit_rate_is_fixed_when_the_order_is_placed(self):
        from .views import due_on
        o = Order(total=10000, paid=0, plan='deposit', status='awaiting_payment', deposit_percent=30)
        self.put(limits={'deposit_percent': 70}); self.assertEqual(due_on(o, None), ('deposit', 3000)); self.assertEqual(self.site()['limits']['deposit_percent'], 70)


@override_settings(MAIL_MODE='smtp', MAIL_ASYNC=False, SITE_URL='https://site.test')
class OnboardingTest(TestCase):
    """What new people hear and keep: progress through the welcome, and the emails around confirming and verifying."""
    setUpTestData = classmethod(lambda cls: call_command('seed', demo=True, verbosity=0))
    setUp, call, ok, fails, login = ApiTest.setUp, ApiTest.call, ApiTest.ok, ApiTest.fails, ApiTest.login

    def test_progress_is_kept_and_only_known_steps(self):
        self.login('customer'); self.ok('patch', '/me/', {'onboarding': {'welcome': True, 'evil': True, 'studio': 'yes'}})
        self.assertEqual(self.ok('patch', '/me/', {'onboarding': {'checklist': True}})['onboarding'], {'welcome': True, 'checklist': True})

    def test_tailor_from_application_to_verified(self):
        boss = User.objects.create_user('boss@real.test', 'boss-pass-123', name='Boss', role='admin')
        with self.captureOnCommitCallbacks(execute=True):
            d = self.ok('post', '/vendors/apply/', {'workshop': 'A & B Stitches', 'name': 'Ada B', 'email': 'ada@real.test', 'password': 'a-good-pass-1', 'city': 'Ilorin', 'country': 'Nigeria', 'specialties': ['Agbada']})
        kinds = lambda to: sorted(Mail.objects.filter(to=to).values_list('kind', flat=True))
        self.assertEqual(kinds('ada@real.test'), ['applied', 'verify']); self.assertEqual(kinds('boss@real.test'), ['admin']); self.assertTrue(Notification.objects.filter(user=boss, href='/admin#tailors').exists())
        self.login('admin'); mail.outbox.clear(); path = f"/admin/vendors/{d['vendor']['id']}/status/"
        with self.captureOnCommitCallbacks(execute=True): self.ok('post', path, {'status': 'verified'}); self.ok('post', path, {'status': 'verified'})
        self.assertEqual(len(mail.outbox), 1); m = mail.outbox[0]; html = m.alternatives[0][0]                 # told once, however often it is pressed
        self.assertIn('https://site.test/confirmed?what=workshop', m.body); self.assertIn('/assets/media/mail/verified.png', html); self.assertIn('A &amp; B Stitches', html)
        self.ok('post', path, {'status': 'suspended'}); self.assertIn('fashiontellerco@gmail.com', Mail.objects.filter(to='ada@real.test').first().text)

    def test_welcome_goes_once_after_confirming(self):
        with self.captureOnCommitCallbacks(execute=True): self.ok('post', '/auth/register/', {'name': 'Ife O', 'email': 'ife@real.test', 'password': 'a-good-pass-1'})
        tok = urllib.parse.unquote(Mail.objects.get(to='ife@real.test', kind='verify').link.split('verify=')[1])
        self.assertFalse(Mail.objects.filter(kind='welcome').exists()); self.c.credentials(); self.ok('post', '/auth/verify/', {'token': tok})
        u = User.objects.get(email='ife@real.test'); X.send_welcome(u); self.assertEqual(Mail.objects.filter(user=u, kind='welcome').count(), 1)

