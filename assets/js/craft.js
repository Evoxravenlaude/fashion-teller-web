/**
 * Fashion Teller craft: the small movements that make the page feel like an object in the hand. Loaded on every page.
 *
 *   FTCraft.num(key, text)      markup for a figure that rolls, digit by digit, whenever it is drawn again with another value
 *   FTCraft.swap(el, html)      change what a label says: the old words blur away, the new ones settle
 *   FTCraft.burst(el)           confetti thrown up from a button; some of it lands on the button
 *   FTCraft.like(btn)           a heart that throws off a few sparks
 *   FTCraft.menu(btn, items)    a menu that grows out of the button that opened it
 *   FTCraft.people(list, more)  a row of faces: the one under the pointer rises, and lifts its neighbours a little
 *   FTCraft.fan(pictures)       a small stack of pictures that fans out
 *   FTCraft.check()             a tick that draws itself
 *
 * On their own, from markup: cards that tilt under a glare, fields that shake when wrong, search boxes whose words dissolve,
 * pictures that come into focus, arrows that open up, the "+" that splits into choices.
 * All of it is decoration: with reduced motion, or on Lite graphics, things simply change.
 */
(() => {
  const FT = window.FT, { $, $$, reduced, fine } = FT, C = (window.FTCraft = {});
  const calm = () => reduced || (FT.render || {}).quality === 'lite';
  const esc = FT.esc, clamp = (v, a, b) => Math.max(a, Math.min(b, v)), svg = (d, extra = '') => `<svg viewBox="0 0 24 24" fill="none" aria-hidden="true"${extra}><path d="${d}" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
  C.svg = svg; C.calm = calm;

  /* ───── tilt, with the light following the pointer ───── */
  const TILT = '[data-tilt],.dcard-art,.pcard,.mcard'; let tilted = null, tq = 0, te = null;
  const level = el => { if (!el) return; el.classList.remove('tilting'); for (const k of ['--rx', '--ry']) el.style.setProperty(k, '0deg'); el.style.setProperty('--gl', '0'); };
  if (fine && !reduced) {
    document.addEventListener('pointermove', e => {
      if (e.pointerType === 'touch' || calm()) return; te = e; if (tq) return;
      tq = requestAnimationFrame(() => {
        tq = 0; const el = te.target.closest?.(TILT); if (el !== tilted) { level(tilted); tilted = el || null; if (el && !el.querySelector(':scope>.glare')) { el.classList.add('tilt'); el.insertAdjacentHTML('beforeend', '<i class="glare" aria-hidden="true"></i>'); } }
        if (!el) return; const r = el.getBoundingClientRect(), x = clamp((te.clientX - r.left) / r.width, 0, 1), y = clamp((te.clientY - r.top) / r.height, 0, 1), k = +(el.dataset.tilt || 0) || Math.min(9, 1700 / Math.max(r.width, r.height));
        el.classList.add('tilting'); el.style.setProperty('--ry', `${((x - 0.5) * 2 * k).toFixed(2)}deg`); el.style.setProperty('--rx', `${((0.5 - y) * 2 * k).toFixed(2)}deg`); el.style.setProperty('--gx', `${(x * 100).toFixed(1)}%`); el.style.setProperty('--gy', `${(y * 100).toFixed(1)}%`); el.style.setProperty('--gl', '1');
      });
    }, { passive: true });
    document.addEventListener('pointerleave', () => { level(tilted); tilted = null; });
  }

  /* ───── figures that roll ───── */
  const lastNum = new Map();
  C.num = (key, text) => `<span class="num" data-num="${esc(key)}">${esc(text)}</span>`;
  function roll(el, from, to) {
    const a = [...from], b = [...to], n = b.length; let k = 0;
    el.innerHTML = `<span class="sr">${esc(to)}</span><span aria-hidden="true">${b.map((ch, i) => { const o = a[a.length - n + i]; if (o === ch) return `<span class="nd">${ch === ' ' ? '&nbsp;' : esc(ch)}</span>`; const d = k++; return `<span class="nd go" style="--d:${d * 45}ms"><i>${o && o !== ' ' ? esc(o) : ''}</i><b>${ch === ' ' ? '&nbsp;' : esc(ch)}</b></span>`; }).join('')}</span>`;
    clearTimeout(el._t); el._t = setTimeout(() => { if (el.isConnected) el.textContent = to; }, 620 + k * 45);
  }
  /** give an element a new figure */
  C.digits = (el, text) => { if (!el) return; text = String(text); const was = el.dataset.v ?? el.textContent; if (was === text) return; el.dataset.v = text; el.classList.add('num'); if (calm() || !was) { el.textContent = text; return; } roll(el, was, text); };
  const seeNums = root => { for (const el of root.matches?.('.num[data-num]') ? [root] : root.querySelectorAll?.('.num[data-num]') || []) { if (el._seen) continue; el._seen = 1; const k = el.dataset.num, to = el.textContent, was = lastNum.get(k); lastNum.set(k, to); if (was != null && was !== to && !calm()) roll(el, was, to); } };

  /* ───── words that change ───── */
  C.swap = (el, html) => {
    if (!el || (el._want ?? el.innerHTML) === html) return Promise.resolve(); const was = el.innerHTML; el._want = html; const my = (el._swap = (el._swap || 0) + 1);
    if (calm() || was === html || !was.trim()) { el.classList.remove('swap-out', 'swap-in'); el.innerHTML = html; return Promise.resolve(); }
    el.classList.add('swap-out'); el.classList.remove('swap-in');
    return new Promise(ok => setTimeout(() => { if (el._swap !== my) return ok(); el.innerHTML = html; el.classList.remove('swap-out'); el.classList.add('swap-in'); setTimeout(() => { if (el._swap === my) el.classList.remove('swap-in'); ok(); }, 320); }, 130));
  };
  C.check = (cls = '') => `<span class="tick ${cls}" aria-hidden="true"><svg viewBox="0 0 52 52" fill="none"><circle cx="26" cy="26" r="24"/><path d="M15.5 27.2l7.2 7 14-15.4"/></svg></span>`;

  /* ───── confetti: off-cuts of cloth and ends of thread ───── */
  let bc = null, bits = [], brun = false; const CLOTH = ['#D4AF37', '#F2CF72', '#8E1F2B', '#1F6B4E', '#22252A', '#2F3E8F', '#F1EAD6', '#D97A1F'];
  C.burst = (from, { count = 90, power = 1 } = {}) => {
    if (calm()) return; const r = from?.getBoundingClientRect ? from.getBoundingClientRect() : { left: innerWidth / 2 - 60, top: innerHeight * 0.6, width: 120, height: 10, right: innerWidth / 2 + 60 }; if (!r.width) return;
    if (!bc) { bc = document.createElement('canvas'); bc.className = 'ft-burst'; bc.setAttribute('aria-hidden', 'true'); document.body.appendChild(bc); }
    const dpr = Math.min(2, devicePixelRatio || 1); bc.width = innerWidth * dpr; bc.height = innerHeight * dpr; const x = bc.getContext('2d'); x.setTransform(dpr, 0, 0, dpr, 0, 0);
    for (let i = 0; i < count; i++) { const a = -Math.PI / 2 + (Math.random() - 0.5) * 1.9, v = (6 + Math.random() * 11) * power; bits.push({ x: r.left + r.width * (0.2 + Math.random() * 0.6), y: r.top + 2, vx: Math.cos(a) * v, vy: Math.sin(a) * v, r: Math.random() * 6.3, vr: (Math.random() - 0.5) * 0.4, w: 4 + Math.random() * 6, h: 3 + Math.random() * 5, c: CLOTH[(Math.random() * CLOTH.length) | 0], thread: Math.random() < 0.22, t: 0, life: 1, on: 0, L: r.left, R: r.left + r.width, T: r.top, p: Math.random() * 6 }); }
    if (brun) return; brun = true; let last = performance.now();
    const step = now => {
      const dt = Math.min(2.2, (now - last) / 16.7); last = now; x.clearRect(0, 0, innerWidth, innerHeight);
      for (let i = bits.length - 1; i >= 0; i--) {
        const b = bits[i]; b.t += dt;
        if (b.on) { b.on += dt; if (b.on > 46) b.life -= 0.05 * dt; }                                   // resting on the button for a moment
        else {
          const y0 = b.y; b.vy += 0.34 * dt; b.vx *= Math.pow(0.975, dt); b.vy *= Math.pow(0.985, dt); b.x += (b.vx + Math.sin(b.t * 0.13 + b.p) * 0.9) * dt; b.y += b.vy * dt; b.r += b.vr * dt;
          if (b.vy > 0 && y0 <= b.T && b.y >= b.T - 1 && b.x > b.L + 5 && b.x < b.R - 5) { b.y = b.T - 1; b.on = 1; b.r = (Math.random() - 0.5) * 0.3; }
          if (b.y > innerHeight * 0.9) b.life -= 0.04 * dt; if (b.t > 150) b.life -= 0.03 * dt;
        }
        if (b.life <= 0 || b.y > innerHeight + 20) { bits.splice(i, 1); continue; }
        x.save(); x.globalAlpha = Math.max(0, b.life); x.translate(b.x, b.y); x.rotate(b.r);
        if (b.thread) { x.strokeStyle = b.c; x.lineWidth = 1.5; x.lineCap = 'round'; x.beginPath(); x.moveTo(-b.w, 0); x.bezierCurveTo(-b.w / 2, -b.h * 1.6, b.w / 2, b.h * 1.6, b.w, 0); x.stroke(); }
        else { x.scale(1, b.on ? 0.5 : 0.35 + 0.65 * Math.abs(Math.sin(b.t * 0.16 + b.p))); x.fillStyle = b.c; x.fillRect(-b.w / 2, -b.h / 2, b.w, b.h); }
        x.restore();
      }
      if (bits.length) requestAnimationFrame(step); else { brun = false; x.clearRect(0, 0, innerWidth, innerHeight); bc.remove(); bc = null; }
    };
    requestAnimationFrame(step);
  };
  C.like = btn => {
    if (!btn || calm()) return; btn.classList.remove('liked-now'); void btn.offsetWidth; btn.classList.add('liked-now'); btn.querySelector('.sparks')?.remove();
    btn.insertAdjacentHTML('beforeend', `<span class="sparks" aria-hidden="true">${Array.from({ length: 12 }, (_, i) => { const a = i / 12 * Math.PI * 2 + Math.random() * 0.5, d = 16 + Math.random() * 20; return `<i style="--x:${(Math.cos(a) * d).toFixed(1)}px;--y:${(Math.sin(a) * d - 4).toFixed(1)}px;--s:${(3 + Math.random() * 4).toFixed(1)}px;--c:${['#C2264B', '#E8705E', '#D4AF37', '#F2C6CF'][i % 4]};--d:${(Math.random() * 90).toFixed(0)}ms"></i>`; }).join('')}</span>`);
    setTimeout(() => { btn.classList.remove('liked-now'); btn.querySelector('.sparks')?.remove(); }, 900);
  };

  /* ───── a menu that grows out of its button ───── */
  let openMenu = null;
  C.closeMenu = (focus = true) => { const m = openMenu; if (!m) return; openMenu = null; m.btn.setAttribute('aria-expanded', 'false'); m.el.classList.remove('on'); m.el.classList.add('off'); setTimeout(() => m.el.remove(), calm() ? 0 : 170); if (focus) m.btn.focus({ preventScroll: true }); };
  /** items: [{ label, icon, href | run, hint }] */
  C.menu = (btn, items) => {
    if (openMenu?.btn === btn) return C.closeMenu(); C.closeMenu(false);
    const el = document.createElement('div'); el.className = 'morph'; el.setAttribute('role', 'menu'); el.setAttribute('aria-label', btn.getAttribute('aria-label') || 'Menu');
    el.innerHTML = items.map((it, i) => `<${it.href ? `a href="${esc(it.href)}"` : 'button type="button"'} role="menuitem" tabindex="-1" data-i="${i}" style="--i:${i}">${it.icon || ''}<span>${esc(it.label)}</span></${it.href ? 'a' : 'button'}>`).join('');
    (btn.closest('dialog,.sheet') || document.body).appendChild(el);
    const r = btn.getBoundingClientRect(), w = Math.max(196, el.offsetWidth), h = el.offsetHeight, right = r.right - w > 10, up = r.bottom + h + 14 > innerHeight && r.top - h > 10, left = clamp(right ? r.right - w : r.left, 10, innerWidth - w - 10), top = up ? r.bottom - h : r.top;
    Object.assign(el.style, { left: left + 'px', top: clamp(top, 10, Math.max(10, innerHeight - h - 10)) + 'px', width: w + 'px' });
    const t = parseFloat(el.style.top), box = { t: r.top - t, l: r.left - left, r: left + w - r.right, b: t + h - r.bottom }; el.style.setProperty('--from', `inset(${Math.max(0, box.t)}px ${Math.max(0, box.r)}px ${Math.max(0, box.b)}px ${Math.max(0, box.l)}px round ${Math.min(r.width, r.height) / 2}px)`);
    btn.setAttribute('aria-expanded', 'true'); openMenu = { btn, el, at: performance.now() }; void el.offsetWidth; el.classList.add('on'); const its = [...el.children]; its[0]?.focus({ preventScroll: true });
    el.addEventListener('click', e => { const b = e.target.closest('[data-i]'); if (!b) return; const it = items[+b.dataset.i]; if (it.run) { C.closeMenu(); it.run(btn); } else C.closeMenu(false); });
    el.addEventListener('keydown', e => { const i = its.indexOf(document.activeElement); if (e.key === 'ArrowDown') { e.preventDefault(); its[(i + 1) % its.length].focus(); } else if (e.key === 'ArrowUp') { e.preventDefault(); its[(i - 1 + its.length) % its.length].focus(); } else if (e.key === 'Home') { e.preventDefault(); its[0].focus(); } else if (e.key === 'End') { e.preventDefault(); its[its.length - 1].focus(); } else if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); C.closeMenu(); } else if (e.key === 'Tab') C.closeMenu(); });
  };
  document.addEventListener('pointerdown', e => { if (openMenu && !openMenu.el.contains(e.target) && !openMenu.btn.contains(e.target)) C.closeMenu(false); }, true);
  addEventListener('scroll', e => openMenu && !openMenu.el.contains(e.target) && performance.now() - openMenu.at > 260 && C.closeMenu(false), { passive: true, capture: true });

  /* ───── a row of people, and a stack of pictures ───── */
  C.people = (list, more = 0, label = '') => `<div class="people"${label ? ` role="group" aria-label="${esc(label)}"` : ''}>${list.map(p => `<a class="pp" href="/designer?id=${encodeURIComponent(p.id)}"><span aria-hidden="true">${window.FTApp.avatar(p, 44)}</span><span class="sr">${esc(p.name)}</span></a>`).join('')}${more > 0 ? `<span class="pp rest">+${more}</span>` : ''}</div>`;
  const lift = (row, at) => [...row.children].forEach((c, i) => { const d = at < 0 ? 9 : Math.abs(i - at); c.style.setProperty('--lift', d === 0 ? '-9px' : d === 1 ? '-5px' : d === 2 ? '-2px' : '0px'); });
  document.addEventListener('pointerover', e => { const c = e.target.closest?.('.pp'); if (c) lift(c.parentNode, [...c.parentNode.children].indexOf(c)); });
  document.addEventListener('pointerout', e => { const row = e.target.closest?.('.people'); if (row && !row.contains(e.relatedTarget)) lift(row, -1); });
  document.addEventListener('focusin', e => { const c = e.target.closest?.('.pp'); if (c) lift(c.parentNode, [...c.parentNode.children].indexOf(c)); });
  C.fan = specs => `<span class="fan" data-n="${specs.length}" aria-hidden="true">${specs.slice(0, 3).map((s, i) => `<span class="fn" style="--k:${i - (Math.min(3, specs.length) - 1) / 2};--z:${i}">${window.FTApp.art(s, { crop: 'template' })}</span>`).join('')}</span>`;

  /* ───── the "+" that splits into choices ───── */
  const PLUS = [{ label: 'New design', href: '/studio?new=1', icon: svg('M4 20l1-4L16 5l3 3L8 19zM14 7l3 3') }, { label: 'Try something on', href: '/try-on', icon: svg('M12 3a3 3 0 1 1 0 6 3 3 0 0 1 0-6zM6 21v-6a6 6 0 0 1 12 0v6') }, { label: 'Hire a designer', href: '/designers', icon: svg('M8 12l3 3 5-6M12 3l8 3v6c0 5-3.500 8-8 9-4.500-1-8-4-8-9V6z') }];
  function plus() {
    if (!['home', 'discover', 'designers', 'designer', 'designs', 'orders'].includes(document.body.dataset.page)) return;
    document.body.insertAdjacentHTML('beforeend', `<svg width="0" height="0" style="position:absolute" aria-hidden="true"><filter id="ft-goo" color-interpolation-filters="sRGB"><feGaussianBlur in="SourceGraphic" stdDeviation="6" result="b"/><feColorMatrix in="b" values="1 0 0 0 0  0 1 0 0 0  0 0 1 0 0  0 0 0 22 -9" result="g"/><feBlend in="SourceGraphic" in2="g"/></filter></svg>
      <div class="plus" id="ftPlus"><div class="pl-goo" aria-hidden="true"><i class="pl-b main"></i>${PLUS.map((_, i) => `<i class="pl-b" style="--i:${i}"></i>`).join('')}</div>
      <div class="pl-items" id="ftPlusItems">${PLUS.map((p, i) => `<a href="${p.href}" class="pl-i" style="--i:${i}" tabindex="-1">${p.icon}<span>${p.label}</span></a>`).join('')}</div>
      <button type="button" class="pl-btn" aria-expanded="false" aria-controls="ftPlusItems" aria-label="Create"><svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M12 5v14M5 12h14" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg></button></div>`);
    const p = $('#ftPlus'), b = $('.pl-btn', p), set = (on, focus) => { p.classList.toggle('open', on); b.setAttribute('aria-expanded', on); b.setAttribute('aria-label', on ? 'Close' : 'Create'); $$('.pl-i', p).forEach(a => (a.tabIndex = on ? 0 : -1)); if (!on && focus) b.focus(); };
    b.addEventListener('click', () => set(!p.classList.contains('open')));
    document.addEventListener('pointerdown', e => { if (p.classList.contains('open') && !p.contains(e.target)) set(false); }); p.addEventListener('keydown', e => { if (e.key === 'Escape' && p.classList.contains('open')) { e.stopPropagation(); set(false, true); } });
    const home = document.body.dataset.page === 'home', foot = $('.foot'); let q = 0; const show = () => { q = 0; const f = foot ? foot.getBoundingClientRect().top < innerHeight - 40 : false, on = (!home || scrollY > innerHeight * 2.6) && !f; p.classList.toggle('show', on); if (!on && p.classList.contains('open')) set(false); };
    addEventListener('scroll', () => (q ||= requestAnimationFrame(show)), { passive: true }); show(); if ('ResizeObserver' in window) new ResizeObserver(() => (q ||= requestAnimationFrame(show))).observe(document.body); document.body.classList.add('has-plus');
  }

  /* ───── a search box whose words dissolve when it is cleared ───── */
  function clearable(input) {
    if (input._clr) return; input._clr = 1; const box = document.createElement('span'); box.className = 'clr'; input.before(box); box.appendChild(input);
    box.insertAdjacentHTML('beforeend', `<button type="button" class="clr-x" aria-label="Clear" tabindex="-1"><svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M7 7l10 10M17 7L7 17" stroke="currentColor" stroke-width="2.200" stroke-linecap="round"/></svg></button>`);
    const x = $('.clr-x', box), sync = () => { const on = !!input.value; box.classList.toggle('has', on); x.tabIndex = on ? 0 : -1; };
    input.addEventListener('input', sync); sync(); new MutationObserver(sync).observe(input, { attributes: true, attributeFilter: ['value'] });
    x.addEventListener('click', () => {
      const words = input.value.trim().split(/\s+/).filter(Boolean), st = getComputedStyle(input);
      if (!calm() && words.length) { const g = document.createElement('span'); g.className = 'clr-w'; g.setAttribute('aria-hidden', 'true'); g.style.cssText = `padding-left:${st.paddingLeft};font-size:${st.fontSize};font-weight:${st.fontWeight}`; g.innerHTML = words.map((w, i) => `<span style="--i:${words.length - 1 - i}" data-w="${esc(w)}">${esc(w)}</span>`).join(' '); box.appendChild(g); setTimeout(() => g.remove(), 640 + words.length * 50); }
      input.value = ''; input.dispatchEvent(new Event('input', { bubbles: true })); sync(); input.focus();
    });
  }

  /* ───── a row of cards bent round, like cloth on a roll ───── */
  function bend(strip) {
    if (!strip || strip._bend) return; strip._bend = 1; let q = 0; const lay = () => { q = 0; if (calm()) return; const r = strip.getBoundingClientRect(), mid = r.left + r.width / 2; for (const c of strip.children) { const b = c.offsetLeft - strip.scrollLeft + r.left - strip.offsetLeft + c.offsetWidth / 2, u = clamp((b - mid) / (r.width / 2), -1.6, 1.6); c.style.setProperty('--bend', `${(-u * 11).toFixed(2)}deg`); const dip = Math.pow(Math.abs(u), 1.7) * 44; c.style.setProperty('--dip', `${(-dip).toFixed(1)}px`); c.style.setProperty('--out', `${((b - mid) * dip / 1900).toFixed(1)}px`); } }, ask = () => (q ||= requestAnimationFrame(lay));
    strip.classList.add('bent'); strip.addEventListener('scroll', ask, { passive: true }); new ResizeObserver(ask).observe(strip); new MutationObserver(ask).observe(strip, { childList: true }); ask();
  }
  C.bend = bend;

  /* ───── at the foot of the page: people in our clothes, cut as an engraving, walking over the hills ───── */
  const WALK = /*walk*/[['owambe', 154, 278], ['market', 126, 261], ['indigo', 126, 260], ['studio', 126, 269], ['weekend', 143, 279], ['off-duty', 144, 280]]/*walk*/;                    // pictures in assets/media/foot, made by tools/render/engrave.py: 8 steps side by side; width and height of one
  function hills() {
    const W = 1600, H = 340, f = v => v.toFixed(1), line = (d, w, o = 1) => `<path d="${d}" fill="none" stroke="currentColor" stroke-width="${w}" opacity="${o}" stroke-linecap="round" vector-effect="non-scaling-stroke"/>`;
    const far = x => 186 - 46 * Math.exp(-(((x - 330) / 210) ** 2)) - 64 * Math.exp(-(((x - 1180) / 260) ** 2)) - 22 * Math.exp(-(((x - 780) / 160) ** 2)) + 5 * Math.sin(x / 47), near = x => 262 - 26 * Math.exp(-(((x - 640) / 330) ** 2)) - 30 * Math.exp(-(((x - 1500) / 260) ** 2)) + 4 * Math.sin(x / 90);
    let o = ''; const curve = (g, x0, x1, dy = 0, st = 14) => { let d = ''; for (let x = x0; x <= x1; x += st) d += `${d ? 'L' : 'M'}${f(x)} ${f(g(x) + dy(x))}`; return d; };
    /* the sun: whole above, ruled away towards the horizon */
    const sx = 1180, sy = 104, r = 58; o += `<circle cx="${sx}" cy="${sy}" r="${r}" fill="none" stroke="currentColor" stroke-width="1.4" vector-effect="non-scaling-stroke"/>`; for (let y = -r + 5; y < r; y += 5.2) { const h = Math.sqrt(r * r - y * y) - 2, t = (y + r) / (2 * r); if (h > 3) o += line(`M${f(sx - h)} ${f(sy + y)}H${f(sx + h)}`, f(0.4 + 1.5 * t), 0.9); }
    for (let i = 0; i < 40; i++) { const a = i / 40 * Math.PI * 2; if (Math.sin(a) > 0.5) continue; const l = i % 2 ? 16 : 28; o += line(`M${f(sx + Math.cos(a) * (r + 10))} ${f(sy + Math.sin(a) * (r + 10))}L${f(sx + Math.cos(a) * (r + 10 + l))} ${f(sy + Math.sin(a) * (r + 10 + l))}`, 0.9, 0.75); }
    /* hills: an edge, and lines under it that follow the slope and grow apart */
    o += `<path d="${curve(far, 0, W, () => 0)}V${H}H0Z" fill="var(--paper,#F3ECDC)"/>` + line(curve(far, 0, W, () => 0), 1.5); for (let k = 1; k < 13; k++) for (let x = -((k * 53) % 90); x < W; x += 118 + (k * 37) % 60) { const len = 60 + ((x * 7 + k * 91) % 70 + 70) % 70; o += line(curve(far, Math.max(0, x), Math.min(W, x + len), t => k * (5.2 + k * 0.28) + 2 * Math.sin(t / 60 + k)), f(1.15 - k * 0.055), 0.8); }
    o += `<path d="${curve(near, 0, W, () => 0)}V${H}H0Z" fill="var(--paper,#F3ECDC)"/>` + line(curve(near, 0, W, () => 0), 1.8); for (let k = 1; k < 12; k++) for (let x = -((k * 71) % 120); x < W; x += 96 + (k * 29) % 70) { const len = 46 + ((x * 5 + k * 61) % 90 + 90) % 90; o += line(curve(near, Math.max(0, x), Math.min(W, x + len), t => k * 7 + 1.6 * Math.sin(t / 34 + k * 2)), f(1.5 - k * 0.05), 0.85); }
    for (let i = 0; i < 90; i++) { const x = (i * 97 + 31) % W, y = near(x) + 8 + (i * 53) % 60; o += line(`M${f(x)} ${f(y)}l-2 -7M${f(x + 3)} ${f(y)}l1 -9M${f(x + 6)} ${f(y)}l4 -6`, 1, 0.9); }
    for (const [x, y, k] of [[300, 62, 1], [352, 46, 0.7], [396, 74, 0.8], [760, 40, 0.6]]) o += line(`M${x} ${y}q${8 * k} ${-9 * k} ${15 * k} 0q${8 * k} ${-9 * k} ${16 * k} ${1.5 * k}`, 1.3);
    return `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMax slice" aria-hidden="true">${o}</svg>`;
  }
  function procession() {
    const box = $('.foot.engraved .ft-scene'); if (!box || !window.FT?.onView) return;
    FT.onView(box, () => {
      const n = 12, one = () => Array.from({ length: n }, (_, i) => { const [k, w, h] = WALK[(i * 5 + (i > 5 ? 2 : 0)) % WALK.length]; return `<i style="--s:url(/assets/media/foot/${k}.webp);--ar:${w}/${h};--h:${(0.92 + ((i * 37) % 13) / 100).toFixed(2)};--g:${(0.2 + ((i * 53) % 30) / 100).toFixed(2)};--dl:-${((i * 0.47) % 1.65).toFixed(2)}s"></i>`; }).join('');
      box.innerHTML = `<div class="eg">${hills()}<div class="eg-w">${one()}${one()}</div></div>`; const eg = box.firstChild; if ('IntersectionObserver' in window) new IntersectionObserver(es => es.forEach(e => eg.classList.toggle('off', !e.isIntersecting))).observe(eg);
    }, 0.01);
  }

  /* ───── one observer for everything drawn later ───── */
  const ARROW = 'M5 12h14M13 6l6 6-6 6';
  const dress = root => {
    if (root.nodeType !== 1) return; seeNums(root); const all = (s, f) => { if (root.matches(s)) f(root); root.querySelectorAll(s).forEach(f); };
    all(`.textlink svg path,.btn svg path`, p => { if (p.getAttribute('d') !== ARROW) return; const s = p.closest('svg'); s.classList.add('arw'); p.setAttribute('d', 'M4 12h15'); p.setAttribute('class', 'a-l'); const h = p.cloneNode(); h.setAttribute('d', 'M13 6l6 6-6 6'); h.setAttribute('class', 'a-h'); p.after(h); });
    all('input[type="search"],input[data-clear]', clearable);
  };
  const boot = () => {
    dress(document.body); plus(); procession(); $$('.strip').forEach(bend);
    new MutationObserver(ms => { for (const m of ms) for (const n of m.addedNodes) if (n.nodeType === 1) dress(n); }).observe(document.body, { childList: true, subtree: true });
    /* pictures come into focus as they arrive */
    document.addEventListener('load', e => { const im = e.target; if (im.tagName === 'IMG' && im.closest?.('.lk') && !calm() && performance.now() - (im._at || 0) > 0) im.classList.add('got'); }, true);
    /* a field that is wrong shakes, less each time, and shakes again if it is still wrong */
    document.addEventListener('submit', e => { const f = e.target; setTimeout(() => $$('.field.bad', f).forEach(x => { x.classList.remove('shake'); void x.offsetWidth; x.classList.add('shake'); }), 0); }, true);
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot, { once: true }); else boot();
})();
