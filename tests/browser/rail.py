"""The opening picture, the rail, the walk and the bag: the three looks of the opening picture; looking along the rail, taking a piece down, turning it, bagging it, hanging it
back; walking through the looks; the bag drawer; and sending the bag to tailors.   python3 rail.py [desktop|phone]"""
import sys
from e2e_lib import *
size = sys.argv[1] if len(sys.argv) > 1 else 'desktop'; phone = SIZES[size][0] < 760; passed = failed = 0
def check(ok, label):
    global passed, failed
    if ok: passed += 1
    else: failed += 1; print('  FAIL', label)
RAIL = "document.getElementById('rail').stage.api"; WALK = "document.getElementById('walk').stage.api"
with sync_playwright() as p:
    s = Session(p, size); pg = s.go('/', 2200); W, H = SIZES[size][:2]; bag = lambda: int(pg.inner_text('#bagBtn b'))
    # the opening picture comes first, the rail second, the walk third
    order = pg.evaluate("() => [...document.querySelectorAll('main > section')].slice(0, 3).map(x => x.id || x.className.split(' ')[0])"); check(order == ['hero', 'rail', 'walk'] or [o.replace('home', 'hero') for o in order] == ['hero', 'rail', 'walk'], f'the page opens on the picture, then the rail, then the walk ({order})')
    check(pg.locator('h1').count() == 1 and pg.evaluate("() => document.querySelector('h1').getBoundingClientRect().top") < H * 1.2, 'with the headline on the first screen')
    check(pg.locator('#heroDots button').count() == 4 and pg.evaluate("() => { const im = document.querySelector('.hs-model'); return !!im && im.complete && im.naturalWidth > 300 }"), 'a person in our clothes, and three more to look at')
    n0 = pg.inner_text('#demoName'); pg.locator('#heroDots button').nth(1).click(); pg.wait_for_function("n => { const t = document.querySelector('#demoName').textContent.trim(); return t && t !== n }", arg=n0.strip(), timeout=9000); check(pg.get_attribute('#heroDots button:nth-child(2)', 'aria-pressed') == 'true' and 'template=' in pg.get_attribute('#demoName', 'href'), 'the second look comes up, and its name opens it in the studio')
    pg.evaluate("() => document.getElementById('rail').scrollIntoView({ behavior: 'instant' })"); pg.wait_for_timeout(1200)
    hits = pg.locator('.rail-hit'); n = hits.count(); check(n == 14, f'14 pieces on the rail ({n})')
    check(pg.evaluate("() => FTPieces.list.every(p => FT_RAIL.pieces[p.id]) && FTPieces.looks.every(l => FT_RAIL.looks[l.id])"), 'every piece and look has its pictures')
    check(pg.evaluate("() => FTPieces.list.every(p => p.price === FTEngine.price(p.spec, {}).price && p.price > 0)"), 'prices come from the engine')
    check(pg.evaluate("() => { const c = document.querySelector('#rail canvas'), d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let k = 0; for (let i = 3; i < d.length; i += 40) if (d[i] > 200) k++; return k > 1500 }"), 'the rail is drawn')
    # look along it
    y = pg.evaluate("() => { const r = document.querySelector('.rail-hit').getBoundingClientRect(); return r.top + r.height / 2 }"); s0 = pg.evaluate(f'() => {RAIL}.s')
    pg.mouse.move(W * .8, y); pg.mouse.down(); [pg.mouse.move(W * (.8 - (.05 if phone else .025) * i), y) for i in range(1, 9)]; pg.mouse.up(); s1 = pg.evaluate(f'() => {RAIL}.s'); pg.wait_for_timeout(500); s2 = pg.evaluate(f'() => {RAIL}.s')
    check(s1 < s0 - 60, f'dragging moves the rail ({s0:.0f} → {s1:.0f})'); check(s2 <= s1, 'it glides on after letting go'); check(pg.evaluate(f'() => {RAIL}.held') is None, 'a drag does not take a piece down')
    pg.mouse.move(W * .1, y); pg.mouse.down(); [pg.mouse.move(W * (.1 + .2 * i), y) for i in range(1, 5)]; pg.mouse.up(); pg.wait_for_timeout(1500)
    # take one down
    i = pg.evaluate("() => FTPieces.list.findIndex(p => p.id === 'classic-tee')" if phone else "() => FTPieces.list.findIndex(p => p.id === 'chinos')"); pid = pg.evaluate('i => FTPieces.list[i].id', i)
    pg.evaluate(f"i => {RAIL} && document.querySelectorAll('.rail-hit')[i].focus()", i); pg.wait_for_timeout(600); pg.keyboard.press('Enter'); pg.wait_for_timeout(1000)
    check(pg.evaluate(f'() => {RAIL}.held') == pid, 'Enter takes the piece down'); check(pg.locator('.rail-panel h2').is_visible(), 'its panel opens'); check(pg.evaluate("() => document.activeElement.id") == 'rpName', 'focus moves to its name'); check(pg.evaluate("() => document.querySelector('.rail-hits').inert"), 'the rest of the rail waits')
    pg.click('.rail-panel [data-add]'); pg.wait_for_timeout(200); check('size' in pg.inner_text('.rp-err').lower() and bag() == 0, 'a size is asked for first')
    if pg.evaluate('id => FT_RAIL.pieces[id].n > 1', pid):
        pg.wait_for_function("id => FTHang.img(id + '-turn').ok", arg=pid, timeout=20000); pg.click('.rail-panel [data-back]'); pg.wait_for_timeout(200); check(pg.inner_text('.rail-panel [data-back]').lower() == 'see the front', 'see the back turns it round'); pg.wait_for_timeout(700); pg.click('.rail-panel [data-back]'); check(pg.inner_text('.rail-panel [data-back]').lower() == 'see the back', 'and round again')
    pg.click('.rail-panel [data-size="L"]'); check(pg.inner_text('.rp-err') == '', 'choosing a size clears the message'); pg.wait_for_timeout(500); pg.click('.rail-panel [data-add]'); pg.wait_for_timeout(120); check(pg.inner_text('.rail-panel [data-add]').lower() == 'adding', 'the button says so while it is bagged')
    pg.wait_for_function("() => document.querySelector('#bagBtn b').textContent === '1'", timeout=9000); pg.wait_for_function("() => /added/i.test(document.querySelector('.rail-panel [data-add]').textContent)", timeout=9000); check(True, 'it lands in the bag'); check('added to your bag' in pg.inner_text('#railSay'), 'and that is announced')
    pg.wait_for_timeout(1700); pg.keyboard.press('Escape'); pg.wait_for_timeout(1000); check(pg.evaluate(f'() => {RAIL}.held') is None and pg.locator('.rail-panel').is_hidden(), 'Esc hangs it back'); check(pg.evaluate("i => document.activeElement === document.querySelectorAll('.rail-hit')[i]", i), 'focus goes back to the piece')
    pg.evaluate("i => document.querySelectorAll('.rail-hit')[i].click()", i); pg.wait_for_timeout(900); check(pg.locator('.rail-panel [data-size="L"][aria-pressed="true"]').count() == 1, 'the size is remembered'); pg.click('.rail-panel [data-x]'); pg.wait_for_timeout(900)
    # the walk
    pg.evaluate("() => document.getElementById('walk').scrollIntoView()"); pg.wait_for_timeout(900); a = pg.inner_text('.walk-panel h3 >> nth=0'); check(pg.locator('.wk-col').count() == 3, 'the first look has three pieces')
    pg.locator('.wk-r').click(); pg.wait_for_timeout(2200); b = pg.inner_text('.walk-panel h3 >> nth=0'); check(a != b and pg.evaluate(f'() => {WALK}.cur') == 1, 'clicking the figure at the side brings it to the front')
    pg.locator('.wk-m').click(); pg.wait_for_timeout(900); check(pg.get_attribute('.wk-m', 'aria-pressed') == ('true' if pg.evaluate("() => FT_RAIL.looks.studio.n > 1") else 'false'), 'the centre figure turns round')
    bx = pg.locator('.walk-stage').bounding_box(); cy = max(120, bx['y'] + bx['height'] * .5); cx = bx['x'] + bx['width'] * .5; pg.mouse.move(cx, cy); pg.mouse.down(); [pg.mouse.move(cx + bx['width'] * .07 * j, cy) for j in range(1, 6)]; pg.mouse.up(); pg.wait_for_timeout(2300); check(pg.evaluate(f'() => {WALK}.cur') == 0, 'dragging goes back a look')
    pg.locator('.wk-l').focus(); pg.keyboard.press('ArrowLeft'); pg.wait_for_timeout(2300); check(pg.evaluate(f'() => {WALK}.cur') == 5, 'the looks go round in a loop, by keyboard too'); pg.keyboard.press('ArrowRight'); pg.wait_for_timeout(2300)
    tot = pg.evaluate("() => FTPieces.looks[0].pieces.reduce((n, id) => n + FTPieces.get(id).price, 0)"); check(pg.inner_text('.wk-sum b').replace(',', '').replace('₦', '') == str(tot), 'the look total adds up'); check(pg.locator('.wk-sum s').count() == 0, 'no struck-out price while no offer is set')
    pg.locator('.wk-col [data-size="S"]').first.click(); pg.locator('.wk-all').scroll_into_view_if_needed(); pg.click('.wk-all'); pg.wait_for_function("() => document.querySelector('#bagBtn b').textContent === '4'", timeout=12000); check(True, 'complete the look bags all three'); pg.wait_for_function("() => !document.querySelector('.wk-all').dataset.state", timeout=12000)
    check(pg.evaluate("() => FTBag.list().some(x => x.id === 'olive-bomber' && x.size === 'S')"), 'each in the size chosen for it'); o = s.overflow(); check(o['sw'] <= o['w'] + 1, f'nothing runs off the side ({o})')
    # the bag, on another page
    pg = s.go('/discover', 900); check(bag() == 4, 'the bag is on every page'); pg.click('#bagBtn'); pg.wait_for_timeout(700); check(pg.locator('.bg-row').count() == pg.evaluate('() => FTBag.list().length'), 'the drawer lists it')
    t0 = pg.evaluate('() => FTBag.total()'); pg.locator('.bg-row [data-q="1"]').first.click(); check(pg.evaluate('() => FTBag.total()') > t0 and bag() == 5, 'one more of a piece'); pg.locator('.bg-row [data-size]').first.select_option('XL'); check(pg.evaluate("() => FTBag.list()[0].size") == 'XL', 'a size can be changed'); k = pg.locator('.bg-row').count(); pg.locator('.bg-row [data-rm]').last.click(); check(pg.locator('.bg-row').count() == k - 1, 'a piece can be taken out')
    pg.click('.bg-go'); pg.wait_for_timeout(900); check(pg.locator('.auth-form').is_visible(), 'signed out, it asks for an account'); check(pg.evaluate('() => FTBag.count()') > 0, 'and keeps the bag'); pg.keyboard.press('Escape'); pg.wait_for_timeout(900)
    s.login('customer'); pg.click('#bagBtn'); pg.wait_for_timeout(900); m = pg.evaluate('() => FTBag.list().length'); d0 = pg.evaluate('async () => (await FTApi.listDesigns()).length'); pg.click('.bg-go'); pg.wait_for_url(lambda u: u.endswith('/designs'), timeout=15000); pg.wait_for_timeout(1000)
    got = pg.evaluate("async () => { const l = await FTApi.listDesigns(), out = []; for (const d of l) { const r = await FTApi.getRequest(d.id); out.push([d.title, d.status, r && r.notes]); } return out }"); check(len(got) == d0 + m, f'each piece becomes a design ({d0} + {m} → {len(got)})'); check(sum(1 for g in got if g[2] and 'Standard size' in g[2]) == m, 'each has gone to tailors with its size'); check(any(g[2] and 'Quantity: ' in g[2] for g in got), f'and how many {[g[2] for g in got]}'); check(pg.evaluate('() => FTBag.count()') == 0 and bag() == 0, 'the bag is empty')
    prof = pg.evaluate("async () => (await FTApi.listMeasurements()).filter(m => /^Standard /.test(m.label)).map(m => m.label)"); check(len(prof) == len(set(prof)) and prof, f'one measurement profile per size ({prof})')
    pg.evaluate("async () => { FTBag.add('tank', 'M'); await FTApi.logout() }"); s.login('tailor'); pg.click('#bagBtn'); pg.wait_for_timeout(700); pg.click('.bg-go'); pg.wait_for_timeout(300); check('customer account' in pg.inner_text('.bag-sheet .err'), 'a tailor is told to use a customer account')
    err = [e for e in s.errors if '.mp4' not in e]; check(not err, f'no errors: {err[:4]}')      # leaving the page stops the film half way; s.close()
    # someone who asked for less motion
    b = p.chromium.launch(); c = b.new_context(viewport={'width': W, 'height': H}, reduced_motion='reduce'); g = c.new_page(); g.goto(BASE + '/'); g.wait_for_timeout(1500); g.locator('.rail-hit').nth(2).click(); g.wait_for_timeout(300); g.click('.rail-panel [data-size="M"]'); g.click('.rail-panel [data-add]'); g.wait_for_timeout(400); check(g.inner_text('#bagBtn b') == '1', 'with reduced motion a piece is bagged at once'); g.keyboard.press('Escape'); g.wait_for_timeout(300); g.locator('.wk-r').click(); g.wait_for_timeout(300); check(g.evaluate(f'() => {WALK}.cur') == 1, 'and the walk changes at once'); b.close()
print(f'rail and bag [{size}]: {passed} passed, {failed} failed')
