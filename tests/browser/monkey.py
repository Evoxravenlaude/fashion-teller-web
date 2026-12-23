"""Somebody clicking everything: random clicks, typing and key presses on every page and role, looking only for script errors, failed
requests and a page left stuck behind an overlay.   python3 monkey.py [desktop|phone] [seed] [clicks per page]"""
import sys, random
from e2e_lib import *
size = sys.argv[1] if len(sys.argv) > 1 else 'desktop'; seed = int(sys.argv[2]) if len(sys.argv) > 2 else 1; N = int(sys.argv[3]) if len(sys.argv) > 3 else 30; rnd = random.Random(seed)
PAGES = {None: ['/', '/discover', '/studio', '/designers', '/tailors', '/how-it-works', '/about', '/signin'], 'customer': ['/studio', '/designs', '/discover', '/orders', '/commissions', '/messages', '/account', '/design?id=d_feed21', '/designer?id=u_d2'], 'designer': ['/commissions', '/designs', '/account#designer'], 'tailor': ['/workshop', '/workshop#profile', '/account#payouts'], 'admin': ['/admin', '/admin#users', '/admin#payouts', '/admin#designs']}
PICK = """() => { const out = []; let i = 0; document.querySelectorAll('[data-mk]').forEach(e => delete e.dataset.mk); for (const e of document.querySelectorAll('button, a[href], summary, select, input:not([type=file]), textarea, [role=menuitem], [role=tab]')) { const r = e.getBoundingClientRect(); if (r.width < 4 || r.height < 4 || r.bottom < 0 || r.top > innerHeight || e.disabled) continue; const x = r.left + r.width / 2, y = r.top + r.height / 2, t = document.elementFromPoint(x, y); if (!t || !(e === t || e.contains(t))) continue; e.dataset.mk = i; out.push([i++, e.tagName, (e.getAttribute('aria-label') || e.textContent || e.name || '').trim().slice(0, 40), x, y]); } return out }"""
WORDS = ['Ada', '14', 'red silk gown with gold trim', '<b>x</b>', "o'neil", '0', '-5', '99999999', 'ade@example.com', '   ']
bad = 0; clicks = 0
with sync_playwright() as p:
    for who, pages in PAGES.items():
        s = Session(p, size); pg = s.page
        if who: s.login(who)
        for path in pages:
            n0 = len(s.errors); s.go(path, 900); trail = []
            for k in range(N):
                try:
                    els = pg.evaluate(PICK)
                    if not els: pg.keyboard.press('Escape'); pg.wait_for_timeout(250); els = pg.evaluate(PICK)
                    if not els: s.go(path, 700); continue
                    i, tag, name, x, y = rnd.choice(els); trail.append(name or tag); clicks += 1
                    if tag in ('INPUT', 'TEXTAREA'):
                        t = pg.evaluate("i => document.querySelector(`[data-mk='${i}']`)?.type", i)
                        if t in ('checkbox', 'radio', 'range', 'color'): pg.mouse.click(x, y)
                        else: pg.evaluate("([i, w]) => { const e = document.querySelector(`[data-mk='${i}']`); if (!e) return; e.focus(); try { e.value = w } catch {} e.dispatchEvent(new Event('input', { bubbles: true })); e.dispatchEvent(new Event('change', { bubbles: true })) }", [i, rnd.choice(WORDS)])
                    elif tag == 'SELECT': pg.evaluate("([i, r]) => { const e = document.querySelector(`[data-mk='${i}']`); if (!e || !e.options?.length) return; e.selectedIndex = Math.floor(r * e.options.length); e.dispatchEvent(new Event('change', { bubbles: true })) }", [i, rnd.random()])
                    else: pg.mouse.click(x, y)
                    pg.wait_for_timeout(rnd.choice([30, 120, 260]))
                    if rnd.random() < .12: pg.keyboard.press(rnd.choice(['Escape', 'Tab', 'Enter', 'ArrowDown']))
                    if rnd.random() < .15: pg.mouse.wheel(0, rnd.choice([-500, 400, 900]))
                except Exception as e:
                    if 'navigation' in str(e) or 'destroyed' in str(e) or 'context' in str(e).lower(): pg.wait_for_timeout(500)
                    else: raise
                if path.split('?')[0].split('#')[0] not in pg.url and rnd.random() < .5: s.go(path, 700)
            new = [e for e in s.errors[n0:] if '.mp4' not in e and 'requestfailed' not in e]
            if new: bad += 1; print(f'  [{size} {who or "out"}] {path}: {new[:3]}\n     after: {" > ".join(trail[-8:])}')
        s.close()
print(f'random clicks [{size}, seed {seed}]: {clicks} clicks, {bad} pages with errors'); sys.exit(1 if bad else 0)
