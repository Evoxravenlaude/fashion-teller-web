/**
 * What the rail and the walk share: pieces that hang and swing like cloth, the paper bag with its rope handles, and
 * the run that takes a piece off its hanger and drops it in the bag. Everything is drawn on one canvas per section
 * from pictures rendered out of real patterns (tools/render), so nothing here needs WebGL.
 */
(() => {
  const M = window.FT_RAIL, DIR = '/assets/media/rail/', TAU = Math.PI * 2;
  const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v)), lerp = (a, b, t) => a + (b - a) * t;
  const ease = { io: t => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2), out: t => 1 - Math.pow(1 - t, 3), in: t => t * t * t, in2: t => t * t };
  const cache = new Map();
  /** A picture, decoded before it is first drawn. Returns an <img>; .ok says when it can be used. */
  const img = name => {
    let i = cache.get(name); if (i) return i;
    i = new Image(); i.decoding = 'async'; i.ready = new Promise(r => { i.onload = () => (i.decode ? i.decode().catch(() => {}) : Promise.resolve()).then(() => { i.ok = true; r(true); }); i.onerror = () => r(false); });
    i.src = `${DIR}${name}.webp${M.v ? '?v=' + M.v : ''}`; cache.set(name, i); return i;
  };
  const drop = name => cache.delete(name);
  /** A small blurred dark copy: drawn large it is a soft shadow, without canvas filters (Safari has none). */
  const shades = new WeakMap();
  const shade = (im, w, h) => {
    let c = shades.get(im); if (c) return c;
    const s = 22 / Math.max(w, h) * 2.2; c = document.createElement('canvas'); c.width = Math.max(4, Math.round(w * s)) + 4; c.height = Math.max(4, Math.round(h * s)) + 4;
    const x = c.getContext('2d'); x.imageSmoothingQuality = 'high'; x.drawImage(im, 0, 0, w, h, 2, 2, c.width - 4, c.height - 4); x.globalCompositeOperation = 'source-in'; x.fillStyle = '#1b2333'; x.fillRect(0, 0, c.width, c.height); shades.set(im, c); return c;
  };

  /* ───────── a hanging piece: a pendulum for the hanger, and the cloth following it a moment later ───────── */
  class Swing {
    constructor() { this.a = 0; this.w = 0; this.b = 0; this.bw = 0; this.t = Math.random() * 9; }
    push(v) { this.w += v; }
    /** ax: how hard the hook is being moved sideways (px/s²). len: length of the piece (px). */
    step(dt, ax, len) {
      const L = Math.max(90, len * 0.72); this.t += dt;
      this.w += (-(1500 / L) * Math.sin(this.a) - this.w * 2.7 - (ax / L) * 0.42) * dt; this.w = clamp(this.w, -4, 4); this.a = clamp(this.a + this.w * dt, -0.55, 0.55);
      this.bw += ((this.a - this.b) * 62 - this.bw * 6.4) * dt; this.b += this.bw * dt;
    }
    get live() { return Math.abs(this.w) + Math.abs(this.a) + Math.abs(this.bw) + Math.abs(this.b - this.a) > 0.0035; }
    rest() { this.a = this.w = this.b = this.bw = 0; }
  }

  /**
   * Draw a piece hanging from (x, y). m: its entry in FT_RAIL (w, h, hx, hy in picture pixels). k: screen px per picture px.
   * o: {a: angle, b: how far the hem trails, alpha, frame, squeeze, src: the picture, cols, wave}
   */
  function piece(c, im, m, x, y, k, o = {}) {
    if (!im || !im.ok) return; const { a = 0, alpha = 1, frame = 0, cols = 1, squeeze = 1, wave = 0 } = o, lag = (o.b ?? a) - a;
    const sx = (frame % cols) * m.w, sy = Math.floor(frame / cols) * m.h; c.save(); c.globalAlpha *= alpha; c.translate(x, y); c.rotate(-a); c.scale(k * squeeze, k);
    const bend = lag * m.h * 0.9;
    if (Math.abs(bend) * k < 0.6 && !wave) c.drawImage(im, sx, sy, m.w, m.h, -m.hx, -m.hy, m.w, m.h);
    else {
      /* thin slices, each sheared to the slope of the curve: the cloth bends, the hanger does not */
      const top = Math.min(m.h * 0.12, 70), n = Math.max(10, Math.min(44, Math.round((m.h * k) / 9))), H = m.h - top, f = t => bend * t * t + wave * Math.sin(t * 5.2 + (o.phase || 0)) * t * 16; c.drawImage(im, sx, sy, m.w, top + 0.5, -m.hx, -m.hy, m.w, top + 0.5);
      for (let i = 0; i < n; i++) { const t0 = i / n, t1 = (i + 1) / n, y0 = top + H * t0, dh = H / n, d0 = f(t0), d1 = f(t1), over = Math.min(1.2 / k, m.h - y0 - dh); c.save(); c.transform(1, 0, (d1 - d0) / dh, 1, d0, y0 - m.hy); c.drawImage(im, sx, sy + y0, m.w, dh + Math.max(0, over), -m.hx, 0, m.w, dh + Math.max(0, over)); c.restore(); }
    }
    c.restore();
  }
  /** its shadow on the wall behind, down and to the right */
  function cast(c, im, m, x, y, k, o = {}) {
    if (!im || !im.ok) return; const s = shade(im, m.w, m.h), pad = 2 / (s.width - 4) * m.w; c.save(); c.globalAlpha *= (o.alpha ?? 1) * (o.dark ?? 0.2); c.translate(x + (o.dx ?? 11), y + (o.dy ?? 13)); c.rotate(-(o.a || 0)); c.transform(1, 0, ((o.b ?? o.a ?? 0) - (o.a || 0)) * 0.5, 1, 0, 0); c.scale(k, k); c.imageSmoothingQuality = 'high'; c.drawImage(s, -m.hx - pad, -m.hy - pad, m.w + pad * 2, m.h + pad * 2); c.restore();
  }

  /* ───────── the paper bag ───────── */
  class Bag {
    constructor() { this.w = 260; this.x = 0; this.up = 0; this.sq = 0; this.sv = 0; this.r = [{ x: 0, v: 0, h: 0, hv: 0 }, { x: 0, v: 0, h: 0, hv: 0 }]; this.back = img('bag-back'); this.front = img('bag-front'); this.plus = null; this.on = false; }
    get h() { return this.w * (M.bag.h / M.bag.w); }
    /** screen position of a point given in the bag picture (0..1) */
    at(p) { const w = this.w * (1 + this.sq * 0.05), h = this.h * (1 - this.sq * 0.07); return [this.x + (p[0] - 0.5) * w, this.base - (1 - p[1]) * h + this.h * 0.10]; }
    get base() { return this.floor + (1 - this.up) * (this.h * 1.25); }
    get mouth() { const a = this.at(M.bag.mouthF[0]), b = this.at(M.bag.mouthF[2]), q = this.at(M.bag.mouthB[0]); return { l: a[0], r: b[0], y: a[1], yb: q[1], w: b[0] - a[0] }; }
    kick(v) { this.sv += v; this.r.forEach((o, i) => { o.v += v * (i ? 26 : -20); o.hv -= v * 16; }); }
    step(dt, vy = 0) {
      this.sv += (-this.sq * 260 - this.sv * 13) * dt; this.sq = clamp(this.sq + this.sv * dt, -1.2, 1.2);
      this.r.forEach((o, i) => { o.v += (-o.x * (150 + i * 40) - o.v * 5.2) * dt; o.x += o.v * dt; o.hv += (-o.h * 210 - o.hv * 6 - vy * 0.09) * dt; o.h += o.hv * dt; o.h = clamp(o.h, -46, 40); });
    }
    rope(c, eyes, o, s) {
      const [x0, y0] = this.at(eyes[0]), [x1, y1] = this.at(eyes[1]), up = this.w * 0.30 + o.h, mx = (x0 + x1) / 2 + o.x + s * this.w * 0.02, my = Math.min(y0, y1) - up, q = (x1 - x0) * 0.10, t = Math.max(2.2, this.w * 0.017);
      const p = new Path2D(); p.moveTo(x0, y0); p.bezierCurveTo(x0 - q + o.x * 0.2, y0 - up * 0.62, mx - (x1 - x0) * 0.42, my, mx, my + up * 0.01); p.bezierCurveTo(mx + (x1 - x0) * 0.42, my, x1 + q + o.x * 0.2, y1 - up * 0.62, x1, y1);
      c.lineCap = 'round'; c.strokeStyle = 'rgba(20,26,40,.16)'; c.lineWidth = t * 1.5; c.save(); c.translate(t * 0.9, t * 0.9); c.stroke(p); c.restore();
      c.strokeStyle = '#1C1E22'; c.lineWidth = t; c.stroke(p); c.lineCap = 'butt'; c.strokeStyle = 'rgba(255,255,255,.20)'; c.lineWidth = t * 0.42; c.setLineDash([t * 0.55, t * 0.75]); c.stroke(p); c.setLineDash([]);
    }
    layer(c, im, ox = 0) { if (!im.ok) return; const w = this.w * (1 + this.sq * 0.05), h = this.h * (1 - this.sq * 0.07); c.drawImage(im, this.x - w / 2 + ox, this.base - h + this.h * 0.10, w, h); }
    drawBack(c) {
      if (!this.on) return; const g = c.createRadialGradient(this.x, 0, 4, this.x, 0, this.w * 0.62); g.addColorStop(0, 'rgba(24,32,52,.34)'); g.addColorStop(1, 'rgba(24,32,52,0)'); c.save(); c.globalAlpha *= clamp(this.up * 1.4 - 0.4); c.translate(0, this.base + this.h * 0.012); c.scale(1, 0.09); c.fillStyle = g; c.fillRect(this.x - this.w, -this.w, this.w * 2, this.w * 2); c.restore();
      this.layer(c, this.back); this.rope(c, M.bag.eyeB, this.r[0], -1);
    }
    drawFront(c) { if (!this.on) return; this.layer(c, this.front); this.rope(c, M.bag.eyeF, this.r[1], 1); if (this.plus) { const t = this.plus.t; c.save(); c.globalAlpha *= clamp(4 * t) * clamp(3 * (1 - t)); c.fillStyle = '#6B5415'; c.font = `600 ${Math.round(this.w * 0.12)}px Jost, sans-serif`; c.textAlign = 'center'; c.fillText('+' + this.plus.n, this.x + this.w * 0.56, this.mouth.y - this.w * 0.06 - ease.out(t) * 46); c.restore(); } }
  }

  /* ───────── one section with its own canvas and clock ───────── */
  class Stage {
    constructor(root, draw, step) {
      this.root = root; this.cv = root.querySelector('canvas'); this.c = this.cv.getContext('2d'); this.draw = draw; this.stepFn = step; this.tweens = new Set(); this.seen = false; this.running = false; this.last = 0; this.bag = M.bag ? new Bag() : null; this.flies = [];
      const loop = ts => {
        if (!this.running) return; if (!this.seen || document.hidden) { this.running = false; return; }
        const dt = clamp((ts - this.last) / 1000, 0.001, 0.034); this.last = ts; this.tick(dt, ts);
        if (this.alive || this.tweens.size || this.flies.length || (this.bag && this.bag.on)) requestAnimationFrame(loop); else this.running = false;
      };
      this.wake = () => { if (this.running || !this.seen || document.hidden) return; this.running = true; this.last = performance.now(); requestAnimationFrame(loop); };
      new IntersectionObserver(([e]) => { this.seen = e.isIntersecting; if (this.seen) this.wake(); }, { rootMargin: '80px' }).observe(root);
      document.addEventListener('visibilitychange', () => this.wake());
      this.size(); new ResizeObserver(() => { this.size(); this.onsize?.(); this.paint(); this.wake(); }).observe(root);
      if (window.FT?.reduced) this.still = true;
    }
    size() { const z = parseFloat(getComputedStyle(document.body).zoom) || 1, R = window.FT_RENDER || {}, cap = R.quality === 'lite' ? 1.25 : R.quality === 'balanced' ? 1.6 : 2; this.W = this.root.clientWidth; this.H = this.root.clientHeight; let d = Math.min(cap, (window.devicePixelRatio || 1) * z); d = Math.min(d, Math.sqrt(9e6 / Math.max(1, this.W * this.H))); this.d = d; this.cv.width = Math.round(this.W * d); this.cv.height = Math.round(this.H * d); }
    tick(dt, ts) { for (const t of [...this.tweens]) t(ts); this.alive = this.stepFn(dt, ts); if (this.bag && this.bag.on) this.bag.step(dt, this.bag.vy || 0); this.paint(); }
    paint() { const c = this.c; c.setTransform(this.d, 0, 0, this.d, 0, 0); c.clearRect(0, 0, this.W, this.H); c.imageSmoothingEnabled = true; c.imageSmoothingQuality = 'high'; this.draw(c); }
    /** run fn(0..1) over ms, on this stage's clock */
    tween(ms, fn, e = ease.io) { return new Promise(res => { if (this.still || !this.seen) { fn(1); this.paint(); return res(); } let t0 = 0; const t = ts => { t0 = t0 || ts; const p = clamp((ts - t0) / ms); fn(e(p)); if (p >= 1) { this.tweens.delete(t); res(); } }; this.tweens.add(t); this.wake(); }); }
    wait(ms) { return this.tween(ms, () => {}); }

    /**
     * The bag comes up, every item in turn leaves its hanger and goes in, the bag goes away again.
     * items: [{id, from(): {x, y, k, a}, off(), back()}]  off: the hanger is now empty; back: the piece is on it again.
     */
    async pack(items, { x, w, floor, onIn }) {
      const B = this.bag; if (!B || this.still) { items.forEach((it, i) => onIn?.(it, i)); return; }
      const shots = items.map(it => img(it.id + '-bare')); await Promise.race([Promise.all([B.back.ready, B.front.ready, ...shots.map(s => s.ready)]), new Promise(r => setTimeout(r, 1500))]);
      while (this.packing) await this.packing; let done; this.packing = new Promise(r => (done = r)); this.root.classList.add('packing');
      Object.assign(B, { x, w, floor, up: 0, on: true, sq: 0, sv: 0, plus: null });
      let last = 0; const rise = this.tween(620, t => { B.up = t; B.vy = (t - last) * 9000; last = t; }, t => { const s = 1.35; const q = t - 1; return 1 + (s + 1) * q * q * q + s * q * q; });
      await this.wait(260); let n = 0;
      const one = async (it, i) => {
        const im = shots[i], m = M.pieces[it.id]; if (!im.ok) { onIn?.(it, i); return; }
        const s = it.from(), box = m.box, f = { im, m, x: s.x, y: s.y, k: s.k, a: s.a || 0, b: s.a || 0, squeeze: 1, wave: 0, phase: 0, clip: false }; it.off?.(); this.flies.push(f);
        const midX = (box[0] + box[2]) / 2 - m.hx, side = i % 2 ? -1 : 1, y0 = f.y, k0 = f.k;
        await this.tween(240, t => { f.y = y0 - 16 * t; f.a = f.b = (s.a || 0) + side * 0.10 * t; }, ease.out);
        const bw = (box[2] - box[0]), bh = box[3] - box[1], k1 = Math.min((B.mouth.w * 1.02) / bw, (this.H * 0.44) / bh, k0 * 1.1), sq = clamp((B.mouth.w * 0.74) / (bw * k1), 0.45, 1);
        /* where the hook would be for the hem to sit just above the mouth */
        const top = () => ({ x: B.x - midX * k1 * sq, y: B.mouth.yb - (box[3] - m.hy) * k1 - 14 }), y1 = f.y, x1 = f.x, a1 = f.a;
        await this.tween(520, t => { const q = top(); f.x = lerp(x1, q.x, t); f.y = lerp(y1, q.y, t) - Math.sin(t * Math.PI) * 36; f.k = lerp(k0, k1, t); f.squeeze = lerp(1, sq, t); f.a = lerp(a1, side * -0.05, t); f.b = f.a + Math.sin(t * Math.PI) * 0.16 * Math.sign(x1 - q.x || 1); f.wave = t * 0.8; f.phase = t * 7; });
        f.clip = true; const y2 = f.y, in1 = bh * k1 * 0.86 + 10; let kicked = false;
        await this.tween(400, t => { f.y = y2 + in1 * t; f.phase += 0.16; f.a = side * -0.05 + side * 0.09 * t; f.b = f.a; f.squeeze = lerp(sq, sq * 0.9, t); if (t > 0.82 && !kicked) { kicked = true; B.kick(9); } }, ease.in2);
        n++; onIn?.(it, i); B.plus = { n, t: 0 }; this.tween(900, t => { if (B.plus) B.plus.t = t; }, t => t).then(() => { if (B.plus && B.plus.t >= 1) B.plus = null; });
        await this.wait(items.length > 1 ? 120 : 380); const y3 = f.y; await this.tween(260, t => { f.y = y3 + bh * k1 * 0.24 * t; f.alpha = 1 - clamp((t - 0.7) / 0.3); }, ease.in2); this.flies.splice(this.flies.indexOf(f), 1);
      };
      const all = []; for (let i = 0; i < items.length; i++) { all.push(one(items[i], i)); if (i < items.length - 1) await this.wait(430); }
      await Promise.all(all); await rise; last = 1; const out = this.tween(430, t => { B.up = 1 - t; B.vy = 0; }, ease.in); await this.wait(180); items.forEach((it, i) => setTimeout(() => it.back?.(), i * 90)); await out; B.on = false; this.packing = null; this.root.classList.remove('packing'); done(); this.wake();
    }
    /** the bag and whatever is on its way into it; call last in draw() */
    drawPack(c) {
      const B = this.bag; if (!B || (!B.on && !this.flies.length)) return; B.drawBack(c);
      for (const f of this.flies) { c.save(); if (f.clip) { const m = B.mouth; c.beginPath(); c.rect(m.l + 2, -2000, m.w - 4, 2000 + B.base + B.h * 0.02); c.clip(); } else cast(c, f.im, f.m, f.x, f.y, f.k, { a: f.a, dark: 0.16, dx: 18, dy: 24 }); piece(c, f.im, f.m, f.x, f.y, f.k, f); c.restore(); }
      B.drawFront(c);
    }
  }
  window.FTHang = { M, img, drop, Swing, Stage, Bag, piece, cast, shade, clamp, lerp, ease, TAU, PPM: M ? M.ppm : 620 };
})();
