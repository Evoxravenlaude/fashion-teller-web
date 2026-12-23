/**
 * The home page's two opening screens.
 * The rail: every piece on its hanger. Drag to look along it, click one to take it down, turn it, bag it, hang it back.
 * The walk: six looks. Click a figure at the side (or drag) and it walks to the front; turn it; bag a piece or the lot.
 */
(() => {
  const start = () => {
    const { $, $$ } = FT, H = window.FTHang, PC = window.FTPieces, Bag = window.FTBag, esc = FT.esc; if (!H || !H.M || !PC) return;
    const { M, img, Swing, Stage, piece, cast, clamp, lerp, ease } = H, have = id => M.pieces[id];
    const lookOffer = clamp(Number((window.FT_CONFIG?.rail || {}).lookOfferPercent) || 0, 0, 90);
    const sizes = (id, on) => `<div class="sz" role="group" aria-label="Size">${PC.sizes.map(s => `<button type="button" data-size="${s}" aria-pressed="${s === on}">${s}</button>`).join('')}</div>`;
    const pickSize = (root, e, cb) => { const b = e.target.closest('[data-size]'); if (!b) return false; $$('[data-size]', b.parentNode).forEach(x => x.setAttribute('aria-pressed', x === b)); FT.ss.set('ft.size', b.dataset.size); cb?.(b.dataset.size); return true; };
    const sizeOf = root => $('[data-size][aria-pressed="true"]', root)?.dataset.size || null;
    const say = t => { const l = $('#railSay'); if (l) { l.textContent = ''; setTimeout(() => (l.textContent = t), 30); } };
    /* the button that starts a run: Add → Adding → Added → itself again */
    const busy = b => { const label = b.dataset.label || (b.dataset.label = b.textContent); b.dataset.state = 'adding'; b.setAttribute('aria-disabled', 'true'); b.textContent = 'Adding'; return () => { b.dataset.state = 'added'; b.textContent = 'Added ✓'; setTimeout(() => { b.removeAttribute('data-state'); b.removeAttribute('aria-disabled'); b.textContent = label; }, 1500); }; };
    const isBusy = b => b.getAttribute('aria-disabled') === 'true';

    /* ═════════ The rail ═════════ */
    (() => {
      const root = $('#rail'); if (!root) return;
      const hits = $('.rail-hits', root), panel = $('.rail-panel', root), list = PC.list.filter(p => have(p.id)).map(p => ({ ...p, m: M.pieces[p.id], sw: new Swing(), im: img(p.id), cx: 0, px: null, vx: 0, empty: false, inn: 0 }));
      hits.innerHTML = list.map((p, i) => `<button type="button" class="rail-hit" data-i="${i}" data-cursor="View" data-tone="accent" aria-label="${esc(p.name)}, ${FT.money(p.price)}. Take it down"></button>`).join('');
      if (matchMedia('(hover: none)').matches) $$('.rail-hint span', root)[0].textContent = 'Tap a piece to take it down';
      const btns = $$('.rail-hit', hits); let s = 0, v = 0, min = 0, k = 0.4, ry = 160, held = null, ghost = 0, drag = null, vPrev = 0, dirty = true, moved = 0;
      const st = new Stage(root, draw, step);
      const phone = () => st.W < 760;
      function layout() {
        const W = st.W, Ht = st.H; ry = Math.round(phone() ? Math.max(118, Ht * 0.19) : Math.max(120, Ht * 0.235)); k = (Ht * (phone() ? 0.44 : 0.47)) / 1.52 / H.PPM; let x = phone() ? 26 : W * 0.085; const gap = (phone() ? 0.05 : 0.06) * H.PPM * k;
        list.forEach(p => { const l = (p.m.hx - p.m.box[0]) * k, r = (p.m.box[2] - p.m.hx) * k; p.cx = x + l; x += l + r + gap; }); min = Math.min(0, W - x - (phone() ? 10 : W * 0.03)); s = clamp(s, min, 0); dirty = true; place();
      }
      function place() { btns.forEach((b, i) => { const p = list[i], q = p.m.box; b.style.transform = `translate(${(p.cx + s - (p.m.hx - q[0]) * k).toFixed(1)}px,${(ry - 14).toFixed(1)}px)`; b.style.width = (q[2] - q[0]) * k + 'px'; b.style.height = (q[3] - p.m.hy) * k + 20 + 'px'; }); }
      /* where a piece is held once it is down */
      function pose(p) { const W = st.W, Ht = st.H, h = p.m.box[3] - p.m.hy, y = phone() ? 92 : Math.max(96, Ht * 0.12), room = phone() ? (parseFloat(getComputedStyle(panel).paddingTop) || Ht * 0.5) - 12 : Ht * 0.93, kh = Math.min(k * 1.9, (room - y) / h, 1.05); return { x: phone() ? W / 2 : W * 0.35, y: y + (phone() ? 0 : Math.max(0, (Ht * 0.80 - y - h * kh) * 0.35)), k: kh }; }
      let held1 = null; const poseOf = p => { const key = p.id + st.W + '/' + st.H; if (!held1 || held1.key !== key || panel.hidden) held1 = { key, q: pose(p) }; return held1.q; };
      const at = p => { const x = p.cx + s, y = ry; if (!held || held.p !== p) return { x, y, k }; const q = poseOf(p), t = held.t; return { x: lerp(x, q.x, t), y: lerp(y, q.y, t) - Math.sin(clamp(t) * Math.PI) * 26 * (held.closing ? 0 : 1), k: lerp(k, q.k, t) }; };
      function step(dt, ts) {
        if (drag && drag.mode === 'rail') { const want = drag.s0 + (drag.x - drag.x0), over = want > 0 ? want : want < min ? want - min : 0, n = want - over + over * 0.35; v = lerp(v, (n - s) / dt, 0.5); s = n; dirty = true; }
        else if (Math.abs(v) > 2 || s > 0 || s < min) { s += v * dt; v *= Math.exp(-dt * 2.4); const o = s > 0 ? s : s < min ? s - min : 0; if (o) { v += (-o * 120 - v * 16) * dt; if (Math.abs(o) < 0.4 && Math.abs(v) < 6) { s -= o; v = 0; } } dirty = true; }
        else v = 0;
        const ax = clamp((v - vPrev) / dt, -9000, 9000); vPrev = v; if (dirty) { place(); dirty = false; } let live = Math.abs(v) > 2 || !!drag || s > 0.5 || s < min - 0.5;
        for (const p of list) { let a = ax, len = (p.m.box[3] - p.m.hy) * k; if (held && held.p === p) { const q = at(p), nv = p.px == null ? 0 : (q.x - p.px) / dt; a = clamp((nv - p.vx) / dt, -9000, 9000) * 0.34; p.vx = nv; p.px = q.x; len = (p.m.box[3] - p.m.hy) * q.k; } else { p.px = null; p.vx = 0; }
          if (!st.still) p.sw.step(dt, a, len); live = live || p.sw.live; }
        const g = held && !held.closing ? 1 : 0; ghost += (g - ghost) * Math.min(1, dt * 7); if (Math.abs(g - ghost) > 0.004) live = true; else ghost = g; if (st.still) ghost = g;
        if (held) { const h = held; if (!(drag && drag.mode === 'turn')) { const d = h.to - h.turn; h.tv += (d * 60 - h.tv * 13) * dt; h.turn += h.tv * dt; if (Math.abs(d) < 0.02 && Math.abs(h.tv) < 0.1) { h.turn = h.to; h.tv = 0; } else live = true; if (st.still) { h.turn = h.to; h.tv = 0; } } else live = true; }
        return live || ts < moved;
      }
      function draw(c) {
        const W = st.W, order = held ? [...list.filter(p => p !== held.p), held.p] : list;
        const g = c.createLinearGradient(0, ry - 2.5, 0, ry + 2.5); g.addColorStop(0, '#E9ECEF'); g.addColorStop(0.35, '#AEB4BA'); g.addColorStop(1, '#5E656C'); c.save(); c.globalAlpha = 1 - ghost * 0.45; c.fillStyle = 'rgba(27,35,51,.10)'; c.fillRect(0, ry + 7, W, 4); c.fillStyle = g; c.fillRect(0, ry - 2, W, 4); c.restore();
        for (const p of order) {
          const on = held && held.p === p, q = at(p); if (!on && (q.x < -260 || q.x > W + 260)) continue; const sheet = on && Math.abs(held.turn) > 0.02 ? img(p.id + '-turn') : null, a = p.sw.a, b = p.sw.b, pale = phone() ? 0.10 : lerp(0.15, 0.045, clamp((q.x - W * 0.5) / (W * 0.14))), alpha = on ? 1 : lerp(1, pale, ghost), pic = p.empty ? img(p.id + '-hanger') : p.im, y = q.y - p.inn;
          if (!p.empty) cast(c, pic, p.m, q.x, y, q.k, { a, b, alpha: alpha * alpha, dark: 0.2, dx: on ? 22 : 12, dy: on ? 28 : 14 });
          if (sheet && sheet.ok) { const n = p.m.n, t = ((held.turn % n) + n) % n, i = Math.floor(t), f = t - i; piece(c, sheet, p.m, q.x, y, q.k, { a, b, frame: i % n, cols: 4 }); if (f > 0.03) piece(c, sheet, p.m, q.x, y, q.k, { a, b, frame: (i + 1) % n, cols: 4, alpha: f }); }
          else piece(c, pic, p.m, q.x, y, q.k, { a, b, alpha });
        }
        st.drawPack(c);
      }

      /* ───── taking a piece down and hanging it back ───── */
      function take(i, focus) {
        const p = list[i]; if (!p || held) return; held = { p, i, t: 0, turn: 0, tv: 0, to: 0, closing: false }; p.sw.push(-0.3); if (p.m.n > 1) img(p.id + '-turn'); img(p.id + '-bare'); img(p.id + '-hanger'); v = 0;
        const size = FT.ss.get('ft.size');
        panel.innerHTML = `<button type="button" class="eyeb rp-x" data-x data-cursor="Close">Hang it back <span aria-hidden="true">×</span></button>
          <p class="eyeb">${esc(p.cat)}</p><h2 tabindex="-1" id="rpName">${esc(p.name)}</h2><p class="eyeb">${esc(p.material)}</p>
          <p class="rp-price">${FT.money(p.price)} <small>estimate, about ${p.days} days to make</small></p><p class="rp-text">${esc(p.text)}</p><p class="eyeb">${esc(p.colour)} · ${esc(p.fabric)}</p>
          <p class="eyeb rp-sl" id="rpSize">Size</p>${sizes(p.id, size)}<p class="rp-err" role="alert"></p>
          <div class="rp-btns"><button type="button" class="xb solid" data-add data-cursor="Add" data-tone="accent" data-off>Add to bag</button><button type="button" class="xb line" data-back data-cursor="Turn" data-off ${p.m.n > 1 ? '' : 'disabled'}>See the back</button></div>
          <p class="eyeb rp-hint">Drag across it for the other side. <span class="kbd">Esc to hang it back.</span></p>
          <p class="rp-more"><a href="/studio?template=${encodeURIComponent(p.id)}">Change it in the studio</a><a href="/try-on?template=${encodeURIComponent(p.id)}">Try it on</a></p>`;
        panel.hidden = false; root.classList.add('held'); hits.inert = true; requestAnimationFrame(() => panel.classList.add('on')); root.dataset.cursor = 'Turn';
        st.tween(720, t => { if (held && held.p === p && !held.closing) held.t = t; }, t => 1 - Math.pow(1 - t, 4)); if (focus !== false) $('#rpName', panel)?.focus({ preventScroll: true }); say(`${p.name} taken down`);
      }
      async function hangBack(focus = true) {
        if (!held || held.closing || held.packing) return; const h = held; h.closing = true; h.to = Math.round(h.turn / h.p.m.n) * h.p.m.n; panel.classList.remove('on'); root.classList.remove('held'); root.dataset.cursor = 'Drag'; const t0 = h.t;
        await st.tween(560, t => (h.t = t0 * (1 - t)), ease.io); h.p.sw.push(0.6); if (held === h) held = null; hits.inert = false; panel.hidden = true; panel.innerHTML = ''; if (focus) btns[h.i].focus({ preventScroll: true }); st.wake();
      }
      const flip = () => { if (!held) return; const n = held.p.m.n, b = $('[data-back]', panel), back = Math.abs((((held.to % n) + n) % n) - n / 2) < n / 4; held.to = back ? Math.ceil(held.to / n) * n : Math.round(held.to / n) * n + n / 2; if (b) b.textContent = back ? 'See the back' : 'See the front'; st.wake(); };
      const label = () => { if (!held) return; const n = held.p.m.n, t = ((held.to % n) + n) % n, b = $('[data-back]', panel); if (b) b.textContent = t > n / 4 && t < (3 * n) / 4 ? 'See the front' : 'See the back'; };
      async function add(btn) {
        const h = held; if (!h || isBusy(btn)) return; const size = sizeOf(panel), err = $('.rp-err', panel); if (!size) { err.textContent = 'Choose a size first. You can swap it for your own measurements later.'; $('.sz', panel).classList.remove('nudge'); void panel.offsetWidth; $('.sz', panel).classList.add('nudge'); return; }
        err.textContent = ''; const done = busy(btn), p = h.p; h.packing = true; h.to = Math.round(h.turn / p.m.n) * p.m.n; label(); if (Math.abs(h.turn - h.to) > 0.3) await st.wait(320);
        await st.pack([{ id: p.id, from: () => ({ ...at(p), a: p.sw.a }), off: () => { p.empty = true; p.sw.push(0.8); }, back: async () => { p.inn = 70; p.empty = false; await st.tween(460, t => (p.inn = 70 * (1 - t)), ease.out); p.sw.push(0.35); } }],
          { x: pose(p).x + (phone() ? 0 : 6), w: Math.min(phone() ? st.W * 0.46 : st.W * 0.21, st.H * 0.36), floor: phone() ? (parseFloat(getComputedStyle(panel).paddingTop) || st.H * 0.5) + 34 : st.H * 0.985, onIn: () => { Bag?.add(p.id, size); say(`${p.name}, size ${size}, added to your bag`); } });
        p.empty = false; h.packing = false; done();
      }
      panel.addEventListener('click', e => { if (pickSize(panel, e, () => ($('.rp-err', panel).textContent = ''))) return; if (e.target.closest('[data-x]')) hangBack(); else if (e.target.closest('[data-back]')) flip(); else { const b = e.target.closest('[data-add]'); if (b) add(b); } });
      hits.addEventListener('click', e => { const b = e.target.closest('.rail-hit'); if (b && !(drag && drag.far) && performance.now() > moved) take(+b.dataset.i); });
      hits.addEventListener('focusin', e => { const b = e.target.closest('.rail-hit'); if (!b || !b.matches(':focus-visible')) return; const p = list[+b.dataset.i], x = p.cx + s; if (x < 90 || x > st.W - 90) { const to = clamp(st.W / 2 - p.cx, min, 0), s0 = s; st.tween(420, t => { s = lerp(s0, to, t); dirty = true; }); } });
      root.addEventListener('pointerover', e => { const b = e.target.closest?.('.rail-hit'); if (!b || drag) return; const p = list[+b.dataset.i]; if (p.m.n > 1) img(p.id + '-turn'); if (e.pointerType === 'mouse') { p.sw.push(clamp((e.movementX || 0) * 0.05, -0.5, 0.5)); st.wake(); } });
      addEventListener('keydown', e => { if (!held || !st.seen || e.target.closest?.('.sheet')) return; if (e.key === 'Escape') hangBack(); else if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') { if (e.target.closest?.('input,select,textarea')) return; e.preventDefault(); held.to = Math.round(held.to) + (e.key === 'ArrowRight' ? 1 : -1); label(); st.wake(); } });
      root.addEventListener('pointerdown', e => { if (e.button || e.target.closest('.rail-panel')) return; drag = { id: e.pointerId, x0: e.clientX, y0: e.clientY, x: e.clientX, s0: s, mode: held ? (held.packing ? 'none' : 'turn') : 'rail', far: false, turn0: held?.turn, lt: e.timeStamp, lx: e.clientX }; if (!held) { v = 0; } st.wake(); });
      addEventListener('pointermove', e => { if (!drag || e.pointerId !== drag.id) return; if (!drag.far && Math.abs(e.clientX - drag.x0) > 6) { drag.far = true; root.classList.add('dragging'); try { root.setPointerCapture(drag.id); } catch {} } if (!drag.far) return; drag.x = e.clientX;
        if (drag.mode === 'turn' && held && held.p.m.n > 1) { const n = held.p.m.n, t = drag.turn0 + ((e.clientX - drag.x0) / Math.min(620, st.W * 0.8)) * n, d = Math.max(8, e.timeStamp - drag.lt) / 1000; held.tv = lerp(held.tv, (t - held.turn) / d, 0.4); held.turn = t; held.to = t; held.p.sw.w += clamp((e.clientX - drag.lx) * 0.0016, -0.05, 0.05); drag.lt = e.timeStamp; drag.lx = e.clientX; } st.wake(); });
      const end = e => { if (!drag || (e.pointerId != null && e.pointerId !== drag.id)) return; const d = drag; drag = null; root.classList.remove('dragging'); if (d.far) moved = performance.now() + 60; if (d.mode === 'turn' && held) { if (d.far) { held.to = Math.round(held.turn + clamp(held.tv, -30, 30) * 0.10); label(); } else if (e.type === 'pointerup' && !e.target.closest?.('.rail-panel')) { const q = pose(held.p), near = Math.abs(e.clientX - root.getBoundingClientRect().left - q.x) < (held.p.m.w * q.k) / 2 + 20; if (near) flip(); else hangBack(); } } st.wake(); };
      addEventListener('pointerup', end); addEventListener('pointercancel', end);
      root.addEventListener('wheel', e => { if (held || Math.abs(e.deltaX) <= Math.abs(e.deltaY)) return; e.preventDefault(); s = clamp(s - e.deltaX, min - 40, 40); v = -e.deltaX * 14; dirty = true; st.wake(); }, { passive: false });
      st.onsize = layout; layout(); st.api = { take, hangBack, get held() { return held?.p.id || null; }, get s() { return s; }, list }; root.stage = st; root.classList.add('ready');
      list.forEach((p, i) => p.im.ready.then(() => { st.paint(); if (!st.still) FT.ready.then(() => setTimeout(() => { p.sw.push((i % 2 ? 1 : -1) * (0.5 + 0.35 * Math.sin(i * 1.7))); st.wake(); }, 60 * i)); }));
    })();

    /* ═════════ The walk ═════════ */
    (() => {
      const root = $('#walk'); if (!root) return; const looks = PC.looks.filter(l => M.looks[l.id]).map(l => ({ ...l, m: M.looks[l.id], items: l.pieces.map(PC.get).filter(p => p && have(p.id)) })); if (!looks.length) { root.hidden = true; return; }
      const N = looks.length, stageEl = $('.walk-stage', root), panel = $('.walk-panel', root), hit = { l: $('.wk-l', root), m: $('.wk-m', root), r: $('.wk-r', root) };
      let pos = 0, cur = 0, vel = 0, drag = null, turn = 0, tv = 0, to = 0, g = {}, mini = [], olds = [], moving = false, near = false, moved = 0;
      const st = new Stage(root, draw, step), wrap = d => { d = ((d % N) + N) % N; return d > N / 2 ? d - N : d; }, look = i => looks[((i % N) + N) % N];
      const pic = (l, kind) => img('look-' + l.id + (kind ? '-' + kind : ''));
      function layout() {
        const r = root.getBoundingClientRect(), a = stageEl.getBoundingClientRect(), z = r.width / st.W || 1, x = (a.left - r.left) / z, y = (a.top - r.top) / z, w = a.width / z, h = a.height / z; g = { x: x + w * 0.5, y, w, h, floor: y + h * 0.945, k: Math.min((h * 0.86) / (1.93 * 450), (w * 0.62) / (0.95 * 450)), gap: w * (w < 520 ? 0.36 : 0.345) };
        const big = 0.42 * 450 * g.k, sm = big * 0.62, hh = 1.86 * 450 * g.k, put = (b, cx, ww, q) => { b.style.width = ww * 2 + 'px'; b.style.height = q + 'px'; b.style.transform = `translate(${cx - ww}px,${g.floor - q}px)`; }; put(hit.m, g.x, big, hh); put(hit.l, g.x - g.gap, sm, hh * 0.62); put(hit.r, g.x + g.gap, sm, hh * 0.62); slots();
      }
      const slotOf = i => { const el = $$('.slot', panel)[i]; if (!el) return null; const r = root.getBoundingClientRect(), a = el.getBoundingClientRect(), z = r.width / st.W || 1; return { x: (a.left - r.left) / z, y: (a.top - r.top) / z, w: a.width / z, h: a.height / z }; };
      function slots() { const its = look(cur).items, ss = its.map((_, i) => slotOf(i)); if (ss.some(x => !x)) return; const k = Math.min(...its.map((p, i) => { const m = M.pieces[p.id]; return Math.min((ss[i].h - 12) / (m.box[3] - m.hy), (ss[i].w - 6) / (m.box[2] - m.box[0])); }), 0.62); mini.forEach((q, i) => { if (!ss[i]) return; const m = q.m; q.k = k; q.x = ss[i].x + ss[i].w / 2 - ((m.box[0] + m.box[2]) / 2 - m.hx) * k; q.y = ss[i].y + 8; }); }
      function fill(first) {
        const l = look(cur), n = l.items.length, words = ['', 'One piece', 'Two pieces', 'Three pieces', 'Four pieces'][n]; const sum = l.items.reduce((s, p) => s + p.price, 0), fin = Math.round((sum * (1 - lookOffer / 100)) / 100) * 100, size = FT.ss.get('ft.size') || 'M';
        olds.push(...mini.map((q, i) => ({ ...q, vy: 0, t: -i * 0.05 }))); 
        panel.innerHTML = `<p class="eyeb">In this look</p><p class="eyeb">${words} · worn by ${l.by}</p><div class="wk-cols" style="--n:${n}">${l.items.map((p, i) => `<article class="wk-col" data-i="${i}" style="--i:${i}"><div class="slot"></div><h3>${esc(p.name)}</h3><p class="wk-mat">${esc(p.material)}</p><p class="wk-p">${FT.money(p.price)}</p>${sizes(p.id, size)}<button type="button" class="xb solid" data-add data-cursor="Add" data-tone="accent" data-off aria-label="Add ${esc(p.name)} to bag">Add</button></article>`).join('')}</div>
          <button type="button" class="wk-all" data-all data-cursor="Add" data-tone="accent" data-off><span>Complete the look</span><span class="wk-sum">${lookOffer ? `<s>${FT.money(sum)}</s> ` : ''}<b>${window.FTCraft.num('look', FT.money(fin))}</b></span></button><p class="wk-note">Prices are estimates. Tailors send their own quotes and you choose.</p>`;
        mini = l.items.map((p, i) => ({ id: p.id, m: M.pieces[p.id], im: img(p.id), sw: new Swing(), x: 0, y: 0, k: 0.3, up: first ? 0 : 130, al: first ? 1 : 0, empty: false })); slots();
        if (!first) mini.forEach((q, i) => setTimeout(() => st.tween(560, t => { q.up = 130 * (1 - t); q.al = clamp(t * 2.2); }, ease.out).then(() => q.sw.push(i % 2 ? 0.5 : -0.5)), 140 + i * 95));
        else mini.forEach((q, i) => q.sw.push(i % 2 ? 0.6 : -0.6));
        hit.l.setAttribute('aria-label', `View the look on the left: ${look(cur - 1).items.map(p => p.name).join(', ')}`); hit.r.setAttribute('aria-label', `View the look on the right: ${look(cur + 1).items.map(p => p.name).join(', ')}`); hit.m.setAttribute('aria-label', `Turn the figure around: ${l.items.map(p => p.name).join(', ')}`); hit.m.setAttribute('aria-pressed', 'false');
        if (near) load();
      }
      function load() { [0, 1, -1].forEach(d => { if (window.FT_RENDER?.quality !== 'lite' && !st.still && look(cur + d).m.walk) pic(look(cur + d), 'walk'); }); if (look(cur).m.n > 1) pic(look(cur), 'turn'); looks.forEach((l, i) => { if (Math.abs(wrap(i - cur)) > 1) H.drop('look-' + l.id + '-turn'); }); mini.forEach(q => { img(q.id + '-bare'); img(q.id + '-hanger'); }); }
      new IntersectionObserver(([e]) => { if (e.isIntersecting && !near) { near = true; looks.forEach(l => pic(l)); } }, { rootMargin: '900px' }).observe(root);
      { const heavy = new IntersectionObserver(([e]) => { if (e.isIntersecting) { heavy.disconnect(); near = true; load(); } }, { rootMargin: '320px' }); heavy.observe(root); }          // the walking and turning sheets are large: only once it is nearly in view
      looks.slice(0, 2).concat(looks.slice(-1)).forEach(l => pic(l).ready.then(() => st.paint()));
      async function go(d) { if (moving) return; moving = true; root.classList.add('moving'); const n0 = look(cur).m.n, away = Math.abs(turn - Math.round(turn / n0) * n0) > 0.5; if (away) { to = Math.ceil(to / n0) * n0; await st.wait(420); } const p0 = pos, t1 = cur + d; cur = t1; turn = to = tv = 0; fill(false); say(`Look ${(((cur % N) + N) % N) + 1} of ${N}, worn by ${look(cur).by}: ${look(cur).items.map(p => p.name).join(', ')}`);
        await st.tween(1050, t => (pos = lerp(p0, t1, t)), t => (t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2.4) / 2)); pos = t1; moving = false; root.classList.remove('moving'); turn = 0; to = 0; st.wake(); }
      const flip = () => { const n = look(cur).m.n; if (n < 2 || moving) return; const back = Math.round(to / (n / 2)) % 2; to = (Math.round(to / (n / 2)) + 1) * (n / 2); hit.m.setAttribute('aria-pressed', String(!back)); st.wake(); };
      let pp = 0;
      function step(dt, ts) {
        let live = false; if (drag && drag.far) { pos = drag.p0 - (drag.x - drag.x0) / g.gap; live = true; } vel = (pos - pp) / dt; pp = pos; if (Math.abs(vel) > 0.01) live = true;
        const d = to - turn; tv += (d * 34 - tv * 10.5) * dt; turn += tv * dt; if (st.still || (Math.abs(d) < 0.02 && Math.abs(tv) < 0.1)) { turn = to; tv = 0; } else live = true;
        for (const q of mini) { if (!st.still) q.sw.step(dt, 0, 200); live = live || q.sw.live || q.up > 0.5; }
        for (const q of olds) { q.t += dt; if (q.t > 0) { q.vy += 2600 * dt; q.up -= q.vy * dt; q.al -= dt * 3.6; q.sw.a += dt * 0.7; } live = true; } olds = st.still ? [] : olds.filter(q => q.al > 0);
        return live || ts < moved;
      }
      function figure(c, l, d) {
        const a = Math.abs(d); if (a > 1.75) return; const m = l.m, near1 = clamp(1 - a), e = near1, sc = lerp(0.62, 1, e) * (a > 1 ? lerp(1, 0.8, a - 1) : 1), x = g.x + Math.sign(d) * (a <= 1 ? a * g.gap : g.gap * (1 + (a - 1) * 0.75)), k = g.k * sc, alpha = a <= 1 ? lerp(0.62, 1, Math.min(1, e * 1.6)) : 0.62 * (1 - (a - 1) / 0.75), y = g.floor; if (alpha <= 0) return;
        const wk = m.walk && a > 0.002 && a < 1 ? pic(l, 'walk') : null, tn = a < 0.002 && Math.abs(turn) > 0.02 && m.n > 1 ? pic(l, 'turn') : null, fr = pic(l), x0 = x - m.cx * k, y0 = y - m.box[3] * k;
        c.save(); c.globalAlpha = alpha; const rx = 0.36 * 450 * k, sg = c.createRadialGradient(x, 0, 2, x, 0, rx); sg.addColorStop(0, 'rgba(24,32,52,.42)'); sg.addColorStop(0.55, 'rgba(24,32,52,.14)'); sg.addColorStop(1, 'rgba(24,32,52,0)'); c.save(); c.translate(0, y - 3 * sc); c.scale(1, 0.13); c.fillStyle = sg; c.fillRect(x - rx, -rx, rx * 2, rx * 2); c.restore();
        const one = (ox, al) => { c.save(); c.globalAlpha *= al;
          if (tn && tn.ok) { const n = m.n, t = ((turn % n) + n) % n, i = Math.floor(t), f = t - i; const dr = (q, w) => { c.globalAlpha = alpha * al * w; c.drawImage(tn, (q % 5) * m.w, Math.floor(q / 5) * m.h, m.w, m.h, x0 + ox, y0, m.w * k, m.h * k); }; dr(i % n, 1); if (f > 0.03) dr((i + 1) % n, f); }
          else if (wk && wk.ok) { const w = Math.floor(m.w * 0.7), h = Math.floor(m.h * 0.7), i = Math.min(15, Math.floor(near1 * 16)); c.drawImage(wk, (i % 4) * w, Math.floor(i / 4) * h, w, h, x0 + ox, y0, m.w * k, m.h * k); }
          else if (fr.ok) { if (a > 0.5) { const s = soft(l, fr, m); c.drawImage(s, x0 + ox, y0, m.w * k, m.h * k); } else c.drawImage(fr, x0 + ox, y0, m.w * k, m.h * k); }
          c.restore(); };
        const blur = clamp(Math.abs(vel) * g.gap * 0.0165 * (0.35 + a), 0, 46); if (blur > 5 && !st.still) { const s = Math.sign(vel); for (let i = 3; i > 0; i--) one((s * blur * i) / 3, 0.2); } one(0, 1); c.restore();
      }
      /* the figures at the sides are a little out of focus */
      const softs = new Map(), soft = (l, im, m) => { let s = softs.get(l.id); if (s) return s; const q = 0.30; s = document.createElement('canvas'); s.width = Math.round(m.w * q); s.height = Math.round(m.h * q); const x = s.getContext('2d'); x.imageSmoothingQuality = 'high'; x.drawImage(im, 0, 0, s.width, s.height); softs.set(l.id, s); return s; };
      function draw(c) {
        if (!g.w) return; c.fillStyle = 'rgba(99,107,115,.32)'; c.fillRect(0, g.floor + 1, st.W, 1);
        looks.map((l, i) => [l, wrap(i - pos)]).sort((a, b) => Math.abs(b[1]) - Math.abs(a[1])).forEach(([l, d]) => figure(c, l, d));
        const s0 = mini[0] && bar; if (s0) { const y = s0.y, gr = c.createLinearGradient(0, y - 2, 0, y + 2); gr.addColorStop(0, '#DDE1E5'); gr.addColorStop(1, '#666D74'); c.fillStyle = gr; c.fillRect(s0.x, y - 1.5, s0.w, 3); }
        for (const q of [...olds, ...mini]) { if (q.al <= 0) continue; const im = q.empty ? img(q.id + '-hanger') : q.im, y = q.y - q.up; if (!q.empty) cast(c, im, q.m, q.x, y, q.k, { a: q.sw.a, b: q.sw.b, alpha: clamp(q.al), dx: 7, dy: 9, dark: 0.2 }); piece(c, im, q.m, q.x, y, q.k, { a: q.sw.a, b: q.sw.b, alpha: clamp(q.al) }); }
        st.drawPack(c);
      }
      let bar = null; const rail0 = () => { const el = $('.wk-cols', panel); if (!el || !mini[0]) { bar = null; return; } const r = root.getBoundingClientRect(), a = el.getBoundingClientRect(), z = r.width / st.W || 1; bar = { x: (a.left - r.left) / z, w: a.width / z, y: mini[0].y }; };
      const bagAt = () => (st.W < 760 && mini[0] && slotOf(0) ? { x: st.W * 0.5, w: Math.min(st.W * 0.44, 190), floor: slotOf(0).y + slotOf(0).h + Math.min(st.W * 0.44, 190) * 0.86 } : { x: g.w < 520 ? g.x + g.w * 0.22 : g.x + g.gap * 1.06, w: Math.min(g.w * 0.36, g.h * 0.34, 250), floor: g.floor + 10 });
      const item = q => ({ id: q.id, from: () => ({ x: q.x, y: q.y - q.up, k: q.k, a: q.sw.a }), off: () => { q.empty = true; q.sw.push(0.9); }, back: async () => { q.empty = false; q.up = 60; q.al = 0; await st.tween(460, t => { q.up = 60 * (1 - t); q.al = clamp(t * 2); }, ease.out); q.sw.push(0.35); } });
      panel.addEventListener('click', async e => {
        if (pickSize(panel, e)) return; const l = look(cur), b = e.target.closest('[data-add]'), all = e.target.closest('[data-all]'), mine = mini;
        if (b && !isBusy(b)) { const col = b.closest('.wk-col'), i = +col.dataset.i, p = l.items[i], size = sizeOf(col) || 'M', done = busy(b); await st.pack([item(mine[i])], { ...bagAt(), onIn: () => { Bag?.add(p.id, size); say(`${p.name}, size ${size}, added to your bag`); } }); mine[i].empty = false; done(); }
        else if (all && !isBusy(all)) { const cols = $$('.wk-col', panel).map(c => sizeOf(c) || 'M'), t = $('span', all); all.setAttribute('aria-disabled', 'true'); all.dataset.state = 'adding'; t.textContent = 'Adding the look'; await st.pack(mine.map(item), { ...bagAt(), onIn: (_, i) => Bag?.add(l.items[i].id, cols[i]) }); mine.forEach(q => (q.empty = false)); all.dataset.state = 'added'; t.textContent = 'Look added ✓'; say(`${l.items.length} pieces added to your bag`); setTimeout(() => { all.removeAttribute('data-state'); all.removeAttribute('aria-disabled'); t.textContent = 'Complete the look'; }, 1600); }
      });
      hit.l.addEventListener('click', () => performance.now() > moved && go(-1)); hit.r.addEventListener('click', () => performance.now() > moved && go(1)); hit.m.addEventListener('click', () => performance.now() > moved && flip());
      stageEl.addEventListener('keydown', e => { if (e.key === 'ArrowLeft') { e.preventDefault(); go(-1); } if (e.key === 'ArrowRight') { e.preventDefault(); go(1); } });
      stageEl.addEventListener('pointerdown', e => { if (e.button || moving) return; drag = { id: e.pointerId, x0: e.clientX, x: e.clientX, p0: pos, far: false, t: e.timeStamp }; });
      addEventListener('pointermove', e => { if (!drag || e.pointerId !== drag.id) return; if (!drag.far && Math.abs(e.clientX - drag.x0) > 7) { drag.far = true; to = turn = tv = 0; root.classList.add('dragging'); try { stageEl.setPointerCapture(drag.id); } catch {} } drag.x = e.clientX; if (drag.far) st.wake(); });
      const end = e => { if (!drag || e.pointerId !== drag.id) return; const d = drag; drag = null; root.classList.remove('dragging'); if (!d.far) return; moved = performance.now() + 60; const moveBy = pos - cur, quick = (d.x0 - e.clientX) / Math.max(40, e.timeStamp - d.t); const n = Math.abs(moveBy) > 0.32 || Math.abs(quick) > 0.45 ? Math.sign(moveBy) : 0; if (n) { const p0 = pos; pos = p0; go(n); } else { const p0 = pos; st.tween(420, t => (pos = lerp(p0, cur, t)), ease.out); } };
      addEventListener('pointerup', end); addEventListener('pointercancel', end);
      const relayout = () => { layout(); rail0(); st.paint(); }; st.onsize = relayout; new ResizeObserver(() => relayout()).observe(panel); fill(true); relayout(); new MutationObserver(() => relayout()).observe(panel, { childList: true });
      document.fonts?.ready.then(relayout); mini.forEach(q => q.im.ready.then(() => st.paint())); st.api = { go, flip, get cur() { return ((cur % N) + N) % N; }, get turn() { return turn; }, looks }; root.stage = st; root.classList.add('ready');
    })();
  };
  document.addEventListener('DOMContentLoaded', () => setTimeout(start));
})();
