"""
The site with everything connected: Paystack, email over HTTPS and Google sign-in, against stand-ins that answer like the
real services (standins.py). Start the backend with those settings first; tests/README.md has the commands.
    python3 flow_services.py [desktop|phone]
Paystack's window is a small page of ours speaking the messages Paystack's script expects. With PSK_INLINE=<path to
inline.js from the npm package @paystack/inline-js> the site runs Paystack's own script; otherwise a stub of it.
"""
import hashlib, hmac, json, os, sys, urllib.request
os.environ.setdefault('FT_BASE', 'http://localhost:8788'); os.environ.setdefault('FT_REMOTE', '1')
from e2e_lib import *
SIZE = sys.argv[1] if len(sys.argv) > 1 else 'desktop'
ST, API = os.environ.get('STANDINS', 'http://127.0.0.1:8798'), os.environ.get('API_BASE', 'http://127.0.0.1:8000')
INLINE = os.environ.get('PSK_INLINE')
res = []


def ok(name, cond, extra=''):
    res.append(bool(cond)); print(('ok   ' if cond else 'FAIL ') + name, '' if cond else str(extra)[:400], flush=True)


def st(path, body=None):
    r = urllib.request.Request(ST + path, data=json.dumps(body).encode() if body is not None else None, headers={'Content-Type': 'application/json', 'User-Agent': 'test'})
    return json.loads(urllib.request.urlopen(r).read())


def hook(event, data):
    raw = json.dumps({'event': event, 'data': data}).encode()
    r = urllib.request.Request(API + '/api/v1/webhooks/paystack/', data=raw, headers={'Content-Type': 'application/json', 'X-Paystack-Signature': hmac.new(b'sk_test_standin', raw, hashlib.sha512).hexdigest()})
    return urllib.request.urlopen(r).status


STUB = '''window.PaystackPop = class { newTransaction(o) { const f = document.createElement('iframe'); f.id = 'inline-checkout-x'; f.style.cssText = 'position:fixed;inset:0;width:100%;height:100%;z-index:9999999;border:0'; f.src = 'https://checkout.paystack.com/popup'; document.body.append(f);
  const on = e => { if (e.origin !== 'https://checkout.paystack.com') return; const { event, data } = e.data; if (event === 'loaded:checkout') return f.contentWindow.postMessage({ type: 'inline:url', params: { accessCode: o.accessCode } }, e.origin); if (event === 'loaded:transaction') return; f.remove(); removeEventListener('message', on);
    if (event === 'success') o.onSuccess(data); else if (event === 'transfer:pending') { o.onCancel(); o.onBankTransferConfirmationPending(); } else o.onCancel(); }; addEventListener('message', on); } }'''
WINDOW = '''<!doctype html><body style="font:16px sans-serif;background:#fff"><h1>Stand-in for Paystack</h1><p id="c"></p><button id="pay">Pay</button><button id="late">Pay by transfer, still on its way</button><button id="close">Close</button>
<script>let code='';addEventListener('message',e=>{const a=e.data?.params?.accessCode;if(a){code=a;c.textContent=a;parent.postMessage({event:'loaded:transaction',data:{accessCode:a}},'*')}});const ref=()=>code.slice(3).toUpperCase();
pay.onclick=()=>parent.postMessage({event:'success',data:{reference:ref(),message:'Approved',status:'success'}},'*');late.onclick=()=>parent.postMessage({event:'transfer:pending',data:{status:'pending'}},'*');document.getElementById('close').onclick=()=>parent.postMessage({event:'close',data:{}},'*');parent.postMessage({event:'loaded:checkout'},'*')</script>'''
GSI = '''window.google={accounts:{id:{initialize(o){window.__g=o},renderButton(h,o){window.__gopt=o;const b=document.createElement('button');b.type='button';b.className='g-standin';b.textContent='Continue with Google';b.style.cssText='width:'+o.width+'px;height:40px;border:1px solid #dadce0;border-radius:4px;background:#fff;color:#3c4043;font:500 14px arial';b.onclick=()=>{o.click_listener&&o.click_listener();window.__g.callback({credential:window.__cred})};h.replaceChildren(b)}}}}'''


def wire(s):
    """Outside addresses this machine must not reach are answered here. The site's own security policy still applies to all of them."""
    js = lambda body: lambda r: r.fulfill(status=200, content_type='text/javascript', body=body)
    s.ctx.route('https://js.paystack.co/**', js(open(INLINE).read() if INLINE else STUB)); s.ctx.route('https://accounts.google.com/gsi/client', js(GSI))
    s.ctx.route('https://checkout.paystack.com/**', lambda r: r.fulfill(status=200, content_type='text/html', body=WINDOW) if 'pusher' not in r.request.url else r.fulfill(status=200, content_type='text/javascript', body=''))
    def api(r):
        u = r.request.url
        if 'verify_access_code/' in u:
            code = u.rsplit('/', 1)[1]; r.fulfill(status=200, content_type='application/json', headers={'Access-Control-Allow-Origin': '*'}, body=json.dumps({'status': True, 'message': 'ok', 'data': {'id': 1, 'access_code': code, 'reference': code[3:].upper(), 'transaction_status': 'abandoned', 'merchant_key': 'pk_test_x', 'log': None, 'amount': 1, 'currency': 'NGN', 'email': 'x@x.ng', 'channels': ['card'], 'channel_options': {}}}))
        else: r.fulfill(status=200, content_type='application/json', headers={'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': '*'}, body='{"status":true,"data":{}}')
    s.ctx.route('https://api.paystack.co/**', api); s.ctx.route('https://standard.paystack.co/**', api); s.ctx.route('https://pay.google.com/**', js('')); s.ctx.route('https://applepay.cdn-apple.com/**', js(''))


def cred(s, **q):
    t = st('/token?' + '&'.join(f'{k}={v}' for k, v in q.items()))['token']; s.page.evaluate('t => { window.__cred = t }', t)


def frame(s):
    s.page.wait_for_function("() => [...document.querySelectorAll('iframe')].some(f => f.src.startsWith('https://checkout.paystack.com/') && getComputedStyle(f).display !== 'none')", timeout=15000)
    def up(f):
        try: return f.url.startswith('https://checkout.paystack.com/popup') and not f.is_detached() and f.frame_element().evaluate("e => getComputedStyle(e).display !== 'none' && getComputedStyle(e).visibility === 'visible'")
        except Exception: return False                        # taken away while we looked
    for _ in range(60):                                       # shown a moment before it has loaded; ones closed earlier stay in the page, hidden
        f = next((f for f in s.page.frames if up(f)), None)
        if f: break
        s.page.wait_for_timeout(250)
    f.wait_for_function("() => document.getElementById('c')?.textContent.length > 3", timeout=15000); return f


ORDER = '''const A = window.FTApi, E = window.FTEngine; const d = await A.createDesign({ spec: E.template('ankara-shirt').spec }); const m = await A.saveMeasurement({ label: 'Me', unit: 'cm', values: { chest: 96, waist: 80 }, fit: 'regular' }); await A.requestQuotes(d.id, { measurementId: m.id });
for (let i = 0; i < 60; i++) { const q = await A.listQuotes(d.id); if (q.length) { const o = await A.createOrder(q[0].id, { plan: PLAN }); return { id: o.id, total: o.total, design: d.id }; } await new Promise(r => setTimeout(r, 500)); } return null;'''


def to_pay(s, plan='full'):
    s.go('/designs', 900); o = s.js(ORDER.replace('PLAN', json.dumps(plan))); assert o, 'no quote came'
    s.go(f"/studio?order={o['id']}&pay=1", 2500); s.page.wait_for_selector('[data-pane="5"] #payBtn', state='visible', timeout=20000); s.page.wait_for_timeout(600); return o


with sync_playwright() as p:
    mail = lambda to: [m for m in st('/state')['mails'] if to in m['to']]
    n = str(int.from_bytes(os.urandom(4), 'big'))
    s = Session(p, SIZE); wire(s); pg = s.page; csp = []
    pg.on('console', lambda m: csp.append(m.text) if 'Content Security Policy' in m.text or 'Refused to' in m.text else None)

    # Google: a new account from the sign-in page, then the same one again
    s.go('/signin', 1500); pg.wait_for_selector('.g-standin', timeout=15000)
    ok('the Google button is on the sign-in page, inside the card', pg.evaluate("() => { const b = document.querySelector('.g-standin').getBoundingClientRect(), c = document.querySelector('#authCard').getBoundingClientRect(); return b.left >= c.left && b.right <= c.right && b.width >= 220 && !document.querySelector('.gwrap').hidden }"))
    ok('no demo accounts are offered' if not pg.evaluate("() => FTApi.features().then(f => f.sampleMode)") else 'demo accounts are offered where the demo data runs', pg.evaluate("() => FTApi.features().then(f => { const d = document.querySelector('.demo-accts'); return f.sampleMode ? d && !d.hidden : !d || d.hidden })"))
    pg.screenshot(path=f'shots/services-signin-{SIZE}.png')
    cred(s, email=f'ada{n}@gmail.com', sub=f'a{n}', name='Ada%20Eze'); pg.click('.g-standin'); pg.wait_for_url(lambda u: '/signin' not in u, timeout=15000); me = pg.evaluate("() => FTApi.me()")
    ok('one tap made the account, address confirmed', (me['name'], me['emailVerified'], me['google'], me['hasPassword'], me['role']) == ('Ada Eze', True, True, False, 'customer'), me)
    s.go('/account#security', 1800); ok('the account says it has no password and offers to add one', pg.is_visible('#noPass') and not pg.is_visible('#passForm') and 'Connected' in pg.inner_text('#gSay')); pg.screenshot(path=f'shots/services-account-{SIZE}.png')
    pg.click('#setPass'); pg.wait_for_timeout(1500); link = mail(f'ada{n}@gmail.com')[-1]['text'].split('/signin?')[1].split()[0]
    s.go('/signin?' + link, 1200); pg.fill('#rs-new', 'a-new-password'); pg.fill('#rs-new2', 'a-new-password'); pg.click('#resetForm button[type="submit"]'); pg.wait_for_selector('text=Password changed', timeout=10000)
    s.go('/signin', 1200); pg.fill('#au-email', f'ada{n}@gmail.com'); pg.fill('#au-pass', 'a-new-password'); pg.click('[data-submit]'); pg.wait_for_url(lambda u: '/signin' not in u, timeout=15000); ok('the emailed link set a password that works', pg.evaluate("() => FTApi.me().hasPassword"))
    s.go('/account#security', 1800); pg.click('#gOff button'); pg.wait_for_selector('#gBtn .g-standin', timeout=10000); ok('Google can be disconnected', pg.evaluate("() => FTApi.me().google") is False)
    cred(s, email=f'other{n}@work.ng', sub=f'w{n}'); pg.click('#gBtn .g-standin'); pg.wait_for_selector('#gOff', state='visible', timeout=10000); ok('and another Google account connected', pg.evaluate("() => FTApi.me().google"))
    s.js("await FTApi.logout();"); s.go('/signin', 1200); pg.wait_for_selector('.g-standin'); cred(s, email=f'stolen{n}@gmail.com', sub=f'x{n}', aud='somebody-else'); pg.click('.g-standin'); pg.wait_for_function("() => document.querySelector('.auth-form .err').textContent.includes('did not go through')", timeout=10000); ok('a token made for another site is refused, in words', '/signin' in pg.url)
    # from the sheet, on a page that needs an account
    s.go('/designs', 1500); pg.wait_for_selector('.auth-sheet .g-standin', timeout=15000); cred(s, email=f'ada{n}@gmail.com', sub=f'a{n}'); pg.click('.auth-sheet .g-standin'); pg.wait_for_timeout(2500)
    ok('the sign-in sheet has it too, and an address that is taken by Google is not opened by a second one', pg.evaluate("() => !FTApi.me()") and 'different Google' in pg.inner_text('.auth-sheet .err'), pg.inner_text('.auth-sheet'))
    cred(s, email=f'other{n}@work.ng', sub=f'w{n}'); pg.click('.auth-sheet .g-standin'); pg.wait_for_timeout(3000); ok('the connected one signs in', pg.evaluate("() => FTApi.me().email") == f'ada{n}@gmail.com')

    # paying
    o = to_pay(s); pane = pg.inner_text('[data-pane="5"]')
    ok('Paystack is the only way to pay: no card form, no account number', not pg.is_visible('#cardNum') and not pg.is_visible('#payTabs') and '9901' not in pane and 'Providus' not in pg.content(), pane)
    ok('and it says these are test keys', 'test mode' in pane); pg.screenshot(path=f'shots/services-pay-{SIZE}.png')
    pg.click('#payBtn'); f = frame(s); ok("Paystack's window opens for our reference" + (" (Paystack's own script)" if INLINE else ''), f.inner_text('#c').startswith('ac_ft')); ref = f.inner_text('#c')[3:].upper()
    ok('for the exact amount, set by the server', st('/state')['transactions'][ref]['amount'] == o['total'] * 100)
    f.click('#close'); pg.wait_for_function("() => document.querySelector('#err5').textContent.includes('closed the payment window')", timeout=10000); ok('closing it says so, and the button works again', not pg.is_disabled('#payBtn'))
    pg.click('#payBtn'); f = frame(s); ref = f.inner_text('#c')[3:].upper(); st('/control', {'pay': ref}); ok('the notice from Paystack comes first', hook('charge.success', {'reference': ref}) == 200)
    f.click('#pay'); pg.wait_for_function("() => document.querySelector('[data-pane=\"6\"]') && getComputedStyle(document.querySelector('[data-pane=\"6\"]')).display !== 'none' && document.querySelector('#payTick').children.length", timeout=20000); ok('and the customer still sees a payment that worked', pg.inner_text('#err5') == '')
    ok('the order is running and paid once', s.js(f"const o = await FTApi.getOrder('{o['id']}'); return o.status + ' ' + (o.paid === o.total)") == 'active true')
    # a transfer that lands later
    o2 = to_pay(s, 'deposit'); pg.click('.planopt[data-v="deposit"]'); pg.click('#payBtn'); f = frame(s); ref2 = f.inner_text('#c')[3:].upper(); f.click('#late'); pg.wait_for_function("() => document.querySelector('#err5').textContent.includes('on its way')", timeout=10000); ok('a bank transfer still on its way is explained, not an endless spinner', not pg.is_disabled('#payBtn') and st('/state')['transactions'][ref2]['amount'] < o2['total'] * 100, pg.inner_text('#err5'))
    st('/control', {'pay': ref2}); hook('charge.success', {'reference': ref2}); pg.wait_for_function("() => document.querySelector('#payTick').children.length", timeout=25000); ok('the page moves on by itself when it lands', s.js(f"return (await FTApi.getOrder('{o2['id']}')).status") == 'active')
    # refund
    s.js(f"await FTApi.cancelOrder('{o['id']}');"); pg.wait_for_timeout(1500); ok('cancelling sends the money back through Paystack', any(r['reference'] == ref for r in st('/state')['refunds']))
    s.close()

    # a commission, paid through the same window
    s = Session(p, SIZE); wire(s); pg = s.page; pg.on('console', lambda m: csp.append(m.text) if 'Content Security Policy' in m.text or 'Refused to' in m.text else None)
    s.login('customer'); did = s.js("return (await FTApi.listDesigners()).find(x => x.name === 'Demo Designer' || /demo/i.test(x.handle || ''))?.id || null")
    s.js('await FTApi.logout();'); s.login('designer'); did = did or pg.evaluate("() => FTApi.me().id"); s.js('await FTApi.logout();'); s.login('customer')
    cid = s.js(f"return (await FTApi.requestCommission('{did}', {{ title: 'Connected services', brief: 'A kaftan for a naming ceremony, navy with gold.', garment: 'kaftan', budget: 40000 }})).id")
    s.js('await FTApi.logout();'); s.login('designer'); s.js(f"await FTApi.offerCommission('{cid}', {{ fee: 30000, days: 5, note: 'Happy to.' }});"); s.js('await FTApi.logout();'); s.login('customer')
    s.go(f'/commissions?id={cid}', 1800); pg.click('[data-act="pay"]'); pg.wait_for_selector('.app-sheet [data-pay]'); ok('a commission too: Paystack only', not pg.query_selector('#ck-num') and 'test mode' in pg.inner_text('.app-sheet')); pg.click('.app-sheet [data-pay]'); f = frame(s); r3 = f.inner_text('#c')[3:].upper(); st('/control', {'pay': r3}); f.click('#pay')
    pg.wait_for_function("() => !document.querySelector('.app-sheet')", timeout=20000); ok('paid, and the designer starts', s.js(f"return (await FTApi.getCommission('{cid}')).status") == 'active')
    s.close()

    # admin: a refund Paystack refused, and the connections page
    s = Session(p, SIZE); wire(s); pg = s.page; s.login('customer'); o3 = to_pay(s); pg.click('#payBtn'); f = frame(s); r4 = f.inner_text('#c')[3:].upper(); st('/control', {'pay': r4}); f.click('#pay'); pg.wait_for_function("() => document.querySelector('#payTick').children.length", timeout=20000)
    st('/control', {'refuse': '/refund'}); s.js(f"await FTApi.cancelOrder('{o3['id']}');"); pg.wait_for_timeout(1500); s.js('await FTApi.logout();'); s.login('admin'); s.go('/admin#payments', 2500); row = pg.locator('.tr', has_text=r4)
    ok('a refund Paystack turned down is waiting for an admin, with the reason', 'Refund due' in row.inner_text() and 'balance is not enough' in row.inner_text(), row.inner_text()); st('/control', {'refuse': ''}); row.locator('[data-refund]').click(); pg.wait_for_function("r => [...document.querySelectorAll('.tr')].find(x => x.textContent.includes(r))?.textContent.includes('Refunded')", arg=r4, timeout=10000); ok('and one press sends it', any(r['reference'] == r4 for r in st('/state')['refunds']))
    s.go('/admin#connections', 2500); pg.wait_for_selector('.conn'); t = pg.inner_text('.conns'); ok('Admin, Connections lists every service', all(w in t for w in ('Database', 'Postgres' if os.environ.get('PG', '1') == '1' else 'SQLite', 'Paystack', 'Test keys', 'Resend', 'Google sign-in', '/api/v1/webhooks/paystack/')), t)
    for k in ('database', 'paystack', 'email', 'google'): pg.click(f'.conn[data-key="{k}"] [data-check]'); pg.wait_for_selector(f'.conn[data-key="{k}"] .conn-r.ok', timeout=15000)
    ok('and each check really asks', '1,500,000' in pg.inner_text('.conn[data-key="paystack"]') and len(mail('admin@demo.fashionteller')) > 0); o = s.overflow(); ok('nothing sticks out of the page', o['sw'] <= o['w'] + 1, o); pg.screenshot(path=f'shots/services-connections-{SIZE}.png', full_page=True)
    ok('no script errors', not s.errors, s.errors); ok('nothing refused by the security policy', not [c for c in csp if 'applepay' not in c and 'pay.google' not in c], csp[:4]); s.close()
print(f"connected services [{SIZE}]: {sum(res)} passed, {len(res) - sum(res)} failed"); sys.exit(0 if all(res) else 1)
