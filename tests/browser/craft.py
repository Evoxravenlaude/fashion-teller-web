"""The small movements and what they must never break: the card menu, the "+" that splits, the search box that clears, figures
that roll, the pictures that change by themselves and can be stopped, the foot of the page, photographs on every card; and that
all of it holds still for people who ask for less motion, and on Lite graphics.   python3 craft.py [desktop|phone]"""
import sys
from e2e_lib import *
size = sys.argv[1] if len(sys.argv) > 1 else 'desktop'; phone = SIZES[size][0] < 760; passed = failed = 0
def check(ok, label):
    global passed, failed
    if ok: passed += 1
    else: failed += 1; print('  FAIL', label)
FULL = "try{localStorage.setItem('ft.quality','full')}catch(e){}"
with sync_playwright() as p:
    s = Session(p, size); s.ctx.add_init_script(FULL); pg = s.go('/discover', 2500)
    # photographs
    n = pg.evaluate("() => { const l = [...document.querySelectorAll('.dcard .lk')]; return [l.length, l.filter(x => x.querySelector('img')).length] }"); check(n[0] >= 6 and n[0] == n[1], f'every card in view on Discover is a photograph ({n[1]} of {n[0]})')
    t = pg.evaluate("() => { const out = []; for (const t of FTEngine.TEMPLATES) if (!FTLooks.photo(FTEngine.normalize(t.spec || t))) out.push(t.id); return out }"); check(not t, f'so is every template {t[:6]}')
    bad = pg.evaluate("""async () => { const bad = []; for (const id of new Set(Object.values(FTLooks.MAP))) for (const tag of ['', '-s']) { const r = await fetch('/assets/media/looks/' + id + tag + '.webp', { method: 'HEAD' }); if (!r.ok) bad.push(id + tag); } return bad }"""); check(not bad, f'and every photograph is there {bad[:4]}')
    # the menu on a card
    b = pg.locator('.more-btn').first; b.scroll_into_view_if_needed(); pg.wait_for_timeout(400); b.focus(); pg.keyboard.press('Enter'); pg.wait_for_timeout(500)
    check(pg.locator('.morph [role="menuitem"]').count() == 3 and b.get_attribute('aria-expanded') == 'true', 'the card menu opens with the keyboard'); check(pg.evaluate("() => document.activeElement.getAttribute('role')") == 'menuitem', 'focus goes into it')
    pg.keyboard.press('ArrowDown'); check(pg.evaluate("() => document.activeElement.textContent.trim()") == 'See it in 3D', 'the arrow keys move along it'); r = pg.evaluate("() => { const r = document.querySelector('.morph').getBoundingClientRect(); return r.left >= 0 && r.right <= innerWidth && r.top >= 0 && r.bottom <= innerHeight }"); check(r, 'it stays on the screen')
    pg.keyboard.press('Escape'); pg.wait_for_timeout(500); check(pg.locator('.morph').count() == 0 and pg.evaluate("() => document.activeElement.classList.contains('more-btn')"), 'Esc closes it and gives focus back')
    href = pg.evaluate("() => { document.querySelector('.more-btn').click(); return [...document.querySelectorAll('.morph a')].map(a => a.getAttribute('href')) }"); check(any('/try-on?design=' in h for h in href) and any('/design?id=' in h for h in href), f'its choices lead to this design ({href})'); pg.mouse.click(5, 300); pg.wait_for_timeout(500); check(pg.locator('.morph').count() == 0, 'a click elsewhere closes it')
    # search
    q = pg.locator('input[type=search]').first; q.fill('kente'); pg.wait_for_timeout(1400); k = pg.locator('.dcard').count(); check(0 < k < 24, f'search narrows the list ({k})'); pg.locator('.clr-x').first.click(); pg.wait_for_timeout(1600); check(q.input_value() == '' and pg.locator('.dcard').count() == 24, 'clearing brings everything back'); check(pg.evaluate("() => document.activeElement.type") == 'search', 'and leaves the cursor in the box')
    # the "+"
    pg.evaluate("window.scrollTo(0, 0)"); pg.wait_for_timeout(500); check(pg.locator('.pl-i').first.evaluate('e => e.tabIndex') == -1, 'its choices are out of the tab order while it is closed'); pg.click('.pl-btn'); pg.wait_for_timeout(700)
    check(pg.get_attribute('.pl-btn', 'aria-expanded') == 'true' and pg.locator('.pl-i').count() == 3 and pg.locator('.pl-i').nth(1).is_visible(), 'the + splits into three choices'); pg.keyboard.press('Escape'); pg.wait_for_timeout(500); check(pg.get_attribute('.pl-btn', 'aria-expanded') == 'false', 'Esc closes it')
    if not phone:
        c = pg.locator('.dcard-art').nth(2); bx = c.bounding_box(); pg.mouse.move(bx['x'] + 30, bx['y'] + 40); pg.mouse.move(bx['x'] + bx['width'] - 20, bx['y'] + 60, steps=4); pg.wait_for_timeout(300); check(abs(float(c.evaluate("e => parseFloat(e.style.getPropertyValue('--ry')) || 0"))) > 1, 'a card tilts towards the pointer')
        pg.mouse.move(2, 400); pg.wait_for_timeout(300); check(c.evaluate("e => e.style.getPropertyValue('--ry')") == '0deg', 'and lies flat again')
    # a like
    s.login('customer'); pg = s.go('/discover', 2500); lk = pg.locator('.likebtn[aria-pressed="false"]').first; a = int(lk.inner_text().split()[0].replace('k', '')); lk.click(); pg.wait_for_timeout(1600); check(pg.locator('.sparks').count() == 0, 'the sparks clear up after themselves')
    # two "+" buttons never lie on top of each other
    if phone: check(pg.evaluate("() => { const a = document.querySelector('.pl-btn').getBoundingClientRect(), me = document.querySelector('.tabbar a:last-child').getBoundingClientRect(); return a.right <= me.left + 1 && getComputedStyle(document.querySelector('.tb-main')).visibility === 'hidden' }"), 'signed in on a phone there is one +, in the tab bar, and it covers nothing')
    # the foot of the page
    for path, what in (('/about', '.eg-w i'), ('/', '.lx-front')):
        pg = s.go(path, 1500); pg.evaluate("window.scrollTo(0, document.body.scrollHeight)"); pg.wait_for_timeout(1500); pg.evaluate("window.scrollTo(0, document.body.scrollHeight)"); pg.wait_for_timeout(2500); check(pg.locator(what).count() > 0, f'the picture at the foot of {path} is drawn'); check(pg.evaluate("() => [...document.querySelectorAll('.foot a')].every(a => a.getAttribute('href'))"), f'every link at the foot of {path} goes somewhere')
    err = [e for e in s.errors if '.mp4' not in e]; check(not err, f'no errors {err[:3]}'); s.close()

    # the opening picture, drawn on the graphics card: it changes by itself, and can be stopped
    s = Session(p, size, gl=True); s.ctx.add_init_script(FULL); pg = s.go('/', 1500); pg.wait_for_selector('.hero-stage.live', timeout=30000)
    check(pg.locator('#heroHold').is_visible(), 'there is a button to stop it'); pg.click('#heroHold'); check('Let' in pg.get_attribute('#heroHold', 'aria-label'), 'which then offers to start it again'); n0 = pg.inner_text('#demoName'); pg.mouse.move(4, 200); pg.wait_for_timeout(9500); check(pg.inner_text('#demoName') == n0, 'stopped, it stays on the same person'); check(not [e for e in s.errors if '.mp4' not in e], f'no errors {s.errors[:3]}'); s.close()

    # less motion
    b = p.chromium.launch(); w, h, _ = SIZES[size]; c = b.new_context(viewport={'width': w, 'height': h}, reduced_motion='reduce'); g = c.new_page(); g.goto(BASE + '/discover'); g.wait_for_timeout(3500)
    g.locator('.more-btn').first.scroll_into_view_if_needed(); g.locator('.more-btn').first.focus(); g.keyboard.press('Enter'); g.wait_for_timeout(200); check(g.locator('.morph [role="menuitem"]').count() == 3, 'with less motion the menu still opens'); g.keyboard.press('Escape')
    g.goto(BASE + '/about'); g.wait_for_timeout(1200); g.evaluate("window.scrollTo(0, 1e6)"); g.wait_for_timeout(1500); check(g.evaluate("() => [...document.querySelectorAll('.eg-w, .eg-w i')].every(e => getComputedStyle(e).animationName === 'none')"), 'and nobody walks at the foot of the page')
    g.goto(BASE + '/'); g.wait_for_timeout(2500); check(g.locator('#heroHold').is_hidden() and g.locator('.hero-stage.live').count() == 0, 'the opening picture is a still'); b.close()
print(f'small movements [{size}]: {passed} passed, {failed} failed'); sys.exit(1 if failed else 0)
