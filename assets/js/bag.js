/**
 * The bag: pieces taken from the rail or the walk, kept in this browser until they are sent to tailors.
 * Every piece is made to order, so "checkout" is one request for quotes per piece: each becomes a design on the
 * account, goes out with the chosen size (or the customer's own measurements), and tailors reply with a price.
 */
(() => {
  const KEY = 'ft.bag.v1', MAX = 20;
  document.addEventListener('DOMContentLoaded', () => {
    const { $ } = FT, A = window.FTApi, App = window.FTApp, Acc = window.FTAccount, PC = window.FTPieces, esc = FT.esc; if (!PC || !App) return;
    const btn = $('#bagBtn'), subs = new Set(); let mem = [];
    const clean = l => (Array.isArray(l) ? l : []).filter(x => x && PC.get(x.id) && PC.sizes.includes(x.size)).map(x => ({ id: x.id, size: x.size, qty: Math.max(1, Math.min(9, Math.round(+x.qty) || 1)) })).slice(0, MAX);
    const read = () => { try { return clean(JSON.parse(localStorage.getItem(KEY) || '[]')); } catch { return clean(mem); } };
    const write = l => { mem = l; try { localStorage.setItem(KEY, JSON.stringify(l)); } catch {} paint(); subs.forEach(f => f(l)); };
    const count = (l = read()) => l.reduce((n, x) => n + x.qty, 0), total = (l = read()) => l.reduce((n, x) => n + PC.get(x.id).price * x.qty, 0);
    function paint(pop = false) { if (!btn) return; const n = count(); $('b', btn).textContent = n; btn.classList.toggle('has', n > 0); $('.sr', btn).textContent = n === 1 ? ' piece' : ' pieces'; if (pop) { btn.classList.remove('pop1'); void btn.offsetWidth; btn.classList.add('pop1'); } }
    const Bag = (window.FTBag = {
      list: read, count, total, onChange: f => (subs.add(f), () => subs.delete(f)),
      add(id, size = 'M', qty = 1) { const l = read(), x = l.find(q => q.id === id && q.size === size); if (x) x.qty = Math.min(9, x.qty + qty); else if (l.length >= MAX) { FT.toast('Your bag is full. Send these to tailors first.'); return false; } else l.push({ id, size, qty }); write(clean(l)); paint(true); return true; },
      set(i, patch) { const l = read(); if (!l[i]) return; Object.assign(l[i], patch); const same = l.findIndex((q, j) => j !== i && q.id === l[i].id && q.size === l[i].size); if (same >= 0) { l[same].qty = Math.min(9, l[same].qty + l[i].qty); l.splice(i, 1); } write(clean(l)); },
      remove(i) { const l = read(); l.splice(i, 1); write(l); }, clear() { write([]); }, open,
    });

    let fitId = 'sizes', profiles = [], sheet = null;
    const row = (x, i) => { const p = PC.get(x.id); return `<li class="bg-row" data-i="${i}"><img src="${p.img}" alt="" width="84" height="108" loading="lazy"><div class="bg-d"><b>${esc(p.name)}</b><small>${esc(p.colour)} · ${esc(p.fabric)}</small>
      <div class="bg-c"><label><span class="sr">Size of ${esc(p.name)}</span><select data-size>${PC.sizes.map(s => `<option${s === x.size ? ' selected' : ''}>${s}</option>`).join('')}</select></label><span class="bg-q"><button type="button" data-q="-1" aria-label="One ${esc(p.name)} fewer">−</button><output>${x.qty}</output><button type="button" data-q="1" aria-label="One more ${esc(p.name)}" ${x.qty > 8 ? 'disabled' : ''}>+</button></span></div></div>
      <div class="bg-p"><b>${window.FTCraft.num('bag-' + x.id + x.size, FT.money(p.price * x.qty))}</b><button type="button" class="bg-x" data-rm aria-label="Remove ${esc(p.name)}">Remove</button></div></li>`; };
    function body() {
      const l = read(); if (!l.length) return `<h3>Your bag is empty</h3><p class="muted">Take a piece off the rail and it lands here.</p><div class="row-btns" style="margin-top:18px"><a class="btn ink" href="/">Go to the rail</a><a class="btn ghost" href="/studio">Design your own</a></div>`;
      const n = count(l); return `<h3>Your bag <span class="muted">${n}</span></h3><ul class="bg-list">${l.map(row).join('')}</ul>
        ${profiles.length ? `<div class="field bg-fit"><label for="bgFit">Cut to</label><select id="bgFit"><option value="sizes">The sizes above</option>${profiles.map(m => `<option value="${esc(m.id)}"${m.id === fitId ? ' selected' : ''}>${esc(m.label)}: ${esc(App.measureSummary(m))}</option>`).join('')}</select></div>` : ''}
        <div class="bg-sum"><span>Estimate</span><b>${window.FTCraft.num('bag', FT.money(total(l)))}</b></div><p class="muted small">Nothing is charged now. Verified tailors reply with their own price and delivery time for each piece, and you pick.</p>
        <p class="err" role="alert"></p><button class="btn gold bg-go" type="button" data-go>Get tailor quotes</button>`;
    }
    const redraw = () => { if (sheet && sheet.isConnected) { const f = document.activeElement, i = f?.closest?.('.bg-row')?.dataset.i, sel = f?.matches?.('[data-size]') ? '[data-size]' : f?.dataset?.q ? `[data-q="${f.dataset.q}"]` : null; $('.sheet-body', sheet).innerHTML = body(); const t = i != null && sel ? $(`.bg-row[data-i="${i}"] ${sel}`, sheet) : null; (t && !t.disabled ? t : $('.sheet-x', sheet))?.focus({ preventScroll: true }); } };
    async function open() {
      profiles = []; if (A.me()?.role === 'customer') { try { profiles = (await A.listMeasurements()).filter(m => !/^Standard (S|M|L|XL)$/.test(m.label)); } catch {} } if (!profiles.some(m => m.id === fitId)) fitId = 'sizes';
      sheet = App.sheet(body(), { onClose: () => { sheet = null; } }); sheet.classList.add('bag-sheet');
      sheet.addEventListener('click', e => { const r = e.target.closest('.bg-row'), q = e.target.closest('[data-q]'); if (r && q) { const i = +r.dataset.i, x = read()[i], n = x.qty + +q.dataset.q; if (n < 1) Bag.remove(i); else Bag.set(i, { qty: n }); redraw(); } else if (r && e.target.closest('[data-rm]')) { Bag.remove(+r.dataset.i); redraw(); } else { const g = e.target.closest('[data-go]'); if (g) send(g); } });
      sheet.addEventListener('change', e => { if (e.target.matches('[data-size]')) { Bag.set(+e.target.closest('.bg-row').dataset.i, { size: e.target.value }); redraw(); } if (e.target.id === 'bgFit') fitId = e.target.value; });
    }
    /** a measurement profile that holds a standard size, made once and reused */
    async function profileFor(size, have) { const label = 'Standard ' + size; let m = have.find(x => x.label === label); if (!m) { m = await A.saveMeasurement({ label, unit: 'cm', values: App.PRESETS[size], fit: 'regular', notes: 'A standard size chosen from the rail, not taken from the body.' }); have.push(m); } return m.id; }
    async function send(b) {
      let u = A.me(); if (!u) { App.closeSheet(); u = await Acc.ensure({ title: 'Sign in to get quotes', message: 'Your bag is kept. Tailors need an account to reply to.' }); if (!u) return; await open(); if (u.role === 'customer') { b = $('[data-go]', sheet); } else return; }
      if (u.role !== 'customer') { $('.err', sheet).textContent = 'Use a customer account to order. This one is a ' + u.role + ' account.'; return; }
      const l = read(), label = b.textContent, off = Number((window.FT_CONFIG?.rail || {}).lookOfferPercent) || 0, ids = new Set(l.map(x => x.id)), offered = off ? new Set(PC.looks.filter(k => k.pieces.length > 1 && k.pieces.every(p => ids.has(p))).flatMap(k => k.pieces)) : new Set(); b.disabled = true; $('.err', sheet).textContent = ''; let sent = 0;
      try {
        const have = await A.listMeasurements();
        for (const x of l) { const p = PC.get(x.id); b.innerHTML = `<span class="spin"></span>Sending ${sent + 1} of ${l.length}`; const mid = fitId !== 'sizes' && have.some(m => m.id === fitId) ? fitId : await profileFor(x.size, have); const d = await A.createDesign({ spec: p.spec, title: p.name }); const notes = [x.qty > 1 ? `Quantity: ${x.qty}. Please quote for all ${x.qty}.` : '', fitId === 'sizes' ? `Standard size ${x.size}.` : '', offered.has(x.id) ? `Part of a complete look: the customer was shown ${off}% off.` : ''].filter(Boolean).join(' '); await A.requestQuotes(d.id, { measurementId: mid, notes, deadline: null }); sent++; const now = read(), i = now.findIndex(q => q.id === x.id && q.size === x.size); if (i >= 0) { now.splice(i, 1); write(now); } }
        App.closeSheet(); FT.toast(sent === 1 ? 'Sent to verified tailors. Quotes arrive in My studio.' : `${sent} pieces sent to verified tailors. Quotes arrive in My studio.`); setTimeout(() => FT.go('/designs'), 900);
      } catch (e) { redraw(); const er = sheet && $('.err', sheet); if (er) er.textContent = (sent ? `${App.plural(sent, 'piece')} sent. The rest are still in your bag: ` : '') + (e.message || 'That did not go through.'); b.disabled = false; b.textContent = label; }
    }
    btn?.addEventListener('click', open); addEventListener('storage', e => { if (e.key === KEY) paint(); }); addEventListener('pageshow', () => paint()); paint();
  });
})();
