/**
 * Fashion Teller 3D viewer.
 *
 * Builds the garment on a mannequin in real 3D (WebGL, three.js) from the same measured parts the flat
 * illustration uses (FTEngine.build3d), so the two always match:
 *   - body, trousers and draped panels are lofted from their outlines around the mannequin, with ease and drape folds
 *   - sleeves are tubes on the arm
 *   - the cloth is a seamless tile of the colour + pattern, wrapped around each part, with a woven bump per fabric
 *     and a sheen for silk and velvet
 *   - seams, collars, buttons, pockets, embroidery and the hand sketch are projected on from the front and back
 *   - necklines and openings are cut out, so you see into the garment
 *
 *   const v = await FT3D.mount(element, { spin: true });
 *   v.setSpec(spec)   v.face('front'|'back')   v.spin(true|false)   v.setTone(i)   v.snapshot()   v.dispose()
 *
 * three.js is loaded on demand (assets/vendor/three.r187.ft.min.js). FT3D.supported() is false where WebGL is missing;
 * callers fall back to the flat front/back views.
 */
(() => {
  const E = window.FTEngine, { W, H, CX, B, ARM } = E.FRAME;
  const S = 0.01, FLOOR = B.floor;                    // frame px -> world units; y up from the floor
  const X = fx => (fx - CX) * S, Y = fy => (FLOOR - fy) * S;
  const SIN = Math.sin(ARM.a), COS = Math.cos(ARM.a);
  const lerp = (a, b, t) => a + (b - a) * t, clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v)), smooth = t => { t = clamp(t, 0, 1); return t * t * (3 - 2 * t); };
  const TONES = [['Bronze', '#8A573B'], ['Espresso', '#553424'], ['Honey', '#BE8A62'], ['Ivory', '#E2BB9C'], ['Umber', '#6E442F']];          // skin

  let THREE = null, loading = null;
  const script = src => new Promise((res, rej) => { const s = document.createElement('script'); s.src = src; s.onload = res; s.onerror = () => rej(new Error('could not load ' + src)); document.head.appendChild(s); });
  const load = () => loading || (loading = Promise.all([import('/assets/vendor/three.r187.ft.min.js'), window.FTDrape ? null : script('/assets/js/drape.js').catch(() => {})]).then(([m]) => (THREE = m)));
  const supported = () => { try { const c = document.createElement('canvas'); return !!(window.WebGLRenderingContext && (c.getContext('webgl2') || c.getContext('webgl'))); } catch { return false; } };

  /* The garments are cut on a standard block (BASE). Two mannequins wear them: a woman's form and a man's. A garment keeps
     its ease on either one: where a form is narrower or fuller than the block, the cloth moves in or out with it.
     torso rows: y, half-width, half-depth, depth offset (+ is forward).  leg rows: y, centre offset, half-width, half-depth, depth offset */
  const BASE = [[194, 30, 32, 0], [224, 32, 34, 0], [244, 50, 38, 0], [260, 92, 43, 0], [276, 108, 50, 0], [300, 110, 57, 0], [356, 98, 66, 0], [430, 86, 60, 0], [505, 76, 54, 0], [560, 88, 60, 0], [615, 98, 66, 0], [664, 96, 62, 0]];
  const BODY = {
    man: { torso: [[194, 32, 34, 0], [224, 34, 36, 0], [244, 54, 40, 0], [260, 97, 45, 0], [276, 113, 52, 0], [300, 115, 59, 1], [356, 104, 68, 2], [430, 91, 62, 1], [505, 82, 57, 0], [560, 88, 60, 0], [615, 96, 64, 0], [664, 94, 61, 0]],
      leg: [[630, 52, 45, 49, 0], [700, 52, 42, 45, 0], [800, 51, 36, 38, 0], [B.knee, 50, 31, 33, 2], [930, 50, 33, 35, -3], [1020, 50, 24, 26, -4], [B.ankle, 50, 19, 21, -2], [1100, 50, 20, 23, 0]], arm: 1.05, jx: 1, head: [0.445, 0.6, 0.5], foot: 1 },
    woman: { torso: [[194, 26, 28, 0], [224, 27, 29, 0], [244, 43, 33, 0], [260, 85, 39, 0], [276, 100, 46, 1], [300, 101, 53, 4], [338, 96, 60, 9], [372, 91, 58, 8], [430, 78, 51, 2], [505, 67, 47, 0], [560, 86, 58, -1], [615, 102, 66, -2], [664, 99, 62, -1]],
      leg: [[630, 52, 47, 50, 0], [700, 52, 43, 46, 0], [800, 51, 35, 37, 0], [B.knee, 50, 29, 31, 2], [930, 50, 30, 32, -3], [1020, 50, 22, 24, -4], [B.ankle, 50, 17, 19, -2], [1100, 50, 18, 21, 0]], arm: 0.88, jx: -6, head: [0.41, 0.585, 0.48], foot: 0.9 },
  };
  const rowAt = (T, y) => { if (y <= T[0][0]) return T[0]; for (let i = 1; i < T.length; i++) if (y <= T[i][0]) { const a = T[i - 1], b = T[i], t = smooth((y - a[0]) / (b[0] - a[0])); return a.map((v, k) => (k ? lerp(v, b[k], t) : y)); } return T[T.length - 1]; };
  let cur = BODY.man;                                  // the form being built on; set (synchronously) around each build
  let hung = false, live = false;                                    // the part being built will be hung as cloth: its folds and their shading come from that
  const manAt = y => rowAt(cur.torso, y), baseAt = y => rowAt(BASE, y);
  /* below the hip the trunk narrows away between the legs, which carry on from there */
  const trunkK = y => (y <= 636 ? 1 : y <= B.crotch ? lerp(1, 0.42, smooth((y - 636) / (B.crotch - 636))) : lerp(0.42, 0.08, clamp((y - B.crotch) / 10, 0, 1)));
  const legAt = y => { const L = cur.leg; if (y <= L[0][0]) return L[0]; for (let i = 1; i < L.length; i++) if (y <= L[i][0]) { const a = L[i - 1], b = L[i], t = (y - a[0]) / (b[0] - a[0]); return a.map((v, k) => lerp(v, b[k], t)); } return L[L.length - 1]; };
  /* how far a body-hugging row moves in or out on this form, and how far forward its centre sits */
  const formDx = y => (y >= 244 && y <= 700 ? manAt(Math.min(y, B.crotch))[1] - baseAt(Math.min(y, B.crotch))[1] : 0) * (1 - smooth((y - 640) / 60)), formZ = y => (y <= 700 ? manAt(Math.min(y, B.crotch))[3] * (1 - smooth((y - 600) / 100)) : 0);
  const armX = y => ARM.jx + (y - ARM.jy) * Math.tan(ARM.a);           // arm centre line, as an offset from the middle
  const armR = y => { const t = (y - ARM.jy) / COS; return [(t > ARM.len ? 21 : lerp(31, 18, clamp(t / ARM.len, 0, 1))) * cur.arm, smooth((t + 40) / 40) * (1 - smooth((t - ARM.len - 70) / 50))]; }; // radius, how much of the arm is there

  /* ───────── textures ───────── */
  const rasterize = (svg, w, h) => new Promise((res, rej) => {
    const img = new Image(); img.decoding = 'async';
    img.onload = () => { const c = document.createElement('canvas'); c.width = w; c.height = h; c.getContext('2d').drawImage(img, 0, 0, w, h); res(c); };
    img.onerror = () => rej(new Error('svg raster failed'));
    img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg);
  });
  /* woven height map per fabric (grey), used as a bump */
  const weaveCache = {};
  function weave(fabric) {
    const kind = { silk: 'fine', chiffon: 'fine', velvet: 'pile', wool: 'twill', linen: 'slub', lace: 'lace', brocade: 'fine', jersey: 'knit', denim: 'denim', nylon: 'fine' }[fabric] || 'plain';
    if (weaveCache[kind]) return weaveCache[kind];
    const n = 128, c = document.createElement('canvas'); c.width = c.height = n; const x = c.getContext('2d'), im = x.createImageData(n, n), d = im.data;
    let seed = 7; const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
    for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) {
      let v = 0.5;
      if (kind === 'plain') v = 0.5 + 0.22 * Math.sin(i * Math.PI / 2) * Math.sin(j * Math.PI / 2) + 0.1 * (((i >> 1) + (j >> 1)) % 2 ? 1 : -1) + (rnd() - 0.5) * 0.12;
      else if (kind === 'slub') v = 0.5 + 0.26 * (((i >> 2) + (j >> 2)) % 2 ? 1 : -1) * Math.abs(Math.sin(i * Math.PI / 4)) + (rnd() - 0.5) * 0.3;
      else if (kind === 'twill') v = 0.5 + 0.3 * Math.sin((i + j) * Math.PI / 4) + (rnd() - 0.5) * 0.18;
      else if (kind === 'pile') v = 0.5 + (rnd() - 0.5) * 0.5;
      else if (kind === 'knit') v = 0.5 + 0.3 * Math.abs(Math.sin(i * Math.PI / 4)) * (0.7 + 0.3 * Math.sin(j * Math.PI / 2 + (i >> 2) * Math.PI)) - 0.12 + (rnd() - 0.5) * 0.1;      // columns of little V stitches
      else if (kind === 'denim') v = 0.5 + 0.36 * Math.sin((i + j) * Math.PI / 2) * (0.75 + 0.25 * Math.sin(j * Math.PI / 16)) + (rnd() - 0.5) * 0.26;
      else if (kind === 'lace') { const a = (i % 32) - 16, b = (j % 32) - 16, r = Math.sqrt(a * a + b * b); v = 0.5 + 0.4 * Math.cos(r * 0.9) + (rnd() - 0.5) * 0.1; }
      else v = 0.5 + 0.08 * Math.sin(j * Math.PI / 2) + (rnd() - 0.5) * 0.08;
      const g = clamp(Math.round(v * 255), 0, 255), o = (j * n + i) * 4; d[o] = d[o + 1] = d[o + 2] = g; d[o + 3] = 255;
    }
    x.putImageData(im, 0, 0); return (weaveCache[kind] = c);
  }
  /* Creases, as a tileable normal map: worn cloth is never smooth. Sharp broken ridges with soft hollows between them, longest in
     the direction cloth hangs, bent by a slower wave so no two run alike. */
  let crumpleC = null;
  function crumple() {
    if (crumpleC) return crumpleC;
    const n = 384, c = document.createElement('canvas'); c.width = c.height = n; const x = c.getContext('2d'), im = x.createImageData(n, n), d = im.data;
    let seed = 23; const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
    const lat = (gx, gy) => { const v = new Float32Array(gx * gy); for (let k = 0; k < v.length; k++) v[k] = rnd(); return (u, w) => { const fx = u * gx, fy = w * gy, x0 = Math.floor(fx), y0 = Math.floor(fy), tx = smooth(fx - x0), ty = smooth(fy - y0), at = (a, b) => v[((b % gy + gy) % gy) * gx + ((a % gx + gx) % gx)]; return lerp(lerp(at(x0, y0), at(x0 + 1, y0), tx), lerp(at(x0, y0 + 1), at(x0 + 1, y0 + 1), tx), ty); }; };
    const wx = lat(3, 3), wy = lat(3, 4), A = lat(7, 3), Bn = lat(11, 8), Cn = lat(17, 14), Dn = lat(5, 5), En = lat(41, 23), h = new Float32Array(n * n), ridge = (v, p) => Math.pow(1 - Math.abs(2 * v - 1), p);
    for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) {
      const u = i / n, v = j / n, du = (wx(u, v) - 0.5) * 0.22, dv = (wy(u, v) - 0.5) * 0.16, m = smooth((Dn(u, v) - 0.3) / 0.4);          // m: creased in places, smooth in others
      h[j * n + i] = 0.62 * ridge(A(u + du, v + dv), 2.6) * (0.45 + 0.55 * m) + 0.24 * ridge(Bn(u + du * 2.4, v + dv * 2.6), 2.2) * m + 0.09 * ridge(Cn(u + dv * 2, v + du * 2), 1.8) * m + 0.05 * En(u, v);
    }
    for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) { const o = (j * n + i) * 4, dx = (h[j * n + (i + 1) % n] - h[j * n + (i + n - 1) % n]) * 15, dy = (h[((j + 1) % n) * n + i] - h[((j + n - 1) % n) * n + i]) * 15, l = Math.hypot(dx, dy, 1); d[o] = Math.round((-dx / l * 0.5 + 0.5) * 255); d[o + 1] = Math.round((dy / l * 0.5 + 0.5) * 255); d[o + 2] = Math.round((1 / l * 0.5 + 0.5) * 255); d[o + 3] = 255; }
    x.putImageData(im, 0, 0); return (crumpleC = c);
  }
  const CREASE = { linen: 0.55, cotton: 0.34, ankara: 0.3, jersey: 0.22, denim: 0.3, silk: 0.3, chiffon: 0.36, nylon: 0.26, wool: 0.16, velvet: 0.14, 'aso-oke': 0.12, lace: 0.14, brocade: 0.12 };
  const LOOK = { // roughness, sheen, sheenRoughness, bump, env
    silk: [0.5, 0.8, 0.32, 0.25, 0.5], chiffon: [0.58, 0.4, 0.4, 0.2, 0.4], velvet: [0.96, 1, 0.55, 0.5, 0.25], wool: [0.92, 0.35, 0.7, 0.9, 0.2], linen: [0.94, 0.1, 0.8, 1.1, 0.15],
    jersey: [0.93, 0.22, 0.85, 0.85, 0.12], denim: [0.88, 0.1, 0.8, 1.25, 0.15], nylon: [0.4, 0.55, 0.28, 0.18, 0.75],
    cotton: [0.86, 0.12, 0.8, 0.7, 0.2], ankara: [0.8, 0.15, 0.7, 0.6, 0.25], 'aso-oke': [0.72, 0.35, 0.5, 0.9, 0.35], lace: [0.8, 0.2, 0.7, 1.2, 0.2], brocade: [0.58, 0.55, 0.4, 0.6, 0.45],
  };

  /* ───────── geometry ───────── */
  function geo(pos, uv, uv1, idx, col) {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    if (!col) { col = new Float32Array(pos.length); col.fill(1); }
    g.setAttribute('color', new THREE.BufferAttribute(col, 3));
    if (uv) g.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
    if (uv1) g.setAttribute('uv1', new THREE.BufferAttribute(uv1, 2));
    g.setIndex(new THREE.BufferAttribute(idx, 1));
    g.computeVertexNormals();
    return g;
  }
  /* weld the normals where the front half meets the back half, so the side seam does not show as a crease */
  function weld(g, rows, cols) {
    const n = g.attributes.normal, per = cols * 2;
    for (let i = 0; i < rows; i++) for (const [a, b] of [[i * per, i * per + per - 1], [i * per + cols - 1, i * per + cols]]) {
      const x = n.getX(a) + n.getX(b), y = n.getY(a) + n.getY(b), z = n.getZ(a) + n.getZ(b), l = Math.hypot(x, y, z) || 1;
      n.setXYZ(a, x / l, y / l, z / l); n.setXYZ(b, x / l, y / l, z / l);
    }
  }
  function gridIndex(rows, cols) {
    const per = cols * 2, idx = new Uint32Array((rows - 1) * (cols - 1) * 12); let k = 0;
    for (let i = 0; i < rows - 1; i++) for (let h = 0; h < 2; h++) for (let j = 0; j < cols - 1; j++) {
      const a = i * per + h * cols + j, b = a + 1, c = a + per, d = c + 1;
      idx[k++] = a; idx[k++] = b; idx[k++] = c; idx[k++] = b; idx[k++] = d; idx[k++] = c;
    }
    return idx;
  }
  /* the neck of each display body: half-width and centre (forward) at the top and the foot of a collar */
  const NECK = { man: [[34, 27, 4], [38, 30, 1]], woman: [[29, 24, 5], [34, 27, 2]] };
  /** where the front of a garment's body is: (x, y) in frame px -> z in px, or null where there is no cloth */
  function frontOf(g) {
    const { rows, cols } = g.userData.grid, P = g.attributes.position.array, per = cols * 2, pts = [], all = []; for (let o = 0; o < rows * per * 3; o += 3) { const y = FLOOR - P[o + 1] / S; if (y < B.hps + 90) all.push(P[o] / S, y, P[o + 2] / S); } for (let i = 0; i < rows; i++) for (let j = 0; j < cols; j++) { const o = (i * per + j) * 3, y = FLOOR - P[o + 1] / S; if (y < 560) pts.push(P[o] / S, y, P[o + 2] / S); }
    /* the top of the shoulders: (x, z) -> y */
    const top = (x, z) => { let lo = 1e9, w = 0, y = 0; for (let k = 0; k < all.length; k += 3) { const d = (all[k] - x) ** 2 + (all[k + 2] - z) ** 2; if (d < 260 && all[k + 1] < lo) lo = all[k + 1]; } if (lo > 1e8) return null; for (let k = 0; k < all.length; k += 3) { const d = (all[k] - x) ** 2 + (all[k + 2] - z) ** 2; if (d < 400) { const e = Math.exp(-d / 70 - (all[k + 1] - lo) / 7); w += e; y += all[k + 1] * e; } } return w > 1e-6 ? y / w : null; };
    const f = (x, y) => { let w = 0, z = 0, m = 1e9; for (let k = 0; k < pts.length; k += 3) { const dx = pts[k] - x, dy = pts[k + 1] - y, d = dx * dx + dy * dy; if (d < 900) { const e = Math.exp(-d / 90); w += e; z += pts[k + 2] * e; } m = Math.min(m, d); } return m < 500 && w > 1e-6 ? z / w : null; }; f.top = top; return f;
  }
  /** a sheet given point by point: at(u, v) -> [x, y, z] in frame px from the centre line. lay(front) puts it back on the cloth after that has moved */
  function sheet(nu, nv, at, tile, up, over = false) {
    const pos = new Float32Array(nu * nv * 3), uv = new Float32Array(nu * nv * 2), idx = new Uint32Array((nu - 1) * (nv - 1) * 6), base = new Float32Array(nu * nv * 3), side = new Float32Array(nu * nv); let k = 0;
    for (let i = 0; i < nv; i++) for (let j = 0; j < nu; j++) { const p = at(j / (nu - 1), i / (nv - 1)), o = i * nu + j; base.set(p.slice(0, 3), o * 3); side[o] = p[3] || 0; uv[o * 2] = p[0] / tile.w; uv[o * 2 + 1] = -p[1] / tile.h; }
    for (let i = 0; i < nv - 1; i++) for (let j = 0; j < nu - 1; j++) { const a = i * nu + j, b = a + 1, c = a + nu, d = c + 1; idx[k++] = a; idx[k++] = b; idx[k++] = c; idx[k++] = b; idx[k++] = d; idx[k++] = c; }
    const g = geo(pos, uv, null, idx); g.userData.lay = front => { for (let o = 0; o < nu * nv; o++) { const x = base[o * 3]; let y = base[o * 3 + 1], z = base[o * 3 + 2]; if (front) { const h = up((o % nu) / (nu - 1), ((o / nu) | 0) / (nv - 1)); if (over && ((o / nu) | 0) > 2) { const k = side[o], t = k > 0 ? front.top(x, z) : null; if (t != null) y = lerp(y, Math.min(y, t - h * 0.9), k); } if (z > -6) { const q = front(x, y); if (q != null) z = Math.max(z, q + h); } } pos[o * 3] = x * S; pos[o * 3 + 1] = (FLOOR - y) * S; pos[o * 3 + 2] = z * S; } g.attributes.position.needsUpdate = true; g.computeVertexNormals(); }; g.userData.laid = true; return g;
  }
  /** the ring a collar stands on: high at the nape, low at the pit of the throat. v: 0 at the neck seam, 1 at the top edge */
  const ringAt = (form, a, v, out) => { const [t, f] = NECK[form] || NECK.man, fr = Math.max(0, Math.cos(a)), dn = Math.pow(fr, 1.2), h = 21 + 9 * (1 - fr) * 0.5; return [(lerp(f[0] + 7, t[0] + 5, v) + out) * Math.sin(a), B.hps + 13 - 12 * (1 - fr) + 20 * dn - h * v, lerp(f[2], t[2], v) + (lerp(f[1] + 7, t[1] + 6, v) + out) * Math.cos(a) + 3 * fr]; };
  /** a shirt collar: a stand round the neck, and a fall that rolls over its top and lies down on the shoulders to two points */
  function shirtCollar(form, tile, k = 1, tip = [45, 76], gap = 0.06) {
    const am = u => gap + (Math.PI * 2 - gap * 2) * u, stand = sheet(65, 5, (u, v) => ringAt(form, am(u), 1 - v, 0), tile, () => 2.5);
    const fall = sheet(73, 10, (u, v) => {
      const a = am(u), side = a < Math.PI ? 1 : -1, b = a < Math.PI ? a : Math.PI * 2 - a, T = ringAt(form, a, 1, 1.5), w = smooth(1 - b / 1.25), H0 = ringAt(form, a, 0, 13 * k); H0[1] = lerp(B.hps + 6, B.hps + 12, smooth((b - 1.2) / 1.6)) - 2;
      const e = clamp(b / 1.25, 0, 1), sx = side * lerp(tip[0], Math.abs(ringAt(form, 1.25, 0, 14 * k)[0]), e), sy = lerp(B.hps + tip[1] * k, B.hps + 6, Math.pow(e, 0.9)), H = [lerp(H0[0], sx, w), lerp(H0[1], sy, smooth(1.6 * w)), lerp(H0[2], 20, w)];
      const r = 5.5 * Math.sin(Math.min(1, v * 2.6) * Math.PI) * (1 - v), q = Math.pow(v, 0.92); return [lerp(T[0], H[0], q) + Math.sin(a) * r, lerp(T[1], H[1], q) - 2.4 * Math.sin(Math.min(1, v * 5) * Math.PI), lerp(T[2], H[2], q) + Math.cos(a) * r, smooth((b - 0.95) / 0.45)];
    }, tile, (u, v) => 4.6 + 2.6 * Math.sin(v * Math.PI), true);
    return { stand, fall };
  }
  /** a stand-up collar: its foot is sewn to the neckline, its top edge stands close to the neck, open a little at the front */
  const standCollar = (form, tile, nw, dp) => sheet(73, 7, (u, v) => { const a = 0.05 + (Math.PI * 2 - 0.1) * u, c = Math.cos(a), fr = Math.max(0, c), T = ringAt(form, a, 1.15, 1), F = [(nw + 3.5) * Math.sin(a), B.hps + 3 + (dp + 0.5) * Math.pow(fr, 1.15) + (c < 0 ? 5 * c * c : 0), T[2] * 0.8 + 8 * c]; T[1] += 5 * fr; return [lerp(F[0], T[0], Math.pow(v, 0.72)), lerp(F[1], T[1], v), lerp(F[2], T[2], Math.pow(v, 0.72))]; }, tile, (u, v) => 2.2 * (1 - v) + 0.6);
  /** a jacket's own collar, round the outside of the shirt's, down to where the lapels begin */
  const jacketCollar = (form, tile) => sheet(49, 8, (u, v) => { const a = 0.98 + (Math.PI * 2 - 1.96) * u, T = ringAt(form, a, 0.62, 6.5), b = a < Math.PI ? a : Math.PI * 2 - a, H = ringAt(form, a, 0, 21), w = smooth(1 - (b - 0.98) / 0.7); H[1] = B.hps + 14 + 26 * w; H[0] *= 1 + 0.12 * w; const r = 4 * Math.sin(Math.min(1, v * 2.4) * Math.PI) * (1 - v); return [lerp(T[0], H[0], v) + Math.sin(a) * r, lerp(T[1], H[1], v) - 2 * Math.sin(Math.min(1, v * 5) * Math.PI), lerp(T[2], H[2], v) + Math.cos(a) * r, smooth((b - 1.15) / 0.4)]; }, tile, (u, v) => 3.4 + 3 * Math.sin(v * Math.PI), true);
  /** a lapel: folded back from the front edge, a little off the chest at the fold and flat at its outer edge */
  function lapel(L, side, tile) {
    const y0 = B.hps - 4, xi = y => lerp(L.nw + 3, 5, clamp((y - y0) / (L.st - y0), 0, 1)), kn = L.shawl ? [[0, 4], [40, 34], [110, 44], [200, 33], [L.st - y0, 0]] : [[0, 4], [66, 34 + 18], [80, 20 + 20], [81, 22 + 20], [106, 50 + 28], [170, 58], [230, 36], [L.st - y0, 0]], xo = y => { const t = y - y0; for (let i = 1; i < kn.length; i++) if (t <= kn[i][0]) { const u = (t - kn[i - 1][0]) / (kn[i][0] - kn[i - 1][0]); return lerp(kn[i - 1][1], kn[i][1], L.shawl ? smooth(u) * 0.5 + u * 0.5 : u); } return 0; };
    return sheet(7, 46, (u, v) => { const y = lerp(y0, L.st, v), x = xi(y) + xo(y) * u; return [side * (side > 0 ? x : x), y, 0]; }, tile, (u, v) => (4.6 - 1.4 * u) * (0.35 + 0.65 * Math.min(1, (1 - v) * 6)));
  }
  /** A hood, down: it rises off the neckline, rolls over and hangs behind the shoulders in a soft pouch. */
  function hoodDown(p, tile) {
    const seg = 72, n = 26, pos = new Float32Array(n * (seg + 1) * 3), uv = new Float32Array(n * (seg + 1) * 2), idx = new Uint32Array((n - 1) * seg * 6), w = p.nw; let k = 0;
    for (let j = 0; j <= seg; j++) {
      const a = 0.16 + (Math.PI * 2 - 0.32) * j / seg, bk = smooth((1 - Math.cos(a)) / 2), back = Math.pow(bk, 1.6), dx = Math.sin(a), dz = Math.cos(a), wr = 1 + 0.05 * Math.sin(a * 7 + 1) + 0.035 * Math.sin(a * 13 + 2);
      const rise = 13 + 17 * bk, roll = 9 + 15 * bk, fall = 16 + 138 * back;
      for (let i = 0; i < n; i++) {
        const v = i / (n - 1); let r, y;                       // out and up over the roll, then down the back
        if (v < 0.3) { const t = v / 0.3; r = w * 0.90 + 2 * t; y = B.hps + 12 + 12 * Math.max(0, dz) - rise * smooth(t); }
        else if (v < 0.62) { const t = (v - 0.3) / 0.32 * Math.PI; r = w * 0.90 + 2 + roll * (1 - Math.cos(t)) * 0.62; y = B.hps + 12 + 12 * Math.max(0, dz) - rise - roll * 0.42 * Math.sin(t); }
        else { const t = (v - 0.62) / 0.38; r = w * 0.90 + 2 + roll * 1.24 + (5 + 15 * back) * Math.sin(t * Math.PI) * wr - t * t * (4 + 26 * back); y = B.hps + 12 + 12 * Math.max(0, dz) - rise + fall * t; }
        const sq = 1 - 0.42 * back * smooth((v - 0.6) / 0.4), o = i * (seg + 1) + j; pos[o * 3] = r * dx * sq * wr * S; pos[o * 3 + 1] = Y(y + (v > 0.62 ? 3 * Math.sin(a * 9) * back : 0)); pos[o * 3 + 2] = (-3 + r * dz * (dz < 0 ? 0.92 : 0.84)) * S; uv[o * 2] = a * 60 / tile.w; uv[o * 2 + 1] = v * 130 / tile.h;
      }
    }
    for (let i = 0; i < n - 1; i++) for (let j = 0; j < seg; j++) { const a = i * (seg + 1) + j, b = a + 1, c = a + seg + 1, d = c + 1; idx[k++] = a; idx[k++] = b; idx[k++] = c; idx[k++] = b; idx[k++] = d; idx[k++] = c; }
    return geo(pos, uv, null, idx);
  }
  function depthOf(part, y, a, ctx) {
    const kind = part.depth, [, mw, md] = manAt(Math.min(y, B.crotch));
    if (kind === 'leg') return Math.max(a * 0.96, legAt(y)[3] + 5);
    if (kind === 'round') return part.fork ? Math.max(a * 0.68, md + 5) : lerp(Math.max(a * 0.68, md + 5), 30, smooth((y - (B.crotch - 4)) / 36));
    const k = kind === 'robe' ? 0.12 : kind === 'jacket' ? 0.3 : kind === 'dress' ? 0.36 : 0.4;
    const top = y2 => { const m = manAt(Math.min(y2, B.crotch)); return Math.min(Math.max(ctx.aAt(y2) * 0.94, m[2] + 4), m[2] + 9 + k * Math.max(0, ctx.aAt(y2) - m[1])); };
    if (y <= B.hip) return Math.min(Math.max(a * 0.94, md + 4), md + 9 + k * Math.max(0, a - mw));
    const ah = ctx.aAt(B.hip), bh = top(B.hip), target = part.flare > 0.2 ? 0.9 : kind === 'robe' ? 0.66 : 0.74;
    return a * lerp(bh / ah, target, smooth((y - B.hip) / Math.max(1, ctx.lastY - B.hip)));
  }
  /** A robe with its wings is one wide cloth: join the three outlines, so it hangs from the shoulders over the arms in one piece. */
  function oneCloth(parts) {
    const b = parts.find(p => p.id === 'body'), r = parts.find(p => p.id === 'wingR'), l = parts.find(p => p.id === 'wingL'); if (!b || !r || !l) return parts;
    const at = (w, y, k) => { const R = w.rows; if (y < R[0][0]) return null; for (let i = 1; i < R.length; i++) if (y <= R[i][0]) return lerp(R[i - 1][k], R[i][k], (y - R[i - 1][0]) / (R[i][0] - R[i - 1][0])); return null; }, end = r.rows[r.rows.length - 1], endL = l.rows[l.rows.length - 1];
    const rows = b.rows.map(([y, x0, x1]) => { const a = at(l, y, 1), c = at(r, y, 2), t = smooth((y - end[0]) / 110); return y > end[0] ? [y, Math.min(x0, lerp(endL[1], x0, t)), Math.max(x1, lerp(end[2], x1, t))] : [y, a == null ? x0 : Math.min(x0, a), c == null ? x1 : Math.max(x1, c)]; });
    return parts.filter(p => p !== r && p !== l).map(p => (p === b ? { ...b, depth: 'drape', rows, core: b.rows } : p));
  }
  const thin = rows => rows.filter((_, i) => i % 2 === 0 || i === rows.length - 1);          // cloth points sit about 2 cm apart both ways
  /** Loft a part given as horizontal slices [[y, xLeft, xRight], ...] into a tube with a front and a back half. */
  function loftRows(part, tile, seg) {
    const rows = live && !part.fork ? thin(part.rows) : part.rows, n = rows.length, cols = seg + 1, per = cols * 2, lastY = rows[n - 1][0];
    const fitTo = (a, y) => (['torso', 'dress', 'robe', 'jacket', 'round'].includes(part.depth) ? Math.max(a + formDx(y), y >= 250 && y <= B.crotch ? manAt(y)[1] + 3 : 0) : a);       // the cloth follows this form, and never sits inside it
    const aAt = y => fitTo(aRaw(y), y), aRaw = y => { for (let i = 1; i < n; i++) if (y <= rows[i][0]) { const p = rows[i - 1], q = rows[i], t = (y - p[0]) / Math.max(1e-6, q[0] - p[0]); return lerp((p[2] - p[1]) / 2, (q[2] - q[1]) / 2, t); } return (rows[n - 1][2] - rows[n - 1][1]) / 2; };
    const ctx = { aAt, lastY };
    const pos = new Float32Array(n * per * 3), uv = new Float32Array(n * per * 2), uv1 = new Float32Array(n * per * 2), col = new Float32Array(n * per * 3);
    const body = ['torso', 'dress', 'robe', 'jacket'].includes(part.depth), drop = part.hemDrop || 0, hug = body || part.depth === 'round';
    const fMax = !body ? 0 : part.depth === 'jacket' ? 0 : part.flare > 0.3 ? 0.085 : part.flare > 0.15 ? 0.055 : part.depth === 'robe' ? 0.045 : part.fit < 0 ? 0.012 : 0.03;
    const lobes = part.flare > 0.15 ? 12 : part.depth === 'panel' ? 11 : 9, phase = part.depth === 'panel' ? 1.1 : 0.6;
    const ring = new Float32Array(cols * 2), K = Math.min(10, n - 1), robe1 = part.depth === 'drape', panel = robe1 || part.depth === 'panel', leg = part.depth === 'leg';
    const mid0 = rows[n >> 1], side = (mid0[1] + mid0[2]) / 2 >= CX ? 1 : -1;
    for (let i = 0; i < n; i++) {
      let [y, xl, xr] = rows[i];
      if (leg) { const m = legAt(y), lc = CX + side * m[1]; xl = Math.min(xl, lc - m[2] - 4); xr = Math.max(xr, lc + m[2] + 4); }
      const a0 = (xr - xl) / 2, a = fitTo(a0, y), cx = (xl + xr) / 2, b = panel ? 0 : depthOf(part, y, a, ctx), zc = leg ? legAt(y)[4] : hug ? formZ(y) : 0;
      const arm = body && !panel ? smooth((y - (B.sp + 40)) / 50) * (1 - smooth((y - 440) / 80)) : 0;      // how much this row sits under the arm
      /* The seat of a pair of trousers: one round shape at the hip, the two legs side by side at the fork. Each leg starts
         just inside the seat and the seat ends just inside the legs, so one runs into the other without a step. */
      const fork = part.fork ? smooth((y - (B.crotch - 50)) / 50) : 0, tuck = leg ? lerp(0.86, 1, smooth((y - rows[0][0]) / 26)) : 1;
      let fo = 0, fi = 0, fa = 1, fc = 0, fb = 0, fz = 0, ft = 1, fd = 0;
      if (fork > 0) { const m = legAt(y), t = manAt(Math.min(y, B.crotch)), k = trunkK(y); fo = Math.max(a, m[1] + m[2] + 4); fi = Math.min(3, m[1] - m[2] - 4); fa = (fo - fi) / 2; fc = (fo + fi) / 2; fb = Math.max(fa * 0.96, m[3] + 5); fz = m[4]; ft = t[1] * k; fd = t[2] * k; }
      const fold = fMax * smooth((y - (B.hip - 60)) / Math.max(1, lastY - B.hip + 60));
      const hw = i >= n - 1 - K ? Math.pow((i - (n - 1 - K)) / K, 2) : 0;
      for (let h = 0; h < 2; h++) {
        let s = 0, px = 0, pz = 0;
        for (let j = 0; j < cols; j++) {
          const u0 = 1 - 2 * j / seg, th = robe1 ? (h ? -1 : 1) * Math.acos(clamp(u0 * (h ? -1 : 1), -1, 1)) : (h + j / seg) * Math.PI, c = robe1 ? u0 * (h ? -1 : 1) : Math.cos(th), sn = robe1 ? (h ? -1 : 1) * Math.sqrt(Math.max(0, 1 - c * c)) : Math.sin(th);
          const k = 1 + fold * (Math.sin(lobes * th + phase) + 0.45 * Math.sin(lobes * 2.3 * th + 1.7));
          let wx = cx + a * c * k, wz = b * tuck * sn * k + zc, inner = leg ? -side * c : 0;
          if (fork > 0) {                                  // the legs side by side, bridged over what is left of the trunk between them
            const X = Math.abs(wx - CX), u = (X - fc) / fa, zl = X >= fo || X <= fi ? 0 : fb * Math.sqrt(Math.max(0, 1 - u * u)) * 0.985, br = X < ft ? fd * Math.sqrt(1 - (X / ft) * (X / ft)) + 3 : 0;
            const mag = Math.max(lerp(Math.abs(wz - zc), zl, fork), br); wz = (sn > 1e-6 ? mag : sn < -1e-6 ? -mag : 0) + lerp(zc, fz, fork); inner = -u;
          }
          if (panel) { // a draped panel: thin cloth that tents over the arm and hangs in folds below it
            wx = cx + a * c; const off = Math.abs(wx - CX), [r, there] = armR(y), edge = Math.pow(Math.abs(sn), 0.42);
            const m = manAt(Math.min(y, B.crotch)), trunk = robe1 && off < m[1] + 6 ? (m[2] + 6) * Math.sqrt(Math.max(0, 1 - Math.pow(off / (m[1] + 6), 2))) : 0, tent = Math.max(trunk, there * (r + 9) * Math.exp(-Math.pow((off - armX(y)) / (r * 1.5), 2)));
            const hang = smooth((y - (ARM.jy + (off - ARM.jx) / Math.tan(ARM.a)) - 16) / 170), wave = 15 * hang * (Math.sin(off * 0.083 + 1.1) + 0.45 * Math.sin(off * 0.19 + 2.3));
            wz = wave * edge + (h ? -1 : 1) * (7 + tent) * edge;
          }
          if (j) s += Math.hypot(wx - px, wz - pz); px = wx; pz = wz; ring[j] = s;
          const fx = cx + a0 * c, fy = y + hw * drop * sn * sn, o = i * per + h * cols + j;
          { const dip = fold && !hung ? clamp(-(k - 1) / fold, 0, 1.45) * Math.min(0.34, fold * 5) : 0, under = arm * 0.3 * Math.pow(Math.abs(c), 6), crotch = leg ? 0.28 * (1 - smooth((y - B.crotch) / 150)) * smooth((inner - 0.2) / 0.8) : fork > 0 ? 0.28 * fork * fork * smooth((inner - 0.2) / 0.8) : 0, v = 1 - Math.min(0.5, dip + under + crotch); col[o * 3] = col[o * 3 + 1] = col[o * 3 + 2] = v; }
          pos[o * 3] = X(wx); pos[o * 3 + 1] = Y(fy); pos[o * 3 + 2] = wz * S;
          uv1[o * 2] = h === 0 ? fx / W * 0.5 : 0.5 + (W - fx) / W * 0.5; uv1[o * 2 + 1] = 1 - fy / H;
          uv[o * 2 + 1] = -fy / tile.h;
        }
        const mid = ring[cols - 1] / 2;
        for (let j = 0; j < cols; j++) uv[(i * per + h * cols + j) * 2] = (mid - ring[j]) / tile.w + (cx - CX) / tile.w * (h ? -1 : 1);
        /* the wings of a robe are cut across the body of it: woven stripes run down the middle and along the arms */
        if (part.depth === 'panel') for (let j = 0; j < cols; j++) { const o = (i * per + h * cols + j) * 2, u = uv[o] * tile.w; uv[o] = uv[o + 1] * tile.h / tile.w; uv[o + 1] = u / tile.h; }
      }
    }
    const g = geo(pos, uv, uv1, gridIndex(n, cols), col); weld(g, n, cols); g.userData.grid = { rows: n, cols }; return g;
  }
  /** A sleeve: rings around the arm axis, from a closed cap inside the shoulder to an open cuff. */
  function loftTube(part, tile, seg) {
    const cap = 6, ws = part.w, w0 = ws[0][1], list = [];
    for (let i = 0; i < cap; i++) { const u = i / cap; list.push([-(1 - u) * w0 * 0.9, lerp(Math.max(w0, 40), w0, u) * Math.sqrt(1 - Math.pow(1 - u, 2)) + 0.5]); }
    for (const p of ws) list.push(p);
    const n = list.length, cols = seg + 1, per = cols * 2, side = part.side;
    const pos = new Float32Array(n * per * 3), uv = new Float32Array(n * per * 2), uv1 = new Float32Array(n * per * 2);
    for (let i = 0; i < n; i++) {
      const [t, w] = list[i];
      /* A sleeve rests on top of the arm and its spare width hangs under it. Without this a wide sleeve head stands up
         above the shoulder like a pad. (The pattern drawn on the sleeve stays where the flat drawing has it.) */
      const hang = part.puff ? 0 : Math.max(0, w - (lerp(31, 18, clamp(t / ARM.len, 0, 1)) * cur.arm + 7)) * (1 - smooth((t - 60) / 170));
      for (let h = 0; h < 2; h++) for (let j = 0; j < cols; j++) {
        const ph = (h + j / seg) * Math.PI, c = Math.cos(ph), sn = Math.sin(ph), o = i * per + h * cols + j;
        const fx = part.j[0] + side * (SIN * t + COS * w * c), fy = part.j[1] + COS * t - SIN * w * c;
        pos[o * 3] = X(fx - side * COS * hang); pos[o * 3 + 1] = Y(fy + SIN * hang); pos[o * 3 + 2] = w * 0.9 * sn * S;
        uv1[o * 2] = h === 0 ? fx / W * 0.5 : 0.5 + (W - fx) / W * 0.5; uv1[o * 2 + 1] = 1 - fy / H;
        uv[o * 2] = side * (Math.PI / 2 - (ph % Math.PI)) * w / tile.w * (h ? -1 : 1); uv[o * 2 + 1] = -t / tile.h;
      }
    }
    const idx = gridIndex(n, cols); if (side < 0) for (let k = 0; k < idx.length; k += 3) { const t = idx[k + 1]; idx[k + 1] = idx[k + 2]; idx[k + 2] = t; }
    const g = geo(pos, uv, uv1, idx); weld(g, n, cols); g.userData.grid = { rows: n, cols }; return g;
  }
  /* simple lofts for the mannequin: rings [[cx, cy, cz, rx, rz], ...] in frame px */
  function loftRings(rings, seg = 28, capTop = false, capBottom = false) {
    const list = [...rings];
    if (capTop) { const r = list[0]; list.unshift([r[0], r[1] - r[3] * 0.25, r[2], r[3] * 0.55, r[4] * 0.55], [r[0], r[1] - r[3] * 0.12, r[2], r[3] * 0.85, r[4] * 0.85]); list.unshift([r[0], r[1] - r[3] * 0.3, r[2], 0.01, 0.01]); }
    if (capBottom) { const r = list[list.length - 1]; list.push([r[0], r[1] + r[3] * 0.12, r[2], r[3] * 0.85, r[4] * 0.85], [r[0], r[1] + r[3] * 0.25, r[2], r[3] * 0.55, r[4] * 0.55], [r[0], r[1] + r[3] * 0.3, r[2], 0.01, 0.01]); }
    const n = list.length, cols = seg + 1, pos = new Float32Array(n * cols * 3), idx = new Uint32Array((n - 1) * seg * 6); let k = 0;
    for (let i = 0; i < n; i++) for (let j = 0; j < cols; j++) { const th = j / seg * Math.PI * 2, r = list[i], o = (i * cols + j) * 3; pos[o] = X(r[0] + r[3] * Math.cos(th)); pos[o + 1] = Y(r[1]); pos[o + 2] = (r[2] + r[4] * Math.sin(th)) * S; }
    for (let i = 0; i < n - 1; i++) for (let j = 0; j < seg; j++) { const a = i * cols + j, b = a + 1, c = a + cols, d = c + 1; idx[k++] = a; idx[k++] = b; idx[k++] = c; idx[k++] = b; idx[k++] = d; idx[k++] = c; }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(pos, 3)); g.setIndex(new THREE.BufferAttribute(idx, 1)); g.computeVertexNormals();
    const nn = g.attributes.normal; for (let i = 0; i < n; i++) { const a = i * cols, b = a + seg; const x = nn.getX(a) + nn.getX(b), y = nn.getY(a) + nn.getY(b), z = nn.getZ(a) + nn.getZ(b), l = Math.hypot(x, y, z) || 1; nn.setXYZ(a, x / l, y / l, z / l); nn.setXYZ(b, x / l, y / l, z / l); }
    return g;
  }
  function limb(j, dir, samples, seg = 20) { // tube along a slanted axis: samples [[t, r], ...]
    const n = samples.length, cols = seg + 1, pos = new Float32Array(n * cols * 3), idx = new Uint32Array((n - 1) * seg * 6); let k = 0;
    const nx = dir[1], ny = -dir[0];
    for (let i = 0; i < n; i++) for (let jx = 0; jx < cols; jx++) { const th = jx / seg * Math.PI * 2, [t, r] = samples[i], o = (i * cols + jx) * 3, c = Math.cos(th); pos[o] = X(j[0] + dir[0] * t + nx * r * c); pos[o + 1] = Y(j[1] + dir[1] * t + ny * r * c); pos[o + 2] = r * 0.94 * Math.sin(th) * S; }
    for (let i = 0; i < n - 1; i++) for (let jx = 0; jx < seg; jx++) { const a = i * cols + jx, b = a + 1, c = a + cols, d = c + 1; idx[k++] = a; idx[k++] = b; idx[k++] = c; idx[k++] = b; idx[k++] = d; idx[k++] = c; }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(pos, 3)); g.setIndex(new THREE.BufferAttribute(idx, 1)); g.computeVertexNormals(); return g;
  }
  function buildMannequin(mat, form = 'man') {
    cur = BODY[form] || BODY.man;
    const MAN = cur.torso, LEG = cur.leg, ar = cur.arm, G = new THREE.Group(), add = (g, kind, side = 0) => { const m = new THREE.Mesh(g, mat); m.castShadow = true; m.receiveShadow = true; m.userData = { kind, side }; G.add(m); return m; };
    const rings = []; for (let y = MAN[0][0]; y <= B.crotch; y += 8) { const m = manAt(y), k = trunkK(y); rings.push([CX, y, (y < 250 ? -4 : 0) + m[3], m[1] * k, m[2] * k]); }
    { const m = manAt(B.crotch); rings.push([CX, B.crotch, m[3], m[1] * 0.42, m[2] * 0.42], [CX, B.crotch + 10, 0, m[1] * 0.08, m[2] * 0.08]); } add(loftRings(rings, 36, false, true), 'torso');
    const head = new THREE.Mesh(new THREE.SphereGeometry(1, 32, 24), mat); head.scale.set(...cur.head); head.position.set(0, Y(138), -0.02); head.castShadow = true; head.userData = { kind: 'head' }; G.add(head);
    for (const side of [1, -1]) {
      const j = [CX + side * (ARM.jx - 2 + cur.jx), ARM.jy], dir = [side * SIN, COS];
      add(limb(j, dir, [[-34, 3], [-30, 14], [-22, 23], [-10, 29], [0, 30.5], [60, 29], [170, 24], [190, 25], [260, 22], [ARM.len, 16], [ARM.len + 10, 17], [ARM.len + 40, 19], [ARM.len + 66, 13], [ARM.len + 78, 4]].map(([t, r]) => [t, r * (t > ARM.len ? Math.sqrt(ar) : ar)])), 'arm', side);
      const lx = CX + side * 50; add(loftRings(LEG.map(r => [CX + side * r[1], r[0], r[4], r[2], r[3]]), 24, false, false), 'leg', side);
      const foot = new THREE.Mesh(new THREE.SphereGeometry(1, 24, 16), mat); foot.scale.set(0.26 * cur.foot, 0.17, 0.56 * cur.foot); foot.position.set(X(lx - side * 2), Y(1112), 0.22); foot.castShadow = true; foot.userData = { kind: 'foot', side }; G.add(foot);
    }
    G.userData.form = form; return G;
  }
  /* ───────── the person who wears it ───────── */
  const PIC = {};
  /** a picture from assets/people, loaded once; the texture belongs to whoever asked */
  const pic = f => (PIC[f] || (PIC[f] = (async () => { const i = new Image(); i.decoding = 'async'; i.src = '/assets/people/' + f; await i.decode(); return i; })().catch(e => { delete PIC[f]; throw e; })));
  const picTex = async (f, srgb = true) => { const t = new THREE.Texture(await pic(f)); if (srgb) t.colorSpace = THREE.SRGBColorSpace; t.flipY = true; t.anisotropy = 4; t.needsUpdate = true; return t; };
  /** one point of skin can have two places on the skin picture: its two halves must share one direction, or the seam shows */
  function healSeam(g, b, map) { const N = g.attributes.normal.array, base = b.pos.length / 3 - b.twins.length; for (let i = 0; i < b.twins.length; i++) { const a = map ? map[b.twins[i]] : b.twins[i], c = map ? map[base + i] : base + i; if (a < 0 || c < 0 || a == null || c == null) continue; const x = N[a * 3] + N[c * 3], y = N[a * 3 + 1] + N[c * 3 + 1], z = N[a * 3 + 2] + N[c * 3 + 2], l = Math.hypot(x, y, z) || 1; N[a * 3] = N[c * 3] = x / l; N[a * 3 + 1] = N[c * 3 + 1] = y / l; N[a * 3 + 2] = N[c * 3 + 2] = z / l; } }
  /** pores: a fine, uneven grain that catches the light */
  let poreC = null; const pores = () => { if (poreC) return poreC; const n = 256, c = document.createElement('canvas'); c.width = c.height = n; const x = c.getContext('2d'), im = x.createImageData(n, n); let s = 9; const r = () => (s = (s * 16807) % 2147483647) / 2147483647, F = new Float32Array(n * n).fill(0.62); for (let k = 0; k < 2600; k++) { const px = r() * n, py = r() * n, R = 1.1 + r() * 1.5, d = 0.16 + r() * 0.3; for (let j = -4; j <= 4; j++) for (let i = -4; i <= 4; i++) { const X = Math.floor(px) + i, Y2 = Math.floor(py) + j, q = Math.hypot(X - px, Y2 - py) / R; if (q < 2) F[((Y2 + n) % n) * n + (X + n) % n] -= d * Math.exp(-q * q * 1.6); } } for (let i = 0; i < n * n; i++) { const v = clamp(F[i] + (r() - 0.5) * 0.10, 0, 1) * 255; im.data[i * 4] = im.data[i * 4 + 1] = im.data[i * 4 + 2] = v; im.data[i * 4 + 3] = 255; } x.putImageData(im, 0, 0); return (poreC = c); };
  /** the mask of tight curls the hair is cut from: every curl is a hill, highest at its middle */
  const curlC = {}; const curls = big => { if (curlC[big]) return curlC[big]; const n = 256, c = document.createElement('canvas'); c.width = c.height = n; const x = c.getContext('2d'), im = x.createImageData(n, n), F = new Float32Array(n * n); let s = 5; const r = () => (s = (s * 16807) % 2147483647) / 2147483647, m = big ? 1500 : 2900; for (let k = 0; k < m; k++) { const px = r() * n, py = r() * n, R = (big ? 3.1 : 2.1) * (0.7 + r() * 0.6), h = 0.62 + r() * 0.42, w = Math.ceil(R * 1.6); for (let j = -w; j <= w; j++) for (let i = -w; i <= w; i++) { const X = Math.floor(px) + i, Y2 = Math.floor(py) + j, q = Math.hypot(X - px, Y2 - py) / R; if (q < 1.5) { const o = ((Y2 + n) % n) * n + (X + n) % n; F[o] = Math.max(F[o], h * (1 - q * q * 0.52)); } } } for (let i = 0; i < n * n; i++) { const v = clamp(0.40 + 0.60 * F[i], 0, 1) * 255; im.data[i * 4] = im.data[i * 4 + 1] = im.data[i * 4 + 2] = v; im.data[i * 4 + 3] = 255; } x.putImageData(im, 0, 0); return (curlC[big] = c); };
  /** Hair: many thin layers over the scalp, each a little further out and a little sparser than the one below. */
  function hairOf(b, N, layers) {
    const w = b.form === 'woman', P = b.pos, H = b.hair, ix = b.all, use = []; for (let i = 0; i < ix.length; i += 3) if (H[ix[i]] + H[ix[i + 1]] + H[ix[i + 2]] > 60) use.push(ix[i], ix[i + 1], ix[i + 2]); const map = new Map(); for (const v of use) if (!map.has(v)) map.set(v, map.size); const n = map.size, ids = [...map.keys()];
    let y0 = 99, y1 = -9, z0 = 9, z1 = -9; for (const v of ids) { y0 = Math.min(y0, P[v * 3 + 1]); y1 = Math.max(y1, P[v * 3 + 1]); z0 = Math.min(z0, P[v * 3 + 2]); z1 = Math.max(z1, P[v * 3 + 2]); } const C = [0, y1 - 0.62, (z0 + z1) / 2 - 0.02];
    const pos = new Float32Array(n * layers * 3), nor = new Float32Array(n * layers * 3), uv = new Float32Array(n * layers * 2), col = new Float32Array(n * layers * 4), idx = new Uint32Array(use.length * layers), rep = w ? 7.5 : 12;
    for (let l = 0; l < layers; l++) { const t = (l + 0.6) / layers; for (let i = 0; i < n; i++) {
      const v = ids[i], o = l * n + i, h = H[v] / 255, y = P[v * 3 + 1], px = P[v * 3], pz = P[v * 3 + 2], dx = px - C[0], dy = y - C[1], dz = pz - C[2], dl = Math.hypot(dx, dy, dz) || 1; let nx = N[v * 3], ny = N[v * 3 + 1], nz = N[v * 3 + 2];
      let len; if (w) { nx = nx * 0.3 + dx / dl * 0.7; ny = ny * 0.3 + dy / dl * 0.7; nz = nz * 0.3 + dz / dl * 0.7; len = 0.26 * Math.pow(h, 0.6) * (1 + 0.05 * Math.sin(px * 9 + 1) * Math.sin(pz * 8 + y * 7)) * (0.62 + 0.38 * smooth((y - y0) / 0.55)); } else len = (0.016 + 0.052 * smooth((y - (y1 - 0.92)) / 0.62)) * Math.pow(h, 0.5);
      const k = len * t; pos[o * 3] = px + nx * k; pos[o * 3 + 1] = y + ny * k; pos[o * 3 + 2] = pz + nz * k; nor[o * 3] = nx; nor[o * 3 + 1] = ny; nor[o * 3 + 2] = nz; uv[o * 2] = b.uv[v * 2] * rep + (w ? 0.05 * t * Math.sin(y * 20) : 0); uv[o * 2 + 1] = b.uv[v * 2 + 1] * rep + (w ? 0.05 * t * Math.cos(px * 20) : 0);
      const c = (w ? 0.22 : 0.45) + (w ? 0.9 : 0.6) * t * t; col[o * 4] = col[o * 4 + 1] = col[o * 4 + 2] = c; col[o * 4 + 3] = (1.42 - 0.84 * t) * Math.min(1, h * 1.8); }
      for (let i = 0; i < use.length; i++) idx[l * use.length + i] = l * n + map.get(use[i]); }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(pos, 3)); g.setAttribute('normal', new THREE.BufferAttribute(nor, 3)); g.setAttribute('uv', new THREE.BufferAttribute(uv, 2)); g.setAttribute('color', new THREE.BufferAttribute(col, 4)); g.setIndex(new THREE.BufferAttribute(idx, 1));
    const t = new THREE.CanvasTexture(curls(w ? 1 : 0)); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 4; const m = new THREE.Mesh(g, new THREE.MeshStandardMaterial({ color: 0x0e0a08, roughness: 0.82, envMapIntensity: 0.35, alphaMap: t, alphaTest: 0.5, vertexColors: true, side: THREE.FrontSide })); m.castShadow = true; m.userData = { kind: 'hair', own: true, texs: [t] }; return m;
  }
  /** skin on a material: the picture for this body and how dark or light the wearer is */
  async function skinOn(mat, form, tone) {
    const c = new THREE.Color(TONES[tone][1]), light = c.r * 0.2126 + c.g * 0.7152 + c.b * 0.0722 > 0.27, f = `skin-${form}${light ? '-light' : ''}.webp`; if (mat.userData.f !== f) { const t = await picTex(f); mat.map?.dispose(); mat.map = t; mat.userData.f = f; if (!mat.bumpMap) { const p = new THREE.CanvasTexture(pores()); p.wrapS = p.wrapT = THREE.RepeatWrapping; p.repeat.set(26, 26); mat.bumpMap = p; mat.bumpScale = 0.55; } mat.needsUpdate = true; }
    mat.color.copy(c).multiplyScalar(1 / 0.42);
  }
  /** The display mannequin: a real body (see drape.js), falling back to the lofted one if the model cannot be fetched. */
  async function figure(mat, form, o = {}) {
    try {
      const b = await window.FTDrape.body(form), g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(b.pos, 3)); g.setIndex(new THREE.BufferAttribute(b.index, 1)); g.computeVertexNormals(); healSeam(g, b); const uvA = new THREE.BufferAttribute(b.uv, 2), extra = [];
      const [te, tb, tl] = await Promise.all([picTex('eyes.webp'), picTex(`brows-${form}.webp`), picTex(`lashes-${form}.webp`), skinOn(mat, form, o.tone || 0)]);
      const piece = (k, m, t, order) => { const f = b.face[k], q = new THREE.BufferGeometry(); q.setAttribute('position', new THREE.BufferAttribute(f.pos, 3)); q.setAttribute('uv', new THREE.BufferAttribute(f.uv, 2)); q.setIndex(new THREE.BufferAttribute(f.index, 1)); q.computeVertexNormals(); const e = new THREE.Mesh(q, m); e.renderOrder = order; e.userData = { kind: k, own: true, texs: [t] }; extra.push(e); };
      piece('eyes', new THREE.MeshPhysicalMaterial({ map: te, color: 0xc9c0b8, roughness: 0.5, specularIntensity: 0.5, clearcoat: 0.8, clearcoatRoughness: 0.02, alphaTest: 0.4, envMapIntensity: 0.16 }), te, 0); piece('brows', new THREE.MeshStandardMaterial({ map: tb, transparent: true, depthWrite: false, roughness: 0.9, envMapIntensity: 0.3, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 }), tb, 1); piece('lashes', new THREE.MeshStandardMaterial({ map: tl, transparent: true, depthWrite: false, roughness: 1, side: THREE.DoubleSide, envMapIntensity: 0.2 }), tl, 2); extra.push(hairOf(b, g.attributes.normal.array, o.lite ? 8 : form === 'woman' ? 22 : 12));
      const G = new THREE.Group(), hand = [], rest = [], P = b.pos; for (let i = 0; i < b.index.length; i += 3) { const a = b.index[i] * 3; (Math.abs(P[a]) > 2.2 && P[a + 1] < 5.35 ? hand : rest).push(b.index[i], b.index[i + 1], b.index[i + 2]); }
      for (const [kind, ix] of [['body', rest], ['hands', hand]]) { const q = new THREE.BufferGeometry(); q.setAttribute('position', g.attributes.position); q.setAttribute('normal', g.attributes.normal); q.setAttribute('uv', uvA); q.setIndex(new THREE.BufferAttribute(new Uint16Array(ix), 1)); const m = new THREE.Mesh(q, mat); m.castShadow = m.receiveShadow = true; m.userData = { kind }; G.add(m); }
      const sg = new THREE.BufferGeometry(); sg.setAttribute('position', new THREE.BufferAttribute(b.shoes, 3)); sg.setIndex(new THREE.BufferAttribute(b.shoeIndex, 1)); sg.computeVertexNormals(); const sm = new THREE.Mesh(sg, new THREE.MeshPhysicalMaterial({ color: 0x1d1411, roughness: 0.34, clearcoat: 0.5, clearcoatRoughness: 0.28, side: THREE.DoubleSide })); sm.castShadow = sm.receiveShadow = true; sm.userData = { kind: 'shoes', own: true }; G.add(sm, ...extra); G.userData = { form, field: b.field }; return G;
    } catch (e) { console.warn('Fashion Teller 3D: simple mannequin used.', e.message); return buildMannequin(mat, form); }
  }
  /** The skin under trousers and sleeves is not drawn: cloth close to a calf, a heel or an armpit would let it show through. */
  function clothe(fig, parts) {
    const skin = fig.children.find(c => c.userData.kind === 'body'); if (!skin) return; const g = skin.geometry, all = skin.userData.all || (skin.userData.all = g.index.array), P = g.attributes.position.array, legs = parts.filter(p => p.part.depth === 'leg' && !p.part.styling);
    let hem = 0; for (const { geometry } of legs) { const { rows, cols } = geometry.userData.grid, a = geometry.attributes.position.array; for (let k = (rows - 1) * cols * 2; k < rows * cols * 2; k++) hem = Math.max(hem, a[k * 3 + 1]); }
    const lo = hem - 0.03, hi = Y(B.crotch) - 0.15; const arms = parts.filter(p => p.part.type === 'tube' && !p.part.styling).map(({ part: { j, side, w } }) => { const [t1, w1] = w[w.length - 1]; return { j, side, a: w[0][0] + 12, b: w1 < 34 ? t1 - 20 : Math.min(150, t1 - 44) }; }), top = parts.find(p => p.part.id === 'body'), high = arms.length && top && top.part.rows[0][0] < 292;
    const off = v => {
      const x = P[v * 3], y = P[v * 3 + 1]; if (legs.length && y > lo && y < hi && Math.abs(x) < 1.5) return true;
      const fx = CX + x / S, fy = FLOOR - y / S; if (arms.some(({ j, side, b }) => { const u = (fx - j[0]) * side, h = fy - j[1], t = u * SIN + h * COS; return t > b && Math.abs(u * COS - h * SIN) < 50; })) return false; if (high && Math.abs(x) > 0.86 && fy > 346 && fy < 440 && Math.abs(x) < 1.5) return true;
      return arms.some(({ j, side, a, b }) => { if ((fx - CX) * side < 0) return false; const u = (fx - j[0]) * side, h = fy - j[1], t = u * SIN + h * COS; return t > a && t < b && Math.abs(u * COS - h * SIN) < 46; });
    }, keep = [], some = legs.length || arms.length; if (some) for (let i = 0; i < all.length; i += 3) if (!(off(all[i]) && off(all[i + 1]) && off(all[i + 2]))) keep.push(all[i], all[i + 1], all[i + 2]);
    g.setIndex(new THREE.BufferAttribute(some ? new Uint16Array(keep) : all, 1));
  }
  /** The same body, in the pieces the try-on moves one by one: chest and neck, each arm with its hand, each leg with its foot. */
  async function limbs(mat, form) {
    const b = await window.FTDrape.body(form), K = b.parts, G = new THREE.Group(), of = { [K.torso]: 'torso', [K.neck]: 'torso', [K.arm]: 'arm', [K.hand]: 'arm', [K.leg]: 'leg', [K.foot]: 'leg' }, sets = {};
    for (let i = 0; i < b.all.length; i += 3) { const v = b.all[i], k = of[b.kinds[v]] || (b.kinds[v] === K.head && Math.max(b.pos[v * 3 + 1], b.pos[b.all[i + 1] * 3 + 1], b.pos[b.all[i + 2] * 3 + 1]) < (FLOOR - 192) * S ? 'torso' : ''); if (!k) continue; const x = b.pos[v * 3] + b.pos[b.all[i + 1] * 3] + b.pos[b.all[i + 2] * 3], key = k === 'torso' ? k : k + (x >= 0 ? 1 : -1); (sets[key] = sets[key] || []).push(v, b.all[i + 1], b.all[i + 2]); }
    for (const key in sets) { const ix = sets[key], map = new Int32Array(b.pos.length / 3).fill(-1), ids = []; for (const v of ix) if (map[v] < 0) { map[v] = ids.length; ids.push(v); } const pos = new Float32Array(ids.length * 3), uv = new Float32Array(ids.length * 2), low = new Float32Array(ids.length); ids.forEach((v, i) => { low[i] = smooth((Y(488) - b.pos[v * 3 + 1]) / (44 * S)); pos.set(b.pos.subarray(v * 3, v * 3 + 3), i * 3); uv.set(b.uv.subarray(v * 2, v * 2 + 2), i * 2); });
      const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(pos, 3)); g.setAttribute('uv', new THREE.BufferAttribute(uv, 2)); g.setAttribute('low', new THREE.BufferAttribute(low, 1)); g.setIndex(new THREE.BufferAttribute(new Uint16Array(ix.map(v => map[v])), 1)); g.computeVertexNormals(); healSeam(g, b, map); const m = new THREE.Mesh(g, mat); m.userData = { kind: key.replace(/-?1$/, ''), side: /-1$/.test(key) ? -1 : /1$/.test(key) ? 1 : 0, heal: () => healSeam(g, b, map) }; G.add(m); }
    const c = BODY[form] || BODY.man, head = new THREE.Mesh(new THREE.SphereGeometry(1, 32, 24), mat); head.scale.set(...c.head); head.position.set(0, Y(138), -0.02); head.userData = { kind: 'head' }; G.add(head); G.userData.form = form; return G;
  }
  /** What a mannequin wears above trousers or a skirt: a plain vest, cut out of the body's own shape. */
  function vest(fig, form) {
    const src = fig.children[0].geometry, P = src.attributes.position.array, N = src.attributes.normal.array, n = P.length / 3, pos = new Float32Array(P.length), uv = new Float32Array(n * 2), ix = src.index.array, keep = [];
    for (let i = 0; i < n; i++) { for (let k = 0; k < 3; k++) pos[i * 3 + k] = P[i * 3 + k] + N[i * 3 + k] * 0.02; uv[i * 2] = P[i * 3] / 3 + 0.5; uv[i * 2 + 1] = (P[i * 3 + 1] - 5) / 4.2; }
    for (let i = 0; i < ix.length; i += 3) { const a = ix[i] * 3; if (P[a + 1] > 5.2 && P[a + 1] < 8.95 && Math.abs(P[a]) < 1.32) keep.push(ix[i], ix[i + 1], ix[i + 2]); }
    const c = document.createElement('canvas'); c.width = 768; c.height = 1024; const x = c.getContext('2d'), U = f => (f * S / 3 + 0.5) * 768, V = y => (1 - (Y(y) - 5) / 4.2) * 1024, k = form === 'woman' ? 0.88 : 1;
    x.fillStyle = '#000'; x.fillRect(0, 0, 768, 1024); x.fillStyle = '#fff'; x.beginPath(); x.moveTo(U(-74 * k), V(240)); x.bezierCurveTo(U(-70 * k), V(300), U(-72 * k), V(336), U(-101 * k), V(352)); x.lineTo(U(-122 * k), V(402)); x.lineTo(U(-150), V(480)); x.lineTo(U(-150), V(590)); x.lineTo(U(150), V(590)); x.lineTo(U(150), V(480)); x.lineTo(U(122 * k), V(402)); x.lineTo(U(101 * k), V(352)); x.bezierCurveTo(U(72 * k), V(336), U(70 * k), V(300), U(74 * k), V(240)); x.lineTo(U(44 * k), V(240)); x.bezierCurveTo(U(42 * k), V(300), U(24 * k), V(312), U(0), V(312)); x.bezierCurveTo(U(-24 * k), V(312), U(-42 * k), V(300), U(-44 * k), V(240)); x.closePath(); x.fill();
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(pos, 3)); g.setAttribute('normal', src.attributes.normal); g.setAttribute('uv', new THREE.BufferAttribute(uv, 2)); g.setIndex(new THREE.BufferAttribute(new Uint16Array(keep), 1));
    const t = new THREE.CanvasTexture(c), w = new THREE.CanvasTexture(weave('jersey')); w.wrapS = w.wrapT = THREE.RepeatWrapping; w.repeat.set(26, 36);
    const m = new THREE.Mesh(g, new THREE.MeshPhysicalMaterial({ color: 0xe6e1d8, roughness: 0.92, sheen: 0.12, sheenRoughness: 0.8, bumpMap: w, bumpScale: 0.6, alphaMap: t, alphaTest: 0.5, envMapIntensity: 0.4 })); m.castShadow = m.receiveShadow = true; m.userData = { kind: 'vest', own: true, texs: [t, w] }; return m;
  }
  function softEnv(renderer) {
    /* what the cloth reflects: a white cove, one big soft window to the left, a strip behind each shoulder, a dark gap that gives folds their edge */
    const sc = new THREE.Scene(), box = (w, h, d, x, y, z, i, warm = 1) => { const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), new THREE.MeshBasicMaterial({ color: new THREE.Color(i, i * (0.985 + 0.005 * warm), i * (1.02 - 0.05 * warm)) })); m.position.set(x, y, z); sc.add(m); };
    const room = new THREE.Mesh(new THREE.BoxGeometry(40, 40, 40), new THREE.MeshBasicMaterial({ color: new THREE.Color(0.30, 0.30, 0.31), side: THREE.BackSide })); sc.add(room);
    box(40, 0.4, 40, 0, -19.6, 0, 0.42); box(16, 0.5, 16, -3, 19, 3, 3.2); [[22, 26, 0.9], [19, 23.5, 2], [16, 21, 3.6], [13, 18, 5.4], [10, 15, 7.2], [7, 12, 8.6], [4, 9, 9.6]].forEach(([d, h, i], n) => box(0.5, h, d, -19 + n * 0.12, 5, 9, i)); box(0.5, 18, 4, 19, 5, -8, 5, 0); box(0.5, 14, 4, -19, 4, -11, 3, 0); box(9, 22, 0.5, 13, 0, 19, 0.06);
    const pm = new THREE.PMREMGenerator(renderer), rt = pm.fromScene(sc, 0.09); pm.dispose();
    sc.traverse(o => { if (o.geometry) { o.geometry.dispose(); o.material.dispose(); } });
    return rt.texture;
  }

  /* ───────── the garment ───────── */
  /** Build the garment for a spec: meshes in a group, plus each part's geometry so a caller can re-shape it (try-on).
   *  o: { seg, texScale, lite, aniso, fine, alive() } */
  async function buildGarment(spec, o = {}) {
    await load();
    const m = E.build3d(spec), tile = E.tile(spec), look = LOOK[m.fabric] || LOOK.cotton, form = BODY[o.form] ? o.form : m.form;
    if (o.live) m.parts = oneCloth(m.parts);
    const seg = o.seg || 28, texScale = o.texScale || 1.5, AW = Math.round(W * texScale), AH = Math.round(H * texScale);
    const [tileC, df, db] = await Promise.all([rasterize(tile.svg, tile.w * 4, tile.h * 4), rasterize(E.decoSvg(spec, 'front', 'd3f'), AW, AH), rasterize(E.decoSvg(spec, 'back', 'd3b'), AW, AH)]);
    if (o.alive && !o.alive()) return null;
    const texs = [], mats = [], tex = (c, repeat) => { const t = new THREE.CanvasTexture(c); if (repeat) t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = Math.min(8, o.aniso || 1); texs.push(t); return t; };
    const tTile = tex(tileC, true); tTile.colorSpace = THREE.SRGBColorSpace;
    /* The weave of a plain cloth: the flat drawing hints at it with a grid a centimetre across. At that size on a body
       it reads as graph paper, so here it is drawn several times finer and blends into the colour unless seen close. */
    if (tile.fine) { const k = o.fine || 3; tTile.repeat.set(k, k); }
    const tBump = tex(weave(m.fabric), true); tBump.repeat.set(tile.w / 22, tile.h / 22);
    const tCrease = o.lite ? null : tex(crumple(), true), crease = (CREASE[m.fabric] ?? 0.3) * (o.live ? 0.8 : o.hang ? 1.5 : 1); if (tCrease) tCrease.repeat.set(tile.w / 300, tile.h / 300);
    const atlas = document.createElement('canvas'); atlas.width = AW * 2; atlas.height = AH; { const x = atlas.getContext('2d'); x.save(); if (!o.lite) { x.shadowColor = `rgba(${E.lum(m.color) > 0.62 ? '52,42,36,.42' : '0,0,0,.62'})`; x.shadowBlur = 3.2 * texScale; x.shadowOffsetX = 0.9 * texScale; x.shadowOffsetY = 1.8 * texScale; } x.drawImage(df, 0, 0); x.beginPath(); x.rect(AW, 0, AW, AH); x.clip(); x.drawImage(db, AW, 0); x.restore();
      if (o.live || o.hang) { x.globalCompositeOperation = 'destination-out'; x.save(); x.scale(texScale, texScale); for (const c of m.cuts.front) x.fill(new Path2D(c)); x.restore(); x.save(); x.translate(AW, 0); x.scale(texScale, texScale); for (const c of m.cuts.back) x.fill(new Path2D(c)); x.restore(); x.globalCompositeOperation = 'source-over'; } }
    const tDeco = tex(atlas); tDeco.colorSpace = THREE.SRGBColorSpace; tDeco.channel = 1;
    const mk = document.createElement('canvas'); mk.width = AW * 2; mk.height = AH; { const x = mk.getContext('2d'); x.fillStyle = '#fff'; x.fillRect(0, 0, mk.width, mk.height); x.fillStyle = '#000'; x.save(); x.scale(texScale, texScale); for (const c of m.cuts.front) x.fill(new Path2D(c)); x.restore(); x.save(); x.translate(AW, 0); x.scale(texScale, texScale); for (const c of m.cuts.back) x.fill(new Path2D(c)); x.restore(); }
    const tMask = tex(mk); tMask.channel = 1;
    const base = { map: tTile, bumpMap: tBump, bumpScale: look[3], roughness: look[0], metalness: 0, sheen: look[1] * (o.live || o.hang ? 0.42 : 1), sheenRoughness: look[2], sheenColor: new THREE.Color(E.shade(m.color, 0.45)), envMapIntensity: look[4], vertexColors: true, ...(tCrease ? { normalMap: tCrease, normalScale: new THREE.Vector2(crease, crease) } : {}) };
    const cloth = new THREE.MeshPhysicalMaterial({ ...base, alphaMap: tMask, alphaTest: 0.5, side: THREE.FrontSide }); cloth.alphaToCoverage = !o.lite;
    const inner = new THREE.MeshStandardMaterial({ map: tTile, color: o.live || o.hang ? 0xd2d2d2 : 0x6a6a6a, roughness: 1, metalness: 0, alphaMap: tMask, alphaTest: 0.5, side: THREE.BackSide, envMapIntensity: o.live || o.hang ? 0.9 : 0.1 });
    const plain = new THREE.MeshPhysicalMaterial({ ...base, side: THREE.DoubleSide });
    const deco = new THREE.MeshStandardMaterial({ map: tDeco, transparent: true, depthWrite: false, roughness: 0.55, metalness: 0.15, polygonOffset: true, polygonOffsetFactor: -3, polygonOffsetUnits: -3, envMapIntensity: 0.5 });
    const white = new THREE.MeshStandardMaterial({ color: 0xf4f1ea, roughness: 0.8, side: THREE.DoubleSide });
    const styling = new THREE.MeshStandardMaterial({ color: E.lum(m.color) < 0.22 ? 0x8d8a84 : 0x23262d, roughness: 0.9, bumpMap: tBump, bumpScale: 0.5, side: THREE.DoubleSide, envMapIntensity: 0.2 });
    const plain2 = new THREE.MeshPhysicalMaterial({ ...base, vertexColors: false, side: THREE.DoubleSide });
    const knit = new THREE.MeshStandardMaterial({ color: 0xe7e1d5, roughness: 0.94, bumpMap: tBump, bumpScale: 0.8, side: THREE.DoubleSide, envMapIntensity: 0.4 });
    mats.push(cloth, inner, plain, plain2, deco, white, styling, knit);
    /* a part cut from another cloth: sleeves in a second colour, the trousers under an áo dài */
    const toned = {}, tone = hex => toned[hex] || (toned[hex] = (m => (mats.push(m), m))(new THREE.MeshPhysicalMaterial({ ...base, map: null, color: new THREE.Color(hex), sheenColor: new THREE.Color(E.shade(hex, 0.45)), side: THREE.DoubleSide })));
    const group = new THREE.Group(), parts = [];
    live = !!o.live; hung = live || !!o.hang; cur = BODY[form];                  // everything from here to the end of the loop is built on this form, in one go
    let band = null;
    for (const p of m.parts) {
      if ((o.live && p.type === 'hood') || (p.type === 'band' && (o.live || o.hang))) {
        if (p.type === 'band') { band = p; continue; }
        if (p.type === 'hood') { const g = hoodDown(p, tile), mesh = new THREE.Mesh(g, plain); mesh.castShadow = mesh.receiveShadow = true; group.add(mesh); parts.push({ part: p, geometry: g }); continue; }
        continue;
      }
      if (p.type === 'hood') { /* the hood, down: a roll around the neck and a pouch behind the shoulders, in the same cloth as the rest, pattern and all */
        const w = p.nw, g = loftRings([[CX, B.hps - 34, -8, w + 4, w * 0.92], [CX, B.hps - 14, -12, w + 20, w + 6], [CX, B.hps + 10, -18, w + 26, w + 2], [CX, B.hps + 44, -34, w + 14, w * 0.62], [CX, B.hps + 84, -48, w - 6, w * 0.34], [CX, B.hps + 112, -54, w * 0.42, w * 0.14]], 32, false, true);
        { const P = g.attributes.position, n = P.count, uv = new Float32Array(n * 2), one = new Float32Array(n * 3).fill(1); for (let i = 0; i < n; i++) { uv[i * 2] = Math.atan2(P.getX(i), P.getZ(i)) * (w + 14) / tile.w; uv[i * 2 + 1] = P.getY(i) / S / tile.h; } g.setAttribute('uv', new THREE.BufferAttribute(uv, 2)); g.setAttribute('color', new THREE.BufferAttribute(one, 3)); }
        const mesh = new THREE.Mesh(g, plain); mesh.castShadow = true; mesh.receiveShadow = true; group.add(mesh); parts.push({ part: p, geometry: g }); continue;
      }
      if (p.type === 'band') { const r0 = p.r + 9, g = loftRings([[CX, p.y0, -3, r0 - 4, r0 * 0.84], [CX, (p.y0 + p.y1) / 2, -2, r0 - 1, r0 * 0.88], [CX, p.y1, 0, r0 + 4, r0 * 0.94]], 32); const mesh = new THREE.Mesh(g, p.tone === 'white' ? white : new THREE.MeshStandardMaterial({ color: new THREE.Color(E.shade(m.color, E.lum(m.color) > 0.62 ? -0.06 : 0.1)), roughness: look[0], side: THREE.DoubleSide })); if (p.tone !== 'white') mats.push(mesh.material); mesh.castShadow = true; group.add(mesh); parts.push({ part: p, geometry: g }); continue; }
      const cut = p.id === 'body' || p.id === 'skirt' || (m.cutSleeves && p.type === 'tube');
      const g = p.type === 'tube' ? loftTube(p, tile, Math.max(10, seg - 10)) : loftRows(p, tile, p.depth === 'leg' ? Math.max(10, seg - 10) : p.depth === 'drape' ? seg * 2 - 6 : seg);
      const a = new THREE.Mesh(g, p.styling ? styling : p.tone ? tone(p.tone) : cut ? cloth : plain); a.castShadow = true; a.receiveShadow = true; group.add(a); parts.push({ part: p, geometry: g });
      if (p.styling) continue;
      if (cut && !p.tone) { const b = new THREE.Mesh(g, inner); b.receiveShadow = !!o.live || !!o.hang; group.add(b); }
      const d = new THREE.Mesh(g, deco); d.renderOrder = 2; group.add(d);
    }
    /* what lies on top of the garment: shirt collar, jacket collar, lapels */
    const bodyG = parts.find(p => p.part.id === 'body')?.geometry, over = [], lay = (g, mt, id) => { const mesh = new THREE.Mesh(g, mt); mesh.castShadow = mesh.receiveShadow = true; group.add(mesh); over.push(g); parts.push({ part: { id, type: 'lay', depth: 'jacket' }, geometry: g }); };
    if (band && bodyG?.userData.grid) {
      if (m.collar === 'mandarin') lay(standCollar(form, tile, m.nw, 44), plain2, 'stand'); else {
      const coat = m.collar === 'coat', suit = m.collar === 'suit' || coat, c = coat ? { stand: standCollar(form, tile, m.nw - 5, 40) } : suit ? shirtCollar(form, tile, 0.86, [31, 62], 0.012) : m.collar === 'polo' ? shirtCollar(form, tile, 0.86, [40, 74], 0.09) : shirtCollar(form, tile), sm = coat ? knit : suit ? white : plain2; lay(c.stand, sm, 'stand'); if (c.fall) lay(c.fall, sm, 'fall');
      if (suit) { lay(jacketCollar(form, tile), plain2, 'jcol'); if (m.lapel) for (const sd of [1, -1]) lay(lapel(m.lapel, sd, tile), plain2, 'lapel'); } }
    }
    const relay = () => { if (!over.length) return; const f = frontOf(bodyG); for (const g of over) g.userData.lay(f); }; relay();
    return { group, mats, texs, parts, model: m, form, relay };
  }
  function disposeBuilt(g) { if (!g) return; g.group.traverse(o => { if (o.geometry) o.geometry.dispose(); }); for (const m of g.mats) m.dispose(); for (const t of g.texs) t.dispose(); }

  /* ───────── the viewer ───────── */
  async function mount(el, opt = {}) {
    if (!supported()) throw new Error('WebGL is not available');
    await load();
    const R = window.FT_RENDER || {}, lite = R.quality === 'lite', phone = R.device === 'phone';
    const renderer = new THREE.WebGLRenderer({ antialias: !lite, alpha: true, powerPreference: 'high-performance', preserveDrawingBuffer: false });
    const baseDpr = opt.dpr || Math.min(devicePixelRatio || 1, lite ? 1 : phone ? 1.75 : 2);
    renderer.setPixelRatio(baseDpr);
    renderer.outputColorSpace = THREE.SRGBColorSpace; renderer.toneMapping = 7 /* neutral: keeps the fabric's own colour */; renderer.toneMappingExposure = 0.78;
    renderer.shadowMap.enabled = !lite; renderer.shadowMap.type = THREE.PCFShadowMap;
    const cv = renderer.domElement; cv.className = 'v3d-canvas'; cv.setAttribute('role', 'img'); cv.setAttribute('aria-label', '3D view of your design. Drag to turn it.'); cv.style.touchAction = 'pan-y pinch-zoom';
    el.appendChild(cv);
    const scene = new THREE.Scene(); scene.environment = softEnv(renderer);
    const cam = new THREE.PerspectiveCamera(26, 1, 0.5, 120);
    scene.add(new THREE.HemisphereLight(0xffffff, 0xb9b2a8, 0.34));
    const key = new THREE.DirectionalLight(0xfff4e8, 2.15); key.position.set(-6.2, 19, 9); key.castShadow = !lite;
    key.shadow.mapSize.set(phone ? 1024 : 2048, phone ? 1024 : 2048); Object.assign(key.shadow.camera, { left: -8, right: 8, top: 12, bottom: -8, near: 1, far: 48 }); key.shadow.bias = -0.0006; key.shadow.normalBias = 0.03; key.shadow.radius = 9;
    const rim = new THREE.DirectionalLight(0xf1f5ff, 1.15); rim.position.set(8, 10, -9);
    const fill = new THREE.DirectionalLight(0xffffff, 0.22); fill.position.set(9, 5, 8);
    scene.add(key, rim, fill);
    const floor = new THREE.Mesh(new THREE.CircleGeometry(18, 48), new THREE.ShadowMaterial({ opacity: 0.17 })); floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; scene.add(floor);
    { const c = document.createElement('canvas'); c.width = c.height = 128; const x = c.getContext('2d'), g = x.createRadialGradient(64, 64, 4, 64, 64, 64); g.addColorStop(0, 'rgba(30,28,26,.42)'); g.addColorStop(0.5, 'rgba(30,28,26,.13)'); g.addColorStop(1, 'rgba(30,28,26,0)'); x.fillStyle = g; x.fillRect(0, 0, 128, 128); const t = new THREE.CanvasTexture(c); const blob = new THREE.Mesh(new THREE.PlaneGeometry(6.4, 4.2), new THREE.MeshBasicMaterial({ map: t, transparent: true, depthWrite: false })); blob.rotation.x = -Math.PI / 2; blob.position.y = 0.004; scene.add(blob); }
    const pivot = new THREE.Group(); scene.add(pivot);
    let tone = 0; try { tone = clamp(parseInt(localStorage.getItem('ft.tone') || '0', 10) || 0, 0, TONES.length - 1); } catch {}
    const manMat = new THREE.MeshPhysicalMaterial({ color: new THREE.Color(TONES[tone][1]), roughness: 0.56, metalness: 0, sheen: 0.22, sheenRoughness: 0.5, sheenColor: new THREE.Color(0.9, 0.62, 0.5), specularIntensity: 0.62, envMapIntensity: 0.85 });
    let man = null, wantForm = opt.form || null, cloth = null;
    const setMan = m => { if (man === m) return; if (man) { pivot.remove(man); man.traverse(o => { if (o.geometry) o.geometry.dispose(); if (o.userData.own) { o.material.dispose(); o.userData.texs?.forEach(t => t.dispose()); } }); } man = m; pivot.add(man); };
    let garment = null, token = 0, disposed = false;

    /* camera: fit the whole figure, orbit around it */
    const CY = opt.frame ? opt.frame.cy : 5.25; // look-at height: leaves room under the feet for the controls
    const st = { yaw: opt.yaw ?? -0.5, pitch: 0.06, zoom: 1, ty: CY, vy: 0, spin: !!opt.spin, drag: false, dirty: true, dist: 26 };
    let target = opt.spin || opt.yaw != null ? null : { yaw: 0.35 };
    function fit() {
      const w = el.clientWidth || 300, h = el.clientHeight || 400; renderer.setSize(w, h, false); cam.aspect = w / h;
      const t = Math.tan(cam.fov * Math.PI / 360), dH = (opt.frame ? opt.frame.up / 2 : 6.45) / t, dW = opt.frame ? 0 : 4.3 / (t * cam.aspect); st.dist = Math.max(dH, dW); cam.updateProjectionMatrix(); st.dirty = true;
    }
    function place() {
      const d = st.dist / st.zoom, cy = lerp(CY, st.ty, clamp((st.zoom - 1) / 0.5, 0, 1));
      cam.position.set(Math.sin(st.pitch * 0) * 0, cy + Math.sin(st.pitch) * d, Math.cos(st.pitch) * d); cam.lookAt(0, cy, 0); pivot.rotation.y = st.yaw;
    }
    const ro = new ResizeObserver(() => fit()); ro.observe(el); fit();
    let raf = 0, last = performance.now(), visible = true;
    const io = new IntersectionObserver(es => { visible = es[0].isIntersecting; if (visible) kick(); }); io.observe(el);
    function frame(now) {
      raf = 0; if (disposed) return; const gap = now - last, dt = Math.min(50, gap); last = now;
      if (run++ > 0) sample(gap);                                     // only gaps between frames drawn back to back say anything about speed
      let moving = false;
      if (st.spin && !st.drag) { st.yaw += dt * 0.00055; moving = true; }
      else if (target && !st.drag) { const d = target.yaw - st.yaw; if (Math.abs(d) > 0.002) { st.yaw += d * Math.min(1, dt * 0.006); moving = true; } else { st.yaw = target.yaw; target = null; } }
      if (!st.drag && Math.abs(st.vy) > 0.00005) { st.yaw += st.vy * dt; st.vy *= Math.pow(0.994, dt); moving = true; }
      if (cloth && sway(dt / 1000)) { moving = true; }
      if (moving || st.dirty) { place(); renderer.render(scene, cam); st.dirty = false; }
      if ((moving || st.drag) && visible && !document.hidden) raf = requestAnimationFrame(frame); else run = 0;
    }
    /* the cloth follows the turn: it swings out, trails, and settles when the figure stops */
    const sw = { yaw: null, w: 0, calm: 0, cost: 0, every: 1, n: 0, owed: 0 }; let hanging = 0;
    function sway(dt) {
      if (dt <= 0 || !sw.every) return false; sw.owed += dt; if (++sw.n % sw.every) return true; dt = Math.min(0.05, sw.owed); sw.owed = 0; if (sw.yaw == null) sw.yaw = st.yaw; let w = (st.yaw - sw.yaw) / dt; sw.yaw = st.yaw; w = clamp(w, -7, 7); const w1 = sw.w + (w - sw.w) * Math.min(1, dt * 14), a = clamp((w1 - sw.w) / dt, -60, 60); sw.w = w1;
      if (Math.abs(w1) < 0.02 && sw.calm > 0.5) return false;
      const t0 = performance.now(); cloth.step(Math.min(dt, 1 / 30), { sub: dt > 0.024 ? 6 : 4, w: w1, a, drag: Math.abs(w1) < 0.05 ? 1.8 : 1 }); cloth.write();
      /* the cloth gets at most about a third of the time there is for a frame: every other frame if it needs more, and it hangs still if it needs far more */
      sw.cost += (performance.now() - t0 - sw.cost) * 0.12; if (sw.every === 1 && sw.cost > 9) { sw.every = 2; sw.cost = 6; } else if (sw.every === 2 && sw.cost > 15) sw.every = 0; sw.calm = cloth.speed < 0.5 && Math.abs(w1) < 0.02 ? sw.calm + dt : 0; if (sw.calm > 0.5) cloth.v.fill(0); return true;
    }
    const kick = () => { st.dirty = true; if (!raf && !disposed && !perf.busy) { last = performance.now(); run = 0; raf = requestAnimationFrame(frame); } };

    /* speed. The viewer times its own frames while the model is moving. When the device cannot keep up it steps the picture
       down (fewer pixels first, then no cast shadow) and remembers the step for this kind of device for a week. A step that
       buys no speed is undone: the screen is being held back by something else (a battery saver caps phones at 30 frames a
       second), not by the picture. Somebody who chose a Graphics level by hand keeps exactly that. */
    const TIERS = [[1, true], [0.8, true], [0.64, false], [0.5, false]], LAST = TIERS.length - 1, SLOW = 36, WEEK = 6048e5;      // [pixel ratio ×, sun shadow]; SLOW: ms a frame, so a steady 30 a second is left alone
    const KEY = 'ft.3d.step.' + (R.device || 'any'), perf = { tier: 0, ms: 0, p90: 0, buf: [], sum: 0, skip: 5, bad: 0, probe: false, from: 0, ref: 0, lock: !!R.userChoice || opt.adapt === false, busy: false };
    let run = 0, meter = null, lastSpec = null, builtLight = false;
    const light = () => lite || perf.tier >= 2;                       // the two lightest steps also use a coarser mesh and smaller textures
    const shadowOn = () => TIERS[perf.tier][1] && !lite;
    function setTier(t, keep) {
      perf.tier = clamp(t | 0, 0, LAST); renderer.setPixelRatio(Math.max(0.5, baseDpr * TIERS[perf.tier][0]));
      key.castShadow = shadowOn(); floor.visible = key.castShadow; perf.buf = []; perf.sum = 0; perf.skip = 5; fit();
      if (keep) { try { localStorage.setItem(KEY, JSON.stringify({ t: perf.tier, at: Date.now() })); } catch {} }
      el.dispatchEvent(new CustomEvent('v3d:quality', { detail: info() })); show();
      return lastSpec && light() !== builtLight ? setSpec(lastSpec) : Promise.resolve();
    }
    function sample(ms) {
      if (perf.busy || hanging) { perf.buf = []; perf.sum = 0; return; } if (perf.skip) { perf.skip--; return; }
      perf.buf.push(ms); perf.sum += ms; if (perf.buf.length < 30 && (perf.sum < 1500 || perf.buf.length < 4)) return;     // a reading: 30 frames, or a second and a half on a device that is crawling
      const b = perf.buf.sort((x, y) => x - y), med = b[b.length >> 1]; perf.ms = med; perf.p90 = b[Math.floor(b.length * 0.9)]; perf.buf = []; perf.sum = 0; show();
      if (perf.lock) return;
      if (perf.probe) {
        if (med < perf.ref * 0.88) { perf.probe = false; setTier(perf.tier, true); }           // the step bought speed: keep it
        else if (perf.tier < LAST) setTier(perf.tier + 1);                                     // no change yet: frame times move in whole screen refreshes, so try one more
        else { perf.probe = false; perf.lock = true; setTier(perf.from); }                     // nothing helped: not the picture's doing
        return;
      }
      if (med <= SLOW) { perf.bad = 0; return; }
      if (++perf.bad < 2) return; perf.bad = 0;
      if (perf.tier === LAST) { perf.lock = true; return; }
      perf.probe = true; perf.from = perf.tier; perf.ref = med; setTier(perf.tier + 1);
    }
    function info() {
      const gl = renderer.getContext(), dbg = gl.getExtension('WEBGL_debug_renderer_info'), size = renderer.getDrawingBufferSize(new THREE.Vector2());
      return { step: perf.tier, steps: TIERS.length, pixelRatio: +renderer.getPixelRatio().toFixed(2), shadows: shadowOn(), ms: +perf.ms.toFixed(1), p90: +perf.p90.toFixed(1), fps: perf.ms ? Math.round(1000 / perf.ms) : 0,
        width: size.x, height: size.y, triangles: renderer.info.render.triangles, calls: renderer.info.render.calls, gpu: String(gl.getParameter(dbg ? dbg.UNMASKED_RENDERER_WEBGL : gl.RENDERER) || ''), fixed: perf.lock };
    }
    function show() {
      if (!meter) return; const i = info();
      meter.textContent = `${i.fps || '–'} fps  ${i.ms || '–'} ms (slow frames ${i.p90 || '–'})\nstep ${i.step + 1}/${i.steps}  ${i.width}×${i.height}  shadow ${i.shadows ? 'on' : 'off'}\n${(i.triangles / 1000).toFixed(1)}k triangles, ${i.calls} draws${i.fixed ? '\nquality fixed' : ''}`;
    }
    /* Turn the model for `seconds` at every step and time each one. Returns what a person would see on this device. */
    async function benchmark(seconds = 3) {
      const was = { tier: perf.tier, lock: perf.lock, yaw: st.yaw, spin: st.spin }, out = [];
      perf.busy = true; perf.lock = true; cancelAnimationFrame(raf); raf = 0;
      for (let t = 0; t <= LAST && !disposed; t++) {
        await setTier(t);
        const gaps = await new Promise(done => {
          const g = []; let prev = 0, t0 = 0;
          const loop = now => { if (disposed) return done(g); if (!t0) t0 = now; else g.push(now - prev); prev = now; st.yaw += 0.02; place(); renderer.render(scene, cam); if (now - t0 < seconds * 1000) requestAnimationFrame(loop); else done(g); };
          requestAnimationFrame(loop);
        });
        let warm = 0; const b = gaps.filter(g => (warm += g) > 450).sort((x, y) => x - y), med = b[b.length >> 1] || 0, i = info();
        out.push({ step: t + 1, pixelRatio: i.pixelRatio, width: i.width, height: i.height, shadows: i.shadows, ms: +med.toFixed(1), p90: +(b[Math.floor(b.length * 0.9)] || 0).toFixed(1), fps: med ? Math.round(1000 / med) : 0, frames: b.length });
      }
      perf.busy = false; perf.lock = was.lock; st.yaw = was.yaw; st.spin = was.spin; if (!disposed) { await setTier(was.tier); kick(); }
      const i = info(); return { steps: out, gpu: i.gpu, triangles: i.triangles, calls: i.calls, slow: SLOW };
    }
    /* pointer: drag to turn, drag up/down to tilt (or to move along the body when zoomed), pinch or wheel to zoom */
    const pts = new Map(); let pinch = 0, moved = 0;
    cv.addEventListener('pointerdown', e => { cv.setPointerCapture(e.pointerId); pts.set(e.pointerId, [e.clientX, e.clientY, performance.now()]); st.drag = true; st.vy = 0; target = null; moved = 0; if (pts.size === 2) { const [a, b] = [...pts.values()]; pinch = Math.hypot(a[0] - b[0], a[1] - b[1]) / st.zoom; } el.classList.add('grabbing'); kick(); });
    cv.addEventListener('pointermove', e => {
      const p = pts.get(e.pointerId); if (!p) return; const dx = e.clientX - p[0], dy = e.clientY - p[1], now = performance.now(), dt = Math.max(1, now - p[2]); pts.set(e.pointerId, [e.clientX, e.clientY, now]);
      if (pts.size === 1) { st.yaw += dx * 0.009; st.vy = dx * 0.009 / dt; moved += Math.abs(dx) + Math.abs(dy); if (st.zoom > 1.12) st.ty = clamp(st.ty + dy * 0.02 / st.zoom, 1.2, 9.6); else st.pitch = clamp(st.pitch + dy * 0.004, -0.12, 0.5); }
      else if (pts.size === 2 && pinch) { const [a, b] = [...pts.values()]; st.zoom = clamp(Math.hypot(a[0] - b[0], a[1] - b[1]) / pinch, 1, 2.6); }
      kick();
    });
    const up = e => { pts.delete(e.pointerId); if (!pts.size) { st.drag = false; el.classList.remove('grabbing'); if (moved > 6) el.dispatchEvent(new CustomEvent('v3d:turned')); } pinch = 0; kick(); };
    cv.addEventListener('pointerup', up); cv.addEventListener('pointercancel', up);
    cv.addEventListener('wheel', e => { if (!e.ctrlKey && Math.abs(e.deltaY) < 4) return; e.preventDefault(); st.zoom = clamp(st.zoom * (e.deltaY < 0 ? 1.08 : 0.926), 1, 2.6); kick(); }, { passive: false });
    cv.addEventListener('dblclick', () => { st.zoom = st.zoom > 1.2 ? 1 : 1.9; st.ty = 7.4; kick(); });
    cv.tabIndex = 0;
    cv.addEventListener('keydown', e => { if (e.key === 'ArrowLeft') st.yaw -= 0.2; else if (e.key === 'ArrowRight') st.yaw += 0.2; else if (e.key === '+' || e.key === '=') st.zoom = clamp(st.zoom * 1.15, 1, 2.6); else if (e.key === '-') st.zoom = clamp(st.zoom / 1.15, 1, 2.6); else return; e.preventDefault(); kick(); });

    function disposeGarment(g) { if (!g) return; pivot.remove(g.group); g.group.traverse(o => { if (o.geometry) o.geometry.dispose(); }); for (const m of g.mats) m.dispose(); for (const t of g.texs) t.dispose(); }

    async function setSpec(spec) {
      const my = ++token, lo = light(); lastSpec = spec;
      const f = wantForm || E.formOf(spec), body = man && man.userData.form === f ? man : await figure(manMat, f, { tone, lite: lo }); if (my !== token || disposed) return; const field = window.FTDrape && body.userData.field;
      const built = await buildGarment(spec, { form: f, live: !!field, seg: lo ? 16 : phone ? 22 : 28, texScale: lo ? 1 : phone ? 1.25 : 1.5, lite, aniso: renderer.capabilities.getMaxAnisotropy(), alive: () => my === token && !disposed });
      if (!built) return;
      const { group, mats, texs } = built;
      cloth = null; sw.yaw = null; sw.w = 0; sw.calm = 1; sw.n = sw.owed = 0;
      if (field) { cloth = new window.FTDrape.Cloth(built, field, { frame: { B, S, CX, FLOOR }, up: lo ? 1 : 2 }); const c = cloth; cloth = null; hanging++; const ok = await c.hang(lo ? 60 : 90, () => my === token && !disposed); hanging--; if (!ok) { disposeBuilt(built); return; } cloth = c; cloth.write(); built.relay(); sw.yaw = null; }
      const old = garment; garment = { group, mats, texs }; setMan(body); if (field) clothe(man, built.parts); { const h = man.children.find(c => c.userData.kind === 'hands'), w = built.parts.find(p => p.part.depth === 'drape')?.part.rows.find(r => r[0] >= 640); if (h) h.visible = !(w && w[2] - CX > 272); let v = man.children.find(c => c.userData.kind === 'vest'); if (built.model.bottom && !v && man.userData.field) { v = vest(man, f); man.add(v); } if (v) v.visible = !!built.model.bottom; } pivot.add(group); disposeGarment(old);
      builtLight = lo; perf.skip = 5; perf.buf = []; perf.sum = 0;    // the first frames with a new garment upload its textures: not a fair reading
      el.classList.add('ready'); kick();
    }

    const api = {
      el, tones: TONES, get tone() { return tone; }, get form() { return man ? man.userData.form : wantForm || 'man'; },
      /** show the design on the other mannequin ('woman' | 'man'); null goes back to the one saved with the design */
      setForm(f) { wantForm = BODY[f] ? f : null; return lastSpec ? setSpec(lastSpec) : Promise.resolve(); },
      setSpec: spec => setSpec(spec).catch(e => { console.warn('Fashion Teller 3D:', e); el.dispatchEvent(new CustomEvent('v3d:error')); }),
      face(side) { st.spin = false; st.vy = 0; const want = side === 'back' ? Math.PI : side === 'side' ? Math.PI / 2 : 0; const k = Math.round((st.yaw - want) / (Math.PI * 2)); target = { yaw: want + k * Math.PI * 2 }; kick(); },
      spin(on) { st.spin = on ?? !st.spin; if (st.spin) target = null; kick(); return st.spin; },
      get spinning() { return st.spin; },
      zoom(z) { st.zoom = clamp(z, 1, 2.6); kick(); },
      setTone(i) { tone = clamp(i | 0, 0, TONES.length - 1); try { localStorage.setItem('ft.tone', String(tone)); } catch {} skinOn(manMat, api.form, tone).catch(() => manMat.color.set(TONES[tone][1])).then(kick); },
      resize: fit, info, benchmark,
      get step() { return perf.tier; }, setStep(t, lock = true) { perf.probe = false; perf.lock = lock; setTier(t); kick(); },
      /** a picture from one side, without moving what is on the screen for good */
      still(yaw, type = 'image/webp') { const was = [st.yaw, st.pitch, target]; st.yaw = yaw; st.pitch = 0.02; target = null; if (garment) { place(); renderer.render(scene, cam); } const u = garment ? cv.toDataURL(type, 0.9) : null; [st.yaw, st.pitch, target] = was; st.dirty = true; return u; },
      snapshot(type = 'image/png') { place(); renderer.render(scene, cam); return cv.toDataURL(type, 0.92); },
      dispose() { disposed = true; meter?.remove(); cancelAnimationFrame(raf); ro.disconnect(); io.disconnect(); disposeGarment(garment); man?.traverse(o => { if (o.geometry) o.geometry.dispose(); if (o.userData.own) o.material.dispose(); }); manMat.map?.dispose(); manMat.bumpMap?.dispose(); manMat.dispose(); scene.environment?.dispose(); renderer.dispose(); cv.remove(); },
    };
    try { if (/[?&]fps=1/.test(location.search)) sessionStorage.setItem('ft.fps', '1'); else if (/[?&]fps=0/.test(location.search)) sessionStorage.removeItem('ft.fps'); if (opt.meter ?? !!sessionStorage.getItem('ft.fps')) { meter = document.createElement('pre'); meter.className = 'v3d-meter'; meter.setAttribute('aria-hidden', 'true'); el.appendChild(meter); } } catch {}
    if (!perf.lock) { try { const k = JSON.parse(localStorage.getItem(KEY) || 'null'); if (k && k.t > 0 && Date.now() - k.at < WEEK) setTier(k.t); } catch {} }
    if (opt.spec) await api.setSpec(opt.spec);
    show(); kick();
    return api;
  }

  /* kit: the pieces the try-on builds on (same garment, same body, its own camera and motion) */
  const kit = { picTex, limbs, load, three: () => THREE, buildGarment, disposeBuilt, buildMannequin, figure, softEnv, weld, body: f => BODY[f] || BODY.man, base: BASE, frame: { W, H, CX, B, ARM, S, FLOOR } };
  window.FT3D = { supported, mount, load, TONES, kit };
})();
