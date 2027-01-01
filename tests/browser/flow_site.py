"""Admin -> Website: an admin changes the public site, and a visitor in another browser sees it. Needs the backend.
Usage: FT_BASE=http://localhost:8788 FT_REMOTE=1 python3 flow_site.py [size]"""
import sys
from e2e_lib import *
size = sys.argv[1] if len(sys.argv) > 1 else 'desktop'; good = bad = 0
def ok(c, m):
    global good, bad
    if c: good += 1
    else: bad += 1; print('FAIL', m)
with sync_playwright() as p:
    a, v = Session(p, size), Session(p, size, gl=True); A, V = a.page, v.page
    vis = lambda s: V.evaluate("s => { const e = document.querySelector(s); return !!e && getComputedStyle(e).display !== 'none' && e.getClientRects().length > 0 }", s)
    toggle = lambda k, g='features': (A.click(f'.sw[data-g="{g}"][data-k="{k}"]'), A.wait_for_function(f"!document.querySelector('.sw[data-g=\"{g}\"][data-k=\"{k}\"]').disabled"), A.wait_for_timeout(300))
    def see(path='/', wait=1600): v.go(path, wait); v.go(path, wait) if path == '/' else None
    a.login('admin'); A.evaluate("async () => { for (const g of ['maintenance', 'announce', 'features', 'hero', 'sections', 'hidden_templates', 'contact', 'limits']) await FTApi.adminSaveSite({ reset: g }) }")      # start as shipped
    v.go('/', 2500)
    ok(V.evaluate("[...document.querySelectorAll('#heroDots button')].map(b => b.ariaLabel.split(':')[0]).join()") == 'Ilorin,Owambe,Lagos,Enugu', 'Ilorin opens the home page'); ok('grand-agbada' in V.evaluate("document.querySelector('.hs-model').src"), 'with the aso-oke agbada')
    V.screenshot(path=f'shots/site-hero-{size}.png'); V.click('#heroDots button:nth-child(2)'); V.wait_for_timeout(2600); V.screenshot(path=f'shots/site-hero2-{size}.png')
    a.go('/admin#website', 1500); A.wait_for_selector('#wsLooks .lookrow'); ok(A.locator('.lookrow').count() == 4, 'four pictures listed'); ok(not a.overflow()['bad'], 'fits the screen'); A.screenshot(path=f'shots/site-admin-{size}.png', full_page=True)
    # cities
    A.click('[data-addlook]'); A.fill('[data-i="4"] [data-word]', 'Kano'); A.click('[data-i="4"] [data-up]'); A.click('[data-i="2"] [data-lon]'); A.click('[data-savelooks]'); A.wait_for_timeout(700)
    see(); ok(V.evaluate("[...document.querySelectorAll('#heroDots button')].map(b => b.ariaLabel.split(':')[0]).join()") == 'Ilorin,Owambe,Kano,Enugu', 'a city added, moved and one hidden: ' + V.evaluate("[...document.querySelectorAll('#heroDots button')].map(b => b.ariaLabel).join()"))
    A.fill('[data-i="0"] [data-word]', ''); A.click('[data-savelooks]'); A.wait_for_timeout(500); ok('word' in A.inner_text('#wsLooksErr'), 'an empty city is refused')
    a.go('/admin#website', 300); A.reload(); A.wait_for_selector('.lookrow'); ok(A.locator('.lookrow').count() == 5, 'it was kept')
    # words, sections, announcement, contact
    A.fill('#w-hero-title', 'Wear\nIlorin'); A.click('[data-form="hero"] [type=submit]'); A.wait_for_timeout(500); toggle('film', 'sections'); A.fill('[data-sect="phases"]', 'How <b>it</b> goes'); A.press('[data-sect="phases"]', 'Tab'); A.wait_for_timeout(500)
    A.fill('#w-announce-text', 'Eid orders close 10 March'); A.fill('#w-announce-link', 'javascript:alert(1)'); A.click('[data-form="announce"] [type=submit]'); A.wait_for_timeout(500); ok('starts with /' in A.inner_text('[data-form="announce"] .err'), 'an unsafe link is refused')
    A.fill('#w-announce-link', '/studio'); A.click('[data-form="announce"] [type=submit]'); A.wait_for_timeout(500); toggle('on', 'announce'); A.fill('#w-contact-whatsapp', '+234 803 000 0000'); A.click('[data-form="contact"] [type=submit]'); A.wait_for_timeout(500)
    see(); ok(V.inner_text('.hero-h').split() == ['Wear', 'Ilorin'], 'headline changed'); ok(not vis('.film'), 'section gone'); ok(V.evaluate("document.querySelector('[data-sec=phases] h2').textContent") == 'How <b>it</b> goes', 'heading changed, as text'); ok(vis('#siteBar') and 'Eid' in V.inner_text('#siteBar'), 'announcement shows'); ok(V.locator('#ftContact a[href="https://wa.me/2348030000000"]').count() == 1, 'WhatsApp link'); ok(not v.overflow()['bad'], 'visitor page fits'); V.screenshot(path=f'shots/site-changed-{size}.png')
    V.click('[data-barx]'); ok(not vis('#siteBar'), 'announcement closes')
    # a first visit: nothing remembered in the browser
    V.evaluate("localStorage.removeItem('ft.site')"); v.go('/', 2500); ok(V.inner_text('.hero-h').split() == ['Wear', 'Ilorin'] and not vis('.film'), 'right on a first visit too')
    # switches
    for k in ('tryon', 'discover', 'commissions', 'streaks', 'bag', 'signup', 'applications', 'contact', 'rail'): toggle(k, 'sections' if k == 'rail' else 'features')
    see(); ok(not any(map(vis, ('.hero-cta a[href*=challenge]', '#rail', '.bagbtn', '#homeFeed', '#homeDesigners', '.foot a[href="/try-on"]', '.nav a[href="/discover"]', '.nav a[href="/designers"]'))), 'links and buttons gone')
    for pth in ('/try-on', '/discover', '/designers'): v.go(pth, 1200); ok(vis('#siteOff') and not vis('#main'), pth + ' is off')
    v.go('/signin', 1200); ok(not vis('.auth-tabs [data-mode="up"]'), 'no new accounts'); v.go('/tailors', 1000); ok(not vis('#apply'), 'no applications')
    # templates
    A.fill('#wsFind', 'senator'); A.click('.sw[data-tpl="senator"]'); A.wait_for_timeout(600); v.go('/studio', 1500); v.go('/studio', 2500); ok(V.locator('[data-tpl]').count() > 20 and V.locator('[data-tpl="senator"]').count() == 0, 'design off the studio')
    # closed
    toggle_on = A.click('.sw[data-g="maintenance"]'); A.click('.sheet .btn:has-text("Close the site")'); A.wait_for_timeout(700); see(); ok(vis('#siteOff') and not vis('#main') and not vis('.foot'), 'closed sign'); V.screenshot(path=f'shots/site-closed-{size}.png')
    v.go('/signin?next=/admin', 1000); ok(vis('#main'), 'staff can sign in'); a.go('/', 1200); ok(A.locator('#siteBar').inner_text().startswith('The site is closed') and A.locator('#main').is_visible(), 'admin still gets in')
    a.go('/admin#website', 300); A.reload(); A.wait_for_selector('.lookrow'); toggle('on', 'maintenance')
    A.click('[data-reset="features"]'); A.click('.sheet .btn:has-text("Put it back")'); A.wait_for_timeout(900); see(); ok(vis('#main') and vis('.hero-cta a[href*=challenge]') and not vis('#siteOff'), 'open again, all features back')
    errs = [e for s in (a, v) for e in s.errors if '503' not in e]; ok(not errs, 'no errors: ' + ' | '.join(errs[:4])); a.close(); v.close()
print(f'site controls: {good} passed, {bad} failed')
