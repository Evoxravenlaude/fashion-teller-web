"""New people, from signing up to being confirmed and verified. Needs the backend, in development (it reads the mail log).
Usage: FT_BASE=http://localhost:8788 FT_REMOTE=1 API=http://127.0.0.1:8000 python3 flow_onboard.py [size]"""
import json, sys, time, urllib.request
from e2e_lib import *
size = sys.argv[1] if len(sys.argv) > 1 else 'desktop'; API = os.environ.get('API', 'http://127.0.0.1:8000'); good = bad = 0; tag = str(int(time.time()))
def ok(c, m, x=''):
    global good, bad
    if c: good += 1
    else: bad += 1; print('FAIL', m, x)
mails = lambda to: json.load(urllib.request.urlopen(f'{API}/api/v1/dev/mail/?to={to}'))
def signup(s, who, role='customer'):
    P = s.page; s.go('/signin?mode=up' + ('&role=tailor' if role == 'tailor' else ''), 900); P.fill('#au-name', 'Ada Obi'); P.fill('#au-email', who); P.fill('#au-pass', 'a-good-pass-1'); P.click('[data-submit]'); P.wait_for_url('**/welcome*', timeout=15000); P.wait_for_selector('.wl-step')
def tour(s, name):
    P = s.page; P.wait_for_selector('.tour.on', timeout=15000); n = 0; inside = True
    while P.locator('.tour').count() and n < 12:
        P.wait_for_timeout(650); inside = inside and P.evaluate("() => { const r = document.querySelector('.tour-card').getBoundingClientRect(); return r.left >= 0 && r.top >= 0 && r.right <= innerWidth + 1 && r.bottom <= innerHeight + 1 }")
        if n in (0, 1, 4): P.screenshot(path=f'shots/tour-{name}-{n}-{size}.png')
        P.click('.tour [data-n]'); n += 1
    ok(n >= 5, f'{name} walkthrough has its steps', n); ok(inside, f'{name} walkthrough stays on the screen')
with sync_playwright() as p:
    # a customer
    s = Session(p, size); P = s.page; me = f'ada{tag}@real.test'; signup(s, me); ok('Ada' in P.inner_text('h1'), 'greeted by name'); ok(P.locator('.wl-picks label').count() == 6, 'six things to start from'); P.wait_for_timeout(700); P.screenshot(path=f'shots/wl-1-{size}.png', full_page=True); ok(not s.overflow()['bad'], 'fits', s.overflow()['bad'])
    P.click('.wl-picks label:nth-child(2)'); P.click('form [type=submit]'); P.wait_for_selector('#wl-phone'); P.click('form [type=submit]'); P.wait_for_timeout(200); ok('phone' in P.inner_text('.err'), 'a number is needed'); P.fill('#wl-phone', '0803 000 0000'); P.fill('#wl-city', 'Ilorin'); P.click('form [type=submit]')
    P.wait_for_selector('#mf-chest'); P.click('[data-preset="M"]'); P.screenshot(path=f'shots/wl-3-{size}.png', full_page=True); P.click('#wlM [type=submit]'); P.wait_for_selector('.wl-end'); P.wait_for_timeout(600); P.screenshot(path=f'shots/wl-4-{size}.png', full_page=True); ok('Check your inbox' in P.inner_text('.wl-step'), 'told to confirm their email')
    P.click('.wl-b .gold'); P.wait_for_url('**/studio*'); tour(s, 'studio'); P.wait_for_timeout(900); ok(s.js("return FTApi.me().onboarding.welcome && FTApi.me().onboarding.studio"), 'remembered on the account')
    s.go('/studio', 2500); ok(P.locator('.tour').count() == 0, 'the walkthrough does not come back by itself'); s.go('/designs', 1500); ok(P.locator('.setup li').count() == 4 and P.locator('.setup li.done').count() == 1, 'setup list: measurements done', P.locator('.setup li.done').count()); P.screenshot(path=f'shots/setup-{size}.png')
    link = next(m['link'] for m in mails(me) if m['kind'] == 'verify'); s.go(link, 300); P.wait_for_url('**/confirmed?what=email'); P.wait_for_selector('.cf'); P.wait_for_timeout(900); P.screenshot(path=f'shots/cf-email-{size}.png'); ok('confirmed' in P.inner_text('h1'), 'email confirmed page'); ok('welcome' in [m['kind'] for m in mails(me)], 'welcome email')
    s.go('/designs', 1500); ok(P.locator('.setup li.done').count() == 2, 'setup list moves on'); P.click('[data-away]'); P.wait_for_timeout(500); s.go('/designs', 1500); ok(P.locator('.setup').count() == 0, 'put away for good'); errs = list(s.errors); s.close()
    # a tailor
    t = Session(p, size); P = t.page; him = f'tunde{tag}@real.test'; shop = f'Adéwálé & Daughters {tag[-3:]}'; signup(t, him, 'tailor'); P.click('form [type=submit]'); P.wait_for_timeout(200); ok('workshop' in P.inner_text('.err'), 'a name is needed'); P.fill('#wl-workshop', shop); P.fill('#wl-phone', '0903 000 0000'); P.fill('#wl-city', 'Ilorin'); P.click('[data-make="Agbada"]'); P.click('[data-make="Aso-oke"]'); P.screenshot(path=f'shots/wt-1-{size}.png', full_page=True); P.click('form [type=submit]')
    P.wait_for_selector('.wl-path.three'); ok('48,000' in P.inner_text('.wl-path'), 'shows what they would be paid'); P.screenshot(path=f'shots/wt-2-{size}.png', full_page=True); P.click('[data-back]'); P.wait_for_selector('#wl-workshop'); ok(P.input_value('#wl-workshop') == shop, 'going back keeps it'); P.click('form [type=submit]'); P.wait_for_selector('.wl-path.three'); P.click('form [type=submit]'); P.wait_for_selector('.wl-track'); P.wait_for_timeout(600); P.screenshot(path=f'shots/wt-3-{size}.png', full_page=True); ok('applied' in [m['kind'] for m in mails(him)], 'application email')
    P.click('.wl-b .gold'); P.wait_for_url('**/workshop*'); tour(t, 'workshop'); ok(P.locator('.setup li').count() == 6, 'workshop setup list', P.locator('.setup li').count()); P.screenshot(path=f'shots/wt-4-{size}.png', full_page=True)
    t.go('/confirmed?what=workshop', 1200); ok('Not verified' in P.inner_text('main'), 'no badge before they are verified')
    a = Session(p, size); a.login('admin'); ok(any('application' in n['title'] for n in a.js("return await FTApi.listNotifications()")), 'admin hears of it'); a.js(f"const v = (await FTApi.adminVendors()).find(v => v.name === {json.dumps(shop)}); await FTApi.adminSetVendorStatus(v.id, 'verified')"); a.close()
    m = next(m for m in mails(him) if m['kind'] == 'verified'); ok(shop in m['subject'], 'verified email'); t.go(m['link'], 2500); ok('is verified' in P.inner_text('h1') and P.locator('.cf-pic canvas').count() == 2, 'badge page'); ok(not t.overflow()['bad'], 'badge page fits'); P.screenshot(path=f'shots/cf-shop-{size}.png', full_page=True)
    with P.expect_download() as d: P.click('[data-save="story"]')
    d.value.save_as(f'shots/badge-story-{size}.png'); ok(d.value.suggested_filename.endswith('-verified-story.png'), 'badge downloads', d.value.suggested_filename)
    with P.expect_download() as d: P.click('[data-save="post"]')
    d.value.save_as(f'shots/badge-post-{size}.png'); errs += t.errors; ok(not errs, 'no errors', errs[:3]); t.close()
print(f'onboarding [{size}]: {good} passed, {bad} failed')
