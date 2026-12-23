/**
 * Fashion Teller blend: makes the garment part of the picture instead of something laid on top of it.
 *
 *   FTBlend.segmenter(track)   tells hair, face, skin and clothes apart in every frame. Google's selfie multiclass model, run in
 *                              the browser like the body tracker: nothing leaves the device.
 *   FTBlend.create(fit parts)  puts one frame together on the graphics card:
 *                                - what the wearer already has on is taken away where the garment replaces it, and what was
 *                                  behind it (the room, or their own arms and neck) is put back
 *                                - hair, face and hands stay in front of the cloth, along their real edges
 *                                - the light and shade that fell on their own clothes falls on the garment, and if those clothes
 *                                  were plain, their creases too: real folds that move with the body
 *                                - a soft shadow where cloth meets skin; the picture's own grain and sharpness on the cloth
 *
 * Everything degrades one step at a time: without the model the garment is drawn as before, from the body points alone.
 */
(() => {
  const N = 256, MODEL = '/assets/vendor/mediapipe/selfie_multiclass_256x256.tflite', clamp = (v, a, b) => Math.max(a, Math.min(b, v)), lerp = (a, b, t) => a + (b - a) * t;
  const lin = v => { v /= 255; return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };

  /* ───────── hair, face, skin, clothes ───────── */
  let shared = null;
  function segmenter(track, o = {}) {
    if (shared) return shared;
    const boot = (async () => {
      const buf = new Uint8Array(await (await fetch(MODEL)).arrayBuffer()), { mp, files } = track, make = delegate => mp.ImageSegmenter.createFromOptions(files, { baseOptions: { modelAssetBuffer: buf.slice(), delegate }, runningMode: 'IMAGE', outputCategoryMask: false, outputConfidenceMasks: true });
      let sg, delegate = track.delegate; try { sg = await make(delegate); } catch (e) { if (delegate === 'CPU') throw e; delegate = 'CPU'; sg = await make('CPU'); }
      const c = document.createElement('canvas'); c.width = c.height = N; const x = c.getContext('2d', { willReadFrequently: delegate === 'CPU' }), out = new Uint8Array(N * N * 4), acc = new Float32Array(N * N * 4); let box = null, fresh = true, at = -1e9;
      /* the part of the picture that is looked at: a square round the person, kept still until they move out of it, so the edges do not shimmer */
      const frameFor = (lm, w, h) => {
        if (!lm) return { x: 0, y: 0, w, h };
        let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9; for (let i = 0; i < 33; i++) { if ((lm[i].visibility ?? 1) < 0.3) continue; x0 = Math.min(x0, lm[i].x * w); x1 = Math.max(x1, lm[i].x * w); y0 = Math.min(y0, lm[i].y * h); y1 = Math.max(y1, lm[i].y * h); }
        const sw = Math.hypot((lm[11].x - lm[12].x) * w, (lm[11].y - lm[12].y) * h), pad = Math.max(sw * 0.75, (y1 - y0) * 0.1); x0 = Math.max(0, x0 - pad); x1 = Math.min(w, x1 + pad); y0 = Math.max(0, Math.min(y0, lm[0].y * h - sw * 0.6) - pad * 0.7); y1 = Math.min(h, y1 + pad * 0.8);
        const s = Math.max(x1 - x0, y1 - y0), bw = Math.min(w, s), bh = Math.min(h, s), cx = clamp((x0 + x1) / 2, bw / 2, w - bw / 2), cy = clamp((y0 + y1) / 2, bh / 2, h - bh / 2); return { x: cx - bw / 2, y: cy - bh / 2, w: bw, h: bh, need: [x0, y0, x1, y1] };
      };
      return {
        delegate, ms: 0, N,
        /** the frame as four soft masks (hair, skin, face, clothes) packed into one picture, with the part of the frame they cover */
        run(el, w, h, lm, opt = {}) {
          const t0 = performance.now(), f = frameFor(lm, w, h);
          if (!box || opt.still || !f.need || f.need[0] < box.x - 1 || f.need[1] < box.y - 1 || f.need[2] > box.x + box.w + 1 || f.need[3] > box.y + box.h + 1 || f.w < box.w * 0.72 || box.fw !== w || box.fh !== h) { box = { ...f, fw: w, fh: h }; fresh = true; }
          x.drawImage(el, box.x, box.y, box.w, box.h, 0, 0, N, N); const r = sg.segment(c), M = r.confidenceMasks; if (!M || M.length < 6) return null;
          const A = M.map(m => m.getAsFloat32Array()), gap = t0 - at, sm = opt.still || fresh ? 1 : clamp(0.5 + gap / 260, 0.5, 1),          // steadied over a few frames when they come fast; taken as they are when they come slowly
            y1 = lm ? ((lm[11].y + lm[12].y) / 2 * h - box.y) / box.h : 0;
          for (let i = 0, j = 0; i < N * N; i++, j += 4) {
            const up = (i / N | 0) / N < y1 + 0.02, hair = A[1][i], skin = A[2][i], face = A[3][i] + (up ? A[5][i] : 0), cl = A[4][i] + (up ? 0 : A[5][i]);          // glasses and earrings belong to the face; a bag strap or a watch goes with the clothes
            acc[j] += (hair - acc[j]) * sm; acc[j + 1] += (skin - acc[j + 1]) * sm; acc[j + 2] += (face - acc[j + 2]) * sm; acc[j + 3] += (cl - acc[j + 3]) * sm;
            out[j] = acc[j] * 255; out[j + 1] = acc[j + 1] * 255; out[j + 2] = acc[j + 2] * 255; out[j + 3] = acc[j + 3] * 255;
          }
          for (const m of M) { try { m.close(); } catch {} } fresh = false; at = t0; const ms = performance.now() - t0; this.ms = this.ms ? this.ms * 0.8 + ms * 0.2 : ms;
          return opt.still ? this.closer(el, lm, h) : { a: out, w: N, h: N, box };
        },
        /** a photo holds still, so it gets a second, closer look: four overlapping quarters, put together into masks with twice the detail */
        closer(el, lm, h) {
          const n2 = N * 2, k = 0.62, big = new Float32Array(n2 * n2 * 4), wt = new Float32Array(n2 * n2), y1 = lm ? ((lm[11].y + lm[12].y) / 2 * h - box.y) / box.h : 0;
          for (const oy of [0, 1 - k]) for (const ox of [0, 1 - k]) {
            x.drawImage(el, box.x + ox * box.w, box.y + oy * box.h, box.w * k, box.h * k, 0, 0, N, N); const r = sg.segment(c), M = r.confidenceMasks; if (!M || M.length < 6) continue; const A = M.map(m => m.getAsFloat32Array()), x0 = Math.ceil(ox * n2), y0 = Math.ceil(oy * n2), s = Math.floor(k * n2);
            for (let j = 0; j < s && y0 + j < n2; j++) for (let i = 0; i < s && x0 + i < n2; i++) {
              const fx = Math.min(N - 1.001, (x0 + i + 0.5 - ox * n2) / (k * n2) * N - 0.5), fy = Math.min(N - 1.001, (y0 + j + 0.5 - oy * n2) / (k * n2) * N - 0.5), a = Math.max(0, fx | 0), b = Math.max(0, fy | 0), u = Math.max(0, fx - a), v = Math.max(0, fy - b), q = b * N + a, t = e => (A[e][q] * (1 - u) + A[e][q + 1] * u) * (1 - v) + (A[e][q + N] * (1 - u) + A[e][q + N + 1] * u) * v;
              const w = Math.min(1, Math.min(ox ? i : s, ox ? s : s - i, oy ? j : s, oy ? s : s - j) / (N * 0.12)) + 1e-3, p = (y0 + j) * n2 + x0 + i, up = (y0 + j) / n2 < y1 + 0.02, ot = t(5); wt[p] += w; big[p * 4] += t(1) * w; big[p * 4 + 1] += t(2) * w; big[p * 4 + 2] += (t(3) + (up ? ot : 0)) * w; big[p * 4 + 3] += (t(4) + (up ? 0 : ot)) * w;
            }
            for (const m of M) { try { m.close(); } catch {} }
          }
          const o2 = new Uint8Array(n2 * n2 * 4); for (let j = 0; j < n2; j++) for (let i = 0; i < n2; i++) { const p = j * n2 + i, q = (j >> 1) * N + (i >> 1), w = wt[p]; for (let e = 0; e < 4; e++) { const f = acc[q * 4 + e]; o2[p * 4 + e] = 255 * (w ? f * 0.3 + big[p * 4 + e] / w * 0.7 : f); } } return { a: o2, w: n2, h: n2, box };
        },
        reset() { box = null; fresh = true; },
        close() { try { sg.close(); } catch {} shared = null; },
      };
    })();
    shared = boot; boot.catch(() => { shared = null; }); return boot;
  }

  /* ───────── what the picture says about light, skin and the clothes being worn (read once in a while, from a small copy) ───────── */
  const rd = document.createElement('canvas'); rd.width = rd.height = 64; const rx = rd.getContext('2d', { willReadFrequently: true });
  function look(media, seg) {
    const b = seg.box; rx.drawImage(media, b.x, b.y, b.w, b.h, 0, 0, 64, 64); const d = rx.getImageData(0, 0, 64, 64).data, a = seg.a, k = seg.w / 64, L = new Float32Array(4096), C = new Float32Array(4096), sk = [], cl = []; let bg = [0, 0, 0, 0];
    for (let j = 0; j < 64; j++) for (let i = 0; i < 64; i++) {
      const p = j * 64 + i, q = p * 4, m = ((j * k + k / 2 | 0) * seg.w + (i * k + k / 2 | 0)) * 4, r = lin(d[q]), g = lin(d[q + 1]), bl = lin(d[q + 2]), l = 0.2126 * r + 0.7152 * g + 0.0722 * bl; L[p] = l; C[p] = a[m + 3] / 255;
      if (a[m + 2] > 200 || (a[m + 1] > 215)) sk.push([l, r, g, bl, a[m + 2] > 200 ? 1 : 0]); if (a[m + 3] > 220) cl.push([l, r, g, bl, i / 63 - 0.5, j / 63 - 0.5]); if (a[m] + a[m + 1] + a[m + 2] + a[m + 3] < 12) { bg[0] += r; bg[1] += g; bg[2] += bl; bg[3]++; }
    }
    const mid = (v, lo, hi) => { v.sort((p, q) => p[0] - q[0]); const s = v.slice(v.length * lo | 0, Math.max(1, v.length * hi | 0)), n = s.length || 1, o = [0, 0, 0, 0]; for (const t of s) for (let e = 0; e < 4; e++) o[e] += t[e] / n; return o; };
    const out = { skin: null, cloth: null, busy: 1, side: 0, bg: bg[3] > 60 ? bg.slice(0, 3).map(v => v / bg[3]) : null };
    if (sk.length > 12) out.skin = mid(sk, 0.2, 0.6);
    if (cl.length > 40) {
      /* how busy the wearer's own clothes are: a print would show through as stains, so its shading is trusted less */
      let v = 0, n = 0; for (let j = 1; j < 63; j++) for (let i = 1; i < 63; i++) { const p = j * 64 + i; if (C[p] < 0.92 || C[p - 1] < 0.92 || C[p + 1] < 0.92 || C[p - 64] < 0.92 || C[p + 64] < 0.92) continue; const m = (L[p - 1] + L[p + 1] + L[p - 64] + L[p + 64]) / 4; v += Math.abs(L[p] - m) / (m + 0.02); n++; }
      out.busy = n > 30 ? clamp((v / n - 0.05) / 0.16, 0, 1) : 1; const m = mid(cl, 0.1, 0.9); out.cloth = m;
      let sx = 0, sxx = 0; for (const c of cl) { sx += c[4] * (c[0] / (m[0] + 1e-4) - 1); sxx += c[4] * c[4]; } out.side = clamp(sx / (sxx || 1) * 1.1, -1, 1);
    }
    return out;
  }

  /* ───────── which cloth is which ─────────
   * The model says "clothes". For a new top to replace the old top and leave the trousers, they have to be told apart. Three regions
   * grow at the same time from where the body says they must be (arms and chest, legs, feet), quickly over cloth of their own colours and
   * slowly across an edge, until they meet. Returns r: top, g: trousers or skirt, b: shoes, a: where trousers go on behind a long top. */
  const pc = document.createElement('canvas'), px = pc.getContext('2d', { willReadFrequently: true });
  function parts(media, seg, lm, W, H, still) {
    const G = still ? 256 : 128, b = seg.box, n = G * G, k = seg.w / G; if (pc.width !== G) { pc.width = pc.height = G; } px.imageSmoothingQuality = 'high'; px.drawImage(media, b.x, b.y, b.w, b.h, 0, 0, G, G); const d = px.getImageData(0, 0, G, G).data, C = new Float32Array(n), L = new Uint8Array(n), cost = new Float32Array(n).fill(1e9), out = new Uint8Array(n * 4);
    for (let j = 0; j < G; j++) for (let i = 0; i < G; i++) C[j * G + i] = seg.a[((j * k + k / 2 | 0) * seg.w + (i * k + k / 2 | 0)) * 4 + 3] / 255;
    const P = i => [(lm[i].x * W - b.x) / b.w * G, (lm[i].y * H - b.y) / b.h * G, lm[i].visibility ?? 1], S = [11, 12].map(P), HP = [23, 24].map(P), sw = Math.max(4, Math.hypot(S[0][0] - S[1][0], S[0][1] - S[1][1]), Math.hypot(HP[0][0] - HP[1][0], HP[0][1] - HP[1][1]) * 1.5), pal = [[], [], [], []], seeds = [[], [], [], []];
    const line = (lab, p, q, t0, t1, rad) => { if (Math.min(p[2], q[2]) < 0.35) return; const m = Math.ceil(Math.hypot(q[0] - p[0], q[1] - p[1]) * (t1 - t0) / 1.5) + 1, R = Math.max(1, rad * sw); for (let e = 0; e <= m; e++) { const t = t0 + (t1 - t0) * e / m, cx = p[0] + (q[0] - p[0]) * t, cy = p[1] + (q[1] - p[1]) * t; for (let y = Math.max(0, cy - R | 0); y <= Math.min(G - 1, cy + R); y++) for (let x = Math.max(0, cx - R | 0); x <= Math.min(G - 1, cx + R); x++) { const o = y * G + x; if (C[o] > 0.8 && !L[o] && (x - cx) ** 2 + (y - cy) ** 2 <= R * R) { L[o] = lab; seeds[lab].push(o); } } } };
    const [E0, E1, W0, W1, K0, K1, A0, A1, T0, T1, Q0, Q1] = [13, 14, 15, 16, 25, 26, 27, 28, 31, 32, 29, 30].map(P), mS = [(S[0][0] + S[1][0]) / 2, (S[0][1] + S[1][1]) / 2, 1], mH = [(HP[0][0] + HP[1][0]) / 2, (HP[0][1] + HP[1][1]) / 2, Math.min(HP[0][2], HP[1][2])];
    line(3, A0, T0, 0.25, 0.9, 0.05); line(3, A1, T1, 0.25, 0.9, 0.05); line(3, Q0, T0, 0, 0.6, 0.04); line(3, Q1, T1, 0, 0.6, 0.04);
    line(1, S[0], E0, 0.1, 1, 0.08); line(1, S[1], E1, 0.1, 1, 0.08); line(1, E0, W0, 0, 0.7, 0.05); line(1, E1, W1, 0, 0.7, 0.05); const nArm = seeds[1].length; line(1, mS, mH[2] > 0.35 ? mH : [mS[0], mS[1] + sw * 1.3, 1], 0.06, 0.36, 0.22);
    line(2, HP[0], K0, 0.6, 1, 0.09); line(2, HP[1], K1, 0.6, 1, 0.09); line(2, K0, A0, 0, 0.7, 0.06); line(2, K1, A1, 0, 0.7, 0.06);
    const col = o => [d[o * 4] / 255, d[o * 4 + 1] / 255, d[o * 4 + 2] / 255], dc = (a, c) => Math.hypot(a[0] - c[0], a[1] - c[1], a[2] - c[2]);
    const means = v => { if (!v.length) return []; const st = Math.max(1, v.length / 240), q = []; for (let i = 0; i < v.length; i += st) q.push(col(v[i | 0])); let m = [q[0], q[q.length >> 1], q[q.length - 1]]; for (let t = 0; t < 6; t++) { const a = m.map(() => [0, 0, 0, 0]); for (const c of q) { let bi = 0, bd = 9; m.forEach((e, i) => { const x = dc(c, e); if (x < bd) { bd = x; bi = i; } }); a[bi][0] += c[0]; a[bi][1] += c[1]; a[bi][2] += c[2]; a[bi][3]++; } m = m.map((e, i) => (a[i][3] ? [a[i][0] / a[i][3], a[i][1] / a[i][3], a[i][2] / a[i][3]] : e)); } return m; };
    const pd = (l, c) => { let m = 9; for (const e of pal[l]) m = Math.min(m, dc(c, e)); return m; };
    pal[1] = means(seeds[1]);
    /* a long robe covers the legs as well: there is cloth of the top's own colours between the knees, too */
    if (seeds[2].length && pal[1].length) { let same = 0; for (const o of seeds[2]) if (pd(1, col(o)) < 0.09) same++; if (same > seeds[2].length * 0.7) { const mx = (K0[0] + K1[0]) / 2, my = (K0[1] + K1[1]) / 2; let f = 0, t = 0; for (let y = -3; y <= 3; y++) { const o = Math.round(my + y * sw * 0.05) * G + Math.round(mx); if (o >= 0 && o < n) { t++; if (C[o] > 0.7) f++; } } if (f > t * 0.6 && Math.abs(K0[0] - K1[0]) > sw * 0.18) { for (const o of seeds[2]) L[o] = 1; seeds[1].push(...seeds[2]); seeds[2] = []; } } }
    pal[2] = means(seeds[2]);
    /* a waistband high on the chest line, a hem over the shoe: a start in the wrong place goes to the piece whose colour it has */
    const ref = means(seeds[1].filter(o => (o / G | 0) < mS[1] + (mH[1] - mS[1]) * 0.25)), far = c => ref.every(e => dc(c, e) > 0.10);          // the colour at the shoulders: certainly the top
    if (pal[2].length) for (const l of [1, 3]) { const stay = []; seeds[l].forEach((o, k) => { const c = col(o), y = o / G | 0; if ((l === 3 || k >= nArm) && pd(2, c) < 0.10 && ((l === 3 && (y < Math.min(A0[1], A1[1]) + sw * 0.12 || pd(2, c) < 0.045)) || (y > mS[1] + (mH[1] - mS[1]) * 0.2 && far(c) && pd(2, c) < 0.06))) { L[o] = 2; seeds[2].push(o); } else stay.push(o); }); if (l === 3 || stay.length > seeds[l].length * 0.4) seeds[l] = stay; else for (const o of seeds[l]) L[o] = l; }
    if (pal[2].length && mH[2] > 0.35) for (const [p, q] of [[HP[0], K0], [HP[1], K1]]) for (let t = -0.15; t < 0.62; t += 0.02) { const x = Math.round(p[0] + (q[0] - p[0]) * t), y = Math.round(p[1] + (q[1] - p[1]) * t), o = y * G + x; if (x >= 0 && x < G && y >= 0 && y < G && C[o] > 0.8 && !L[o] && pd(2, col(o)) < 0.08 && pd(1, col(o)) > 0.10) { L[o] = 2; seeds[2].push(o); } }
    pal[1] = means(seeds[1]); pal[3] = means(seeds[3]);
    /* grow: a heap of (cost, cell) */
    const hc = [], ho = [], push = (c, o) => { let i = hc.length; hc.push(c); ho.push(o); while (i) { const p = (i - 1) >> 1; if (hc[p] <= c) break; hc[i] = hc[p]; ho[i] = ho[p]; i = p; } hc[i] = c; ho[i] = o; }, pop = () => { const o = ho[0], c = hc.pop(), q = ho.pop(), m = hc.length; if (m) { let i = 0; for (;;) { let j = i * 2 + 1; if (j >= m) break; if (j + 1 < m && hc[j + 1] < hc[j]) j++; if (hc[j] >= c) break; hc[i] = hc[j]; ho[i] = ho[j]; i = j; } hc[i] = c; ho[i] = q; } return o; };
    for (const l of [1, 2, 3]) for (const o of seeds[l]) { cost[o] = 0; push(0, o); } const done = new Uint8Array(n);
    while (hc.length) { const o = pop(); if (done[o]) continue; done[o] = 1; const l = L[o], x = o % G, y = o / G | 0, c0 = cost[o]; for (const [i, j] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) { const X = x + i, Y = y + j; if (X < 0 || Y < 0 || X >= G || Y >= G) continue; const q = Y * G + X; if (done[q] || C[q] < 0.25) continue; const a = q * 4, e = o * 4, gr = (Math.abs(d[a] - d[e]) + Math.abs(d[a + 1] - d[e + 1]) + Math.abs(d[a + 2] - d[e + 2])) / 765, cq = col(q), own = pd(l, cq), side = l === 2 && Y < mH[1] - sw * 0.12 ? 3 : l === 1 && Y > mH[1] + sw * 0.35 ? 1.8 : 1, c = c0 + side * 0.006 * 128 / G + gr * 1.1 + own * 0.8 * 128 / G * (own > 0.05 ? 1 : 0.3); if (c < cost[q]) { cost[q] = c; L[q] = l; push(c, q); } } }
    /* the old trousers' hem lying on the shoe belongs to the trousers: it has their colour and sits above the sole */
    if (pal[2].length && seeds[3].length) { const own3 = pal[3].filter(c => pd(2, c) > 0.12); if (own3.length) for (let o = 0; o < n; o++) if (L[o] === 3 && done[o] && (o / G | 0) < Math.max(A0[1], A1[1]) + sw * 0.3) { const c = col(o); let m = 9; for (const e of own3) m = Math.min(m, dc(c, e)); if (pd(2, c) < 0.11 && pd(2, c) < m * 0.6) L[o] = 2; } }
    for (let o = 0; o < n; o++) { const a = o * 4, l = C[o] >= 0.25 && done[o] ? L[o] : 0; out[a] = l === 1 ? 255 : 0; out[a + 1] = l === 2 ? 255 : 0; out[a + 2] = l === 3 ? 255 : 0; }
    /* trousers behind a long top: from the hips straight down to where their edge comes out below it */
    if (seeds[2].length && mH[2] > 0.35) {
      for (const [hp, kn, sd] of [[HP[0], K0, Math.sign(HP[0][0] - HP[1][0]) || 1], [HP[1], K1, Math.sign(HP[1][0] - HP[0][0]) || -1]]) {
        const ax = y => hp[0] + (kn[0] - hp[0]) * clamp((y - hp[1]) / Math.max(1, kn[1] - hp[1]), 0, 1.4), y0 = Math.max(0, Math.round(mH[1] - sw * 0.42)), y1 = Math.min(G - 1, Math.round(kn[1] + (kn[1] - hp[1]) * 0.7)), xh = hp[0] + sd * Math.max(Math.abs(HP[0][0] - HP[1][0]) * 0.42, sw * 0.13); let yR = -1, xR = 0;
        for (let y = Math.round(hp[1]); y <= y1; y++) { let x = Math.round(ax(y)); if (L[y * G + x] !== 2 || !done[y * G + x]) continue; while (x > 0 && x < G - 1 && done[y * G + x + sd] && L[y * G + x + sd] === 2) x += sd; if (done[y * G + x + sd] && L[y * G + x + sd] === 1) continue; yR = y; xR = x; break; }
        if (yR < 0) continue; const cr = hp[1] + sw * 0.16;
        for (let y = y0; y < yR + 2; y++) { const t = clamp((y - hp[1]) / Math.max(1, yR - hp[1]), 0, 1), xo = xh + (xR - xh) * t, xi = y < cr ? mH[0] : ax(y) - sd * sw * 0.15; for (let x = Math.round(Math.min(xo, xi)); x <= Math.round(Math.max(xo, xi)); x++) if (x >= 0 && x < G) out[(y * G + x) * 4 + 3] = 255; }
      }
    }
    /* A dark jacket over white trousers is two colours, not a shadow on the chest. Every cloth being worn is brought to the same brightness
     * before its light and shade are read: r: how much (square root of an eighth), g: 1 well inside one cloth, 0 along the line between two. */
    const even = new Uint8Array(n * 4), cls = new Int8Array(n).fill(-1), lum = c => 0.2126 * lin(c[0] * 255) + 0.7152 * lin(c[1] * 255) + 0.0722 * lin(c[2] * 255), hue = c => { const t = c[0] + c[1] + c[2] + 0.05; return [c[0] / t, c[1] / t]; }, sets = [];
    for (const l of [1, 2, 3]) { const p = means(seeds[l]), of = []; p.forEach(c => { let k = of.find(e => { const a = hue(c), b = hue(sets[e].c), x = lum(c) + 0.01, y = sets[e].l + 0.01; return Math.hypot(a[0] - b[0], a[1] - b[1]) < 0.03 && Math.max(x / y, y / x) < 2.6; }); if (k == null) { k = sets.push({ c, l: lum(c), s: 0, n: 0, m: [] }) - 1; of.push(k); } sets[k].m.push(c); }); for (let o = 0; o < n; o++) if (L[o] === l && done[o] && C[o] > 0.6) { const c = col(o); let bi = -1, bd = 9; for (const k of of) for (const e of sets[k].m) { const x = dc(c, e); if (x < bd) { bd = x; bi = k; } } cls[o] = bi; if (bi >= 0) { sets[bi].s += lum(c); sets[bi].n++; } } }
    let all = 0, an = 0; for (const e of sets) { all += e.s; an += e.n; } all = an ? all / an : 0.2;
    for (let y = 1; y < G - 1; y++) for (let x = 1; x < G - 1; x++) { const o = y * G + x, k = cls[o]; if (k < 0 || sets[k].n < 12) continue; const same = cls[o - 1] === k && cls[o + 1] === k && cls[o - G] === k && cls[o + G] === k; even[o * 4] = 255 * Math.min(1, Math.sqrt(all / (sets[k].s / sets[k].n + 0.002) / 8)); even[o * 4 + 1] = same ? 255 : 0; even[o * 4 + 3] = 255; }
    return { a: out, even, w: G, h: G, n: seeds.map(v => v.length) };
  }

  /* ───────── the room behind the person ─────────
   * Where someone stands, the camera has never seen the wall. fill-worker.js works out what is most likely there, from the parts of the
   * room that can be seen, away from the main thread, so nothing stutters. Here: the small picture and the hole it is asked about. */
  function fillAsk(media, seg, W, H, S) {
    const k0 = S / Math.max(W, H), w0 = Math.max(16, Math.round(W * k0)), h0 = Math.max(16, Math.round(H * k0)), cv = document.createElement('canvas'); cv.width = w0; cv.height = h0; const cx = cv.getContext('2d', { willReadFrequently: true }); cx.imageSmoothingQuality = 'high'; cx.drawImage(media, 0, 0, w0, h0); const d = cx.getImageData(0, 0, w0, h0).data;
    let hole = new Uint8Array(w0 * h0), img = new Float32Array(w0 * h0 * 3); const b = seg.box, grow = Math.max(2, Math.round(S / 64)); let any = 0;
    for (let y = 0; y < h0; y++) for (let x = 0; x < w0; x++) { const p = y * w0 + x; img[p * 3] = d[p * 4]; img[p * 3 + 1] = d[p * 4 + 1]; img[p * 3 + 2] = d[p * 4 + 2]; const u = Math.floor(((x + 0.5) / w0 * W - b.x) / b.w * seg.w), v = Math.floor(((y + 0.5) / h0 * H - b.y) / b.h * seg.h); if (u < 0 || v < 0 || u >= seg.w || v >= seg.h) continue; const q = (v * seg.w + u) * 4; if (seg.a[q] + seg.a[q + 1] + seg.a[q + 2] + seg.a[q + 3] > 34) hole[p] = 1; }
    for (let t = 0; t < grow; t++) { const n = hole.slice(); for (let y = 0; y < h0; y++) for (let x = 0; x < w0; x++) { const p = y * w0 + x; if (!hole[p] && ((x && hole[p - 1]) || (x < w0 - 1 && hole[p + 1]) || (y && hole[p - w0]) || (y < h0 - 1 && hole[p + w0]))) n[p] = 1; } hole = n; }
    for (let p = 0; p < hole.length; p++) any += hole[p]; if (!any || any > hole.length * 0.9) return null;
    return { w: w0, h: h0, img, hole };
  }
  let fw = null, fid = 0; const waiting = new Map();
  function fillMap(ask) {
    if (!ask || !window.Worker) return Promise.resolve(null);
    if (!fw) { fw = new Worker('/assets/js/fill-worker.js'); fw.onmessage = e => { const w = waiting.get(e.data.id); waiting.delete(e.data.id); w && w(e.data.out); }; fw.onerror = () => { for (const w of waiting.values()) w(null); waiting.clear(); }; }
    return new Promise(ok => { const id = ++fid; waiting.set(id, ok); fw.postMessage({ id, ...ask }, [ask.img.buffer, ask.hole.buffer]); });
  }

  /* ───────── the shaders ───────── */
  const VERT = 'varying vec2 vU; void main(){ vU = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }';
  const COMMON = `
    precision highp float; varying vec2 vU; uniform vec2 size;
    vec3 toLin(vec3 c){ return mix(c / 12.92, pow((c + 0.055) / 1.055, vec3(2.4)), step(0.04045, c)); }
    vec3 toSrgb(vec3 c){ c = max(c, 0.0); return mix(c * 12.92, 1.055 * pow(c, vec3(1.0 / 2.4)) - 0.055, step(0.0031308, c)); }
    float luma(vec3 c){ return dot(c, vec3(0.2126, 0.7152, 0.0722)); }
    vec2 segT(vec2 p, vec2 a, vec2 b){ vec2 d = b - a; float t = clamp(dot(p - a, d) / max(dot(d, d), 1e-4), 0.0, 1.0); return vec2(length(p - a - d * t), t); }
    vec2 near(vec2 a, vec2 b){ return a.x < b.x ? a : b; }
    float seg2(vec2 p, vec2 a, vec2 b){ vec2 d = b - a; float t = clamp(dot(p - a, d) / max(dot(d, d), 1e-4), 0.0, 1.0); return length(p - a - d * t); }`;
  /* the masks are small; here they are drawn at the size of the picture, their edges pulled onto the edges in the picture */
  const REFINE = COMMON + `
    uniform sampler2D frame, seg; uniform vec4 box; uniform float has, n1;
    void main(){
      vec2 px = vec2(vU.x, 1.0 - vU.y) * size, s = (px - box.xy) / box.zw; vec2 n = vec2(n1), g = s * n - 0.5, b = floor(g); float lod = max(0.0, log2(box.z / n1));
      vec3 c = textureLod(frame, vU, max(0.0, lod - 1.5)).rgb; vec4 sum = vec4(0.0); float w = 1e-5;
      for (int j = -1; j <= 2; j++) for (int i = -1; i <= 2; i++) {
        vec2 q = (b + vec2(float(i), float(j)) + 0.5) / n; vec2 d = b + vec2(float(i), float(j)) - g; vec2 pq = (box.xy + q * box.zw) / size; vec3 e = textureLod(frame, vec2(pq.x, 1.0 - pq.y), lod).rgb - c;
        float k = exp(-dot(d, d) * 0.55) * (exp(-dot(e, e) * 60.0) + 0.02); sum += texture2D(seg, q) * k; w += k; }
      vec4 m = sum / w; float inb = step(0.0, s.x) * step(s.x, 1.0) * step(0.0, s.y) * step(s.y, 1.0); gl_FragColor = has * inb * smoothstep(0.18, 0.82, m); }`;
  /* the room without the person: known where nobody stands, remembered where someone stood a moment ago */
  const PLATE = COMMON + `
    uniform sampler2D frame, mask, last; uniform float keep, learn;
    void main(){ float p = 0.0; vec2 e = 9.0 / size * max(1.0, max(size.x, size.y) / 900.0); for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) p = max(p, dot(texture2D(mask, vU + vec2(float(i), float(j)) * e), vec4(1.0)));
      float free = (1.0 - smoothstep(0.02, 0.2, p)) * learn; vec3 c = toLin(texture2D(frame, vU).rgb); vec4 l = texture2D(last, vU) * keep; vec3 lc = l.a > 0.01 ? l.rgb / l.a : c;
      vec3 o = mix(lc, mix(lc, c, l.a > 0.5 ? 0.35 : 1.0), free); float a = max(free, l.a * 0.998); gl_FragColor = vec4(o * a, a); }`;
  /* the light on what the wearer has on, kept only where there is cloth */
  const SHADE = COMMON + `
    uniform sampler2D frame, mask, even; uniform vec4 box; uniform float hasEven; void main(){ vec4 m = texture2D(mask, vU); float c = smoothstep(0.75, 0.98, m.a), up = 1.0; if (hasEven > 0.5) { vec4 v = texture2D(even, (vec2(vU.x, 1.0 - vU.y) * size - box.xy) / box.zw); c *= smoothstep(0.55, 0.95, v.g); up = 8.0 * v.r * v.r; } vec2 e = 2.5 / size; c *= smoothstep(0.7, 0.98, min(min(texture2D(mask, vU + vec2(e.x, 0.0)).a, texture2D(mask, vU - vec2(e.x, 0.0)).a), min(texture2D(mask, vU + vec2(0.0, e.y)).a, texture2D(mask, vU - vec2(0.0, e.y)).a)));
      gl_FragColor = vec4(toLin(texture2D(frame, vU).rgb) * up * c, c); }`;
  const LEGS = COMMON + `
    uniform sampler2D frame, mask, part; void main(){ vec4 m = texture2D(mask, vU); float c = smoothstep(0.8, 0.98, m.a) * smoothstep(0.7, 0.98, texture2D(part, vU).g); gl_FragColor = vec4(toLin(texture2D(frame, vU).rgb) * c, c); }`;
  /* the parts, drawn at half the size of the picture with their edges on the picture's edges */
  const PART = COMMON + `
    uniform sampler2D frame, src; uniform vec4 box; uniform float n1;
    void main(){ vec2 px = vec2(vU.x, 1.0 - vU.y) * size, s = (px - box.xy) / box.zw; vec2 g = s * n1 - 0.5, b = floor(g); float lod = max(0.0, log2(box.z / n1)); vec3 c = textureLod(frame, vU, max(0.0, lod - 1.0)).rgb; vec4 sum = vec4(0.0); float w = 1e-5;
      for (int j = -1; j <= 2; j++) for (int i = -1; i <= 2; i++) { vec2 q = (b + vec2(float(i), float(j)) + 0.5) / n1, d = b + vec2(float(i), float(j)) - g, pq = (box.xy + q * box.zw) / size; vec4 t = texture2D(src, q); vec3 e = textureLod(frame, vec2(pq.x, 1.0 - pq.y), lod).rgb - c; float k = exp(-dot(d, d) * 0.45) * (exp(-dot(e, e) * 90.0) + 0.02) * (dot(t.rgb, vec3(1.0)) + 0.02); sum += t * k; w += k; }
      float inb = step(0.0, s.x) * step(s.x, 1.0) * step(0.0, s.y) * step(s.y, 1.0); vec4 o = sum / w; o.a = texture2D(src, s).a; gl_FragColor = inb * smoothstep(0.12, 0.88, o); }`;
  const TONE = COMMON + `
    uniform sampler2D frame, mask; uniform vec3 skin; void main(){ vec4 m = texture2D(mask, vU); float c = smoothstep(0.86, 0.99, m.g) + 0.35 * smoothstep(0.9, 0.99, m.b); vec3 p = toLin(texture2D(frame, vU).rgb), a = sqrt(p), b = sqrt(skin); c *= 1.0 - smoothstep(0.20, 0.34, length(a - b)); c *= 1.0 - smoothstep(0.05, 0.10, length(a / (a.r + a.g + a.b + 0.05) - b / (b.r + b.g + b.b + 0.05))); gl_FragColor = vec4(p * c, c); }`;
  /* for every spot where the room is not known, the nearest spot where it is (found in jumps: 128, 64, 32 … pixels) */
  const NEAR = COMMON + `
    uniform sampler2D plate, last; uniform float jump; void main(){ if (jump < 0.0) { float a = texture2D(plate, vU).a; vec2 e = 1.5 / size; a = min(a, min(min(texture2D(plate, vU + vec2(e.x, 0.0)).a, texture2D(plate, vU - vec2(e.x, 0.0)).a), min(texture2D(plate, vU + vec2(0.0, e.y)).a, texture2D(plate, vU - vec2(0.0, e.y)).a))); gl_FragColor = a > 0.97 ? vec4(vU, 1.0, 1.0) : vec4(0.0); return; }
      vec4 b = vec4(0.0); float bd = 1e9; for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) { vec4 c = texture2D(last, vU + vec2(float(i), float(j)) * jump / size); if (c.b < 0.5) continue; float d = length((c.xy - vU) * size); if (d < bd) { bd = d; b = c; } } gl_FragColor = b; }`;
  const FINAL = COMMON + `
    uniform sampler2D frame, mask, gar, garArm, plate, shade, body, tones, near1, legs1, map, part; uniform vec2 mapN; uniform float hasMap, still, hasPart, bareLegs, neck; uniform vec3 light; uniform float has, hasBody, low, detail, grain, soft, time, shadow, exposure, openFront, hemY, hemL, sleeve, topOn, legsOn, sw, scale; uniform vec3 skin; uniform vec2 J[15]; uniform float cuff;
    float hash(vec2 p){ vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
    /* neutral tone mapping, as the 3D view uses: a fabric keeps its own colour */
    vec3 tone(vec3 c){ c *= exposure; float s = 0.8 - 0.04, d = 0.15, x = min(c.r, min(c.g, c.b)), o = x < 0.08 ? x - 6.25 * x * x : 0.04; c -= o; float p = max(c.r, max(c.g, c.b)); if (p < s) return c; float e = 1.0 - s, np = 1.0 - e * e / (p + e - s); c *= np / p; float g = 1.0 - 1.0 / (d * (p - np) + 1.0); return mix(c, vec3(np), g); }
    vec4 filled(sampler2D t, vec2 u, float l0){ vec3 c = vec3(0.0); float a = 0.0; for (float l = l0; l < 9.5; l += 1.0) { vec4 s = textureLod(t, u, l); float w = (1.0 - a) * smoothstep(0.0, 0.35, s.a); if (s.a > 1e-4) c += s.rgb / s.a * w; a += w; if (a > 0.995) break; } return vec4(c / max(a, 1e-4), a); }
    /* the room at this spot, taken from where the matching patch of it was found; the four nearest cells each give their answer */
    vec4 behind(vec2 u){ vec2 g = vec2(u.x, 1.0 - u.y) * mapN - 0.5, b = floor(g), f = g - b; f = f * f * (3.0 - 2.0 * f); vec4 s = vec4(0.0); for (int j = 0; j < 2; j++) for (int i = 0; i < 2; i++) { vec2 c = clamp(b + vec2(float(i), float(j)), vec2(0.0), mapN - 1.0); vec4 e = floor(texture2D(map, (c + 0.5) / mapN) * 255.0 + 0.5); vec2 at = vec2(e.r + e.g * 256.0, e.b + e.a * 256.0), q = (vec2(u.x, 1.0 - u.y) * mapN + at - c) / mapN; q = vec2(q.x, 1.0 - q.y); float w = (i == 0 ? 1.0 - f.x : f.x) * (j == 0 ? 1.0 - f.y : f.y); vec4 t = still > 0.5 ? vec4(toLin(textureLod(frame, q, 0.0).rgb), 1.0) : textureLod(plate, q, 0.0); s += (t.a > 0.5 ? vec4(t.rgb / t.a, 1.0) : vec4(0.0)) * w; } return s; }
    void main(){
      vec3 photo = texture2D(frame, vU).rgb; vec4 g = texture2D(gar, vU); vec2 px = vec2(vU.x, 1.0 - vU.y) * size;
      if (soft > 0.01) { vec2 e = soft / size; g = g * 0.4 + 0.15 * (texture2D(gar, vU + vec2(e.x, 0.0)) + texture2D(gar, vU - vec2(e.x, 0.0)) + texture2D(gar, vU + vec2(0.0, e.y)) + texture2D(gar, vU - vec2(0.0, e.y))); }
      float ga = g.a, go = texture2D(garArm, vU).a; vec4 m = texture2D(mask, vU); float person = clamp(m.r + m.g + m.b + m.a, 0.0, 1.0);
      /* J: 0 ls 1 rs 2 le 3 re 4 lw 5 rw 6 li 7 ri 8 lh 9 rh 10 lk 11 rk 12 head */
      /* the nearest arm: how far away it is, and how far along it (0 shoulder, .55 elbow, 1 wrist, 1.3 fingertips) */
      vec2 al = near(near(segT(px, J[0], J[2]) * vec2(1.0, 0.55), segT(px, J[2], J[4]) * vec2(1.0, 0.45) + vec2(0.0, 0.55)), segT(px, J[4], J[6]) * vec2(1.0, 0.3) + vec2(0.0, 1.0)), ar = near(near(segT(px, J[1], J[3]) * vec2(1.0, 0.55), segT(px, J[3], J[5]) * vec2(1.0, 0.45) + vec2(0.0, 0.55)), segT(px, J[5], J[7]) * vec2(1.0, 0.3) + vec2(0.0, 1.0)), an = near(al, ar);
      float armZone = 1.0 - smoothstep(0.30 * sw, 0.42 * sw, an.x), past = smoothstep(max(cuff, 0.9) - 0.03, max(cuff, 0.9) + 0.05, an.y), wristW = mix(0.13, 0.40, smoothstep(0.93, 1.06, an.y)), handZone = (1.0 - smoothstep(wristW * sw, (wristW * 1.25 + 0.01) * sw, an.x)) * past;
      float hid = textureLod(gar, vU, 2.0).a - textureLod(garArm, vU, 1.0).a, over = smoothstep(0.06, 0.25, textureLod(gar, vU, 3.0).a - textureLod(garArm, vU, 2.0).a) * armZone * smoothstep(cuff - 0.02, cuff + 0.06, an.y);          // an arm the 3D body puts in front of the chest, bare from the cuff on
      /* what stays in front: hair, the face, hands; and an arm the 3D body puts in front of the chest */
      float tl4 = log2(max(2.0, 0.16 * sw / 4.0)); vec3 pl = toLin(photo); float gs = m.g; vec4 pt = texture2D(part, vU) * hasPart;
      if (has > 0.5 && m.g > 0.02 && m.g < 0.985) { vec3 st = sqrt(filled(tones, vU, tl4).rgb), ct = sqrt(filled(shade, vU, tl4).rgb), pc = sqrt(toLin(textureLod(frame, vU, max(0.0, log2(0.012 * sw))).rgb)); float ds = length(pc - st), dc = length(pc - ct), rr = dc / max(ds + dc, 1e-3); gs = m.g * mix(1.0, max(smoothstep(0.86, 0.985, m.g), smoothstep(0.10, 0.30, rr)), smoothstep(0.08, 0.2, length(st - ct))); }
      float front = has * max(max(m.r, m.b), gs * max(handZone, over)), a = ga;
      /* new trousers, shorts or a skirt go under the top that is being worn, not over it */
      if (has > 0.5 && topOn < 0.5) front = max(front, m.a * pt.r);
      vec2 jh = al.x < ar.x ? J[6] : J[7]; float mineH = has > 0.5 ? smoothstep(0.05, 0.16, textureLod(tones, vec2(jh.x, size.y - jh.y) / size, log2(max(2.0, 0.22 * sw / 4.0))).a) : 0.0;          // is the wearer's own hand to be seen here?
      if (has > 0.5) a = ga * (1.0 - topOn * (1.0 - mineH * smoothstep(0.86, 0.96, an.y)) * step(cuff, 0.9) * smoothstep(0.15, 0.6, hid) * armZone * smoothstep(cuff - 0.02, cuff + 0.06, an.y) * clamp(m.a, 0.0, 1.0)); else a = min(ga, mix(ga, go, smoothstep(0.05, 0.3, hid)));
      a *= 1.0 - front;
      vec3 base = toLin(photo);
      if (has > 0.5) {
        /* where the garment takes the place of what is being worn */
        vec2 mS = (J[0] + J[1]) * 0.5, mH = (J[8] + J[9]) * 0.5, up = normalize(mS - mH + 1e-4), sd = vec2(-up.y, up.x); float tl = max(length(mS - mH), 1.0), v = dot(px - mS, -up) / tl, h = abs(dot(px - mS, sd)) / sw;
        float above = 1.0 - smoothstep(-0.01, 0.03, (px.y - hemY) / sw), torso = topOn * smoothstep(-0.62, -0.45, v) * (1.0 - smoothstep(0.95, 1.15, h)) * above, legs = min(min(seg2(px, J[8], J[10]), seg2(px, J[9], J[11])), min(seg2(px, J[10], J[10] + (J[10] - J[8]) * 1.0), seg2(px, J[11], J[11] + (J[11] - J[9]) * 1.0)));
        float aboveL = 1.0 - smoothstep(-0.01, 0.03, (px.y - hemL) / sw), zone = max(torso, max(topOn * armZone * (1.0 - past), step(0.9, v) * aboveL * (1.0 - smoothstep(0.55 * sw, 0.75 * sw, legs))));
        float wide = 0.0, bare = 0.0, own = 0.0; vec2 e = max(2.6 * scale, 0.016 * sw) / size; for (int j = -2; j <= 2; j++) for (int i = -2; i <= 2; i++) { vec2 d = vec2(float(i), float(j)); if (dot(d, d) > 5.0) continue; vec4 q = texture2D(mask, vU + d * e); wide = max(wide, q.a); bare = max(bare, max(q.g, max(q.r, q.b)) * step(dot(d, d), 1.5)); own += min(1.0, q.r + q.g + q.b) / 21.0; }
        float mine = clamp(max(m.a, smoothstep(0.1, 0.6, wide) * (1.0 - clamp(max(m.r + m.g + m.b, bare * 0.8), 0.0, 1.0))), 0.0, 1.0);                                   // the wearer's own clothes, and the soft edge round them
        mine = max(mine, m.g - gs);                                                       // cloth that shows between the fingers
        mine = max(mine, m.g * armZone * (1.0 - handZone) * step(0.6, sleeve) * (1.0 - smoothstep(0.02, 0.2, ga)));       // a bare arm is thinner than the sleeve that covers it
        if (openFront > 0.5) mine *= max(smoothstep(0.30, 0.52, h), smoothstep(0.80, 0.92, v));                          // under an open jacket their own shirt is meant to be seen
        /* beside the neck: whatever is neither skin nor hair there is an old collar, or the wall */
        float below = smoothstep(-0.02, 0.0, (px.y - hemY) / sw), other = max(pt.g, pt.b);
        if (topOn > 0.5 && v > -0.55 && v < 0.05 && h < 0.42) { vec3 s = sqrt(pl), t = sqrt(filled(tones, vU, tl4).rgb); float cl = smoothstep(0.10, 0.22, length(s - t)) * (1.0 - smoothstep(0.1, 0.5, max(m.r, m.b))); mine = max(mine, cl * (1.0 - m.g * 0.6) * smoothstep(-0.02, 0.05, h - neck * 0.75));
          mine = max(mine, m.g * (1.0 - max(m.r, m.b)) * (1.0 - smoothstep(0.62, 0.97, own)) * smoothstep(0.3, 0.8, texture2D(body, vU).a)); }          // the last of their neck runs into the drawn one, without a rim
        /* a new top takes the whole of the old one away, however long it was, and leaves the trousers and shoes; new trousers take the old ones */
        if (hasPart > 0.5) { float robe = smoothstep(1.3, 1.6, (hemY - mS.y) / tl) * (1.0 - below); zone = max(topOn * max(max(pt.r, zone * (1.0 - other)), pt.g * robe), legsOn * max(pt.g, zone * aboveL * (1.0 - max(pt.r, pt.b)))) * (1.0 - pt.b); }
        float onLeg = topOn * (1.0 - legsOn) * pt.a * (1.0 - pt.g);
        float gone = smoothstep(0.06, 0.5, mine * zone) * (1.0 - front);
        vec3 room = filled(plate, vU, 0.0).rgb; vec4 nb = texture2D(near1, vU); if (nb.b > 0.5) { vec2 mir = nb.xy * 2.0 - vU; vec4 r = texture2D(plate, clamp(mir, 0.002, 0.998)); float d = length((nb.xy - vU) * size) / sw; if (r.a > 0.92) room = mix(room, r.rgb / r.a, 1.0 - smoothstep(0.5, 0.9, d)); }          // the texture of the room, mirrored in from its edge
        if (hasMap > 0.5) { vec4 bh = behind(vU); vec4 kn = texture2D(plate, vU); if (bh.a > 0.3) room = mix(bh.rgb / bh.a, kn.rgb / max(kn.a, 1e-3), still > 0.5 ? 0.0 : smoothstep(0.7, 0.98, kn.a)); }
        if (onLeg > 0.01) { vec4 lg = filled(legs1, vU, 1.5); room = mix(room, lg.rgb * (1.0 - 0.30 * smoothstep(0.08, 0.26, legs / sw)), onLeg * lg.a); }
        base = mix(base, room, gone);
        vec4 b = texture2D(body, vU); float nw = neck * (1.0 + 1.5 * smoothstep(-0.27, -0.04, v)); b *= mix(1.0 - smoothstep(nw, nw * 1.12, h), 1.0, max(smoothstep(-0.13, 0.02, v), armZone * step(0.25, h))); b *= 1.0 - topOn * (1.0 - legsOn) * below * (1.0 - armZone);
        /* bare skin that was under cloth: b holds its light (r), its sheen (g) and its own marks (b). Its colour is the wearer's, taken from the nearest skin that shows */
        /* a hand of the wearer's own that shows is not drawn a second time */
        b *= 1.0 - mineH * smoothstep(1.02, 1.14, an.y) * step(an.x, 0.6 * sw);
        /* where the old cuff was: the wrist runs on into the hand that shows, the ankle down into the shoe */
        if (hasBody > 0.5 && gone > 0.01) {
          vec2 wr = near(segT(px, mix(J[4], J[2], 0.22), mix(J[4], J[6], 0.62)), segT(px, mix(J[5], J[3], 0.22), mix(J[5], J[7], 0.62))), an2 = near(segT(px, mix(J[13], J[10], 0.16), J[13] + (J[13] - J[10]) * 0.16), segT(px, mix(J[14], J[11], 0.16), J[14] + (J[14] - J[11]) * 0.16));
          float rw = 0.082 * sw, ra = 0.088 * sw, jw = 1.0 - smoothstep(rw * 0.86, rw, wr.x), ja = (1.0 - smoothstep(ra * 0.86, ra, an2.x)) * legsOn, j = max(jw * mineH, ja) * (1.0 - b.a); float dr = jw >= ja ? wr.x / rw : an2.x / ra;
          if (j > 0.01) { vec4 nb2 = filled(body, vU, 3.0); float lk = nb2.a > 0.02 ? nb2.r : 0.55; b += vec4(lk * (1.0 - 0.34 * dr * dr), 0.0, nb2.a > 0.02 ? nb2.b : 0.5, 1.0) * j; }
        }
        if (hasBody > 0.5 && b.a > 0.01) { vec3 k = b.rgb / b.a; vec4 tn = filled(tones, vU, tl4 + 1.0); vec3 sc = mix(skin, tn.rgb, tn.a); float lt1 = k.r * mix(0.55, 1.0, max(smoothstep(-0.26, 0.10, v), smoothstep(0.18, 0.34, h))); sc *= pow(vec3(lt1), vec3(0.92, 1.06, 1.14)) * (0.5 + k.b); sc += k.g * light * (0.5 + 0.5 * lt1); base = mix(base, sc, b.a * gone); }
      }
      /* cloth keeps light off the skin and the clothes just below it */
      float sh = textureLod(gar, vU - vec2(0.0, -0.05 * sw / size.y), log2(max(1.0, 0.10 * sw))).a * 0.6 + textureLod(gar, vU - vec2(0.0, -0.02 * sw / size.y), log2(max(1.0, 0.045 * sw))).a * 0.4; base *= 1.0 - shadow * sh * (has > 0.5 ? person : 0.45) * (1.0 - front * 0.45);
      vec3 col = ga > 0.003 ? g.rgb / ga : vec3(0.0);
      if (has > 0.5 && low > 0.0) {
        vec2 q = vU; float lt = log2(max(2.0, 0.34 * sw / 4.0)), lf = log2(max(1.2, 0.035 * sw / 4.0)); vec4 all = textureLod(shade, vec2(0.5), 12.0), lw = filled(shade, q, lt); float mean = all.a > 0.003 ? luma(all.rgb) / all.a : 0.2, close = textureLod(shade, q, lf + 1.0).a;
        float s = clamp(luma(lw.rgb) / max(mean, 0.004), 0.42, 1.7); col *= mix(1.0, s, low * lw.a);
        vec4 f = textureLod(shade, q, lf), c = textureLod(shade, q, lt - 0.6); if (f.a > 0.5 && c.a > 0.3) { float d = luma(f.rgb / f.a) / max(luma(c.rgb / c.a), 0.004) - 1.0; col *= 1.0 + clamp(d, -0.42, 0.42) * detail * smoothstep(0.5, 0.95, close); } }
      col = toSrgb(tone(col)); vec3 bs = toSrgb(base);
      float n = hash(floor(px / scale) + time) + hash(floor(px / scale) + time + 17.3) - 1.0, touched = clamp(a + (1.0 - step(length(bs - photo), 0.02)), 0.0, 1.0); vec3 o = mix(bs, col, clamp(a, 0.0, 1.0)); o += n * grain * touched; gl_FragColor = vec4(o, 1.0); }`;

  function create({ THREE, renderer, phone }) {
    const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2)), scene = new THREE.Scene(), cam = new THREE.Camera(); quad.frustumCulled = false; scene.add(quad);
    const HF = THREE.HalfFloatType, LM = THREE.LinearMipmapLinearFilter, LI = THREE.LinearFilter, rt = (o = {}) => new THREE.WebGLRenderTarget(2, 2, { minFilter: LI, magFilter: LI, depthBuffer: false, type: HF, ...o }), mip = { generateMipmaps: true, minFilter: LM };
    const T = { gar: rt({ depthBuffer: true, samples: phone ? 2 : 4, ...mip }), arm: rt({ depthBuffer: true, type: THREE.UnsignedByteType, ...mip }), body: rt({ depthBuffer: true, samples: 2, ...mip }), mask: rt({ type: THREE.UnsignedByteType }), plateA: rt(mip), plateB: rt(mip), shade: rt(mip), tones: rt(mip), legs: rt(mip), part: rt({ type: THREE.UnsignedByteType }), nearA: rt({ minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter }), nearB: rt({ minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter }) };
    let seg = new THREE.DataTexture(new Uint8Array(N * N * 4), N, N, THREE.RGBAFormat); seg.minFilter = seg.magFilter = LI; seg.needsUpdate = true;
    let map = new THREE.DataTexture(new Uint8Array(4), 1, 1, THREE.RGBAFormat), mapOf = null, mapAt = -1e9, isStill = false, asking = false, askNo = 0, partTex = null, evenTex = null, partAt = -1e9, maskAt = null, moving = false; map.needsUpdate = true;
    let frame = null, W = 0, H = 0, flip = 0, known = false, seen = null, hasSeg = false, info = null, infoAt = -1e9; const V2 = (x = 0, y = 0) => new THREE.Vector2(x, y), box = new THREE.Vector4(0, 0, 1, 1), Js = Array.from({ length: 15 }, () => V2());
    const mat = (fs, u) => { const m = new THREE.ShaderMaterial({ vertexShader: VERT, fragmentShader: fs, uniforms: { size: { value: V2() }, ...Object.fromEntries(Object.entries(u).map(([k, v]) => [k, { value: v }])) }, depthTest: false, depthWrite: false, blending: THREE.NoBlending }); m.toneMapped = false; return m; };
    const M = { refine: mat(REFINE, { frame: null, seg, box, has: 0, n1: N }), plate: mat(PLATE, { frame: null, mask: T.mask.texture, last: null, keep: 0, learn: 1 }), shade: mat(SHADE, { frame: null, mask: T.mask.texture, even: null, box, hasEven: 0 }), tone: mat(TONE, { frame: null, mask: T.mask.texture, skin: new THREE.Vector3(0.3, 0.18, 0.12) }), legs: mat(LEGS, { frame: null, mask: T.mask.texture, part: T.part.texture }), part: mat(PART, { frame: null, src: null, box, n1: 128 }), near: mat(NEAR, { plate: null, last: null, jump: -1 }),
      final: mat(FINAL, { frame: null, mask: T.mask.texture, gar: T.gar.texture, garArm: T.arm.texture, plate: null, shade: T.shade.texture, body: T.body.texture, tones: T.tones.texture, near1: null, legs1: T.legs.texture, map, part: T.part.texture, mapN: V2(1, 1), hasMap: 0, still: 0, hasPart: 0, bareLegs: 0, neck: 0.16, light: new THREE.Vector3(1, 1, 1), has: 0, hasBody: 0, low: 0, detail: 0, grain: 0, soft: 0, time: 0, shadow: 0.34, exposure: 0.9, openFront: 0, hemY: 1e6, hemL: 1e6, sleeve: 1, topOn: 1, legsOn: 0, sw: 100, scale: 1, skin: new THREE.Vector3(0.3, 0.18, 0.12), J: Js, cuff: 1 }) };
    const pass = (m, target, w, h) => { quad.material = m; m.uniforms.size.value.set(w, h); renderer.setRenderTarget(target); renderer.render(scene, cam); };
    function size(w, h) {
      if (w === W && h === H) return; W = w; H = h; const s2 = v => Math.max(2, Math.round(v / 2)), s4 = v => Math.max(2, Math.round(v / 4)); T.gar.setSize(w, h); T.arm.setSize(s2(w), s2(h)); T.body.setSize(phone ? s2(w) : w, phone ? s2(h) : h); T.mask.setSize(phone ? s2(w) : w, phone ? s2(h) : h); T.plateA.setSize(s2(w), s2(h)); T.plateB.setSize(s2(w), s2(h)); T.shade.setSize(s4(w), s4(h)); T.tones.setSize(s4(w), s4(h)); T.legs.setSize(s4(w), s4(h)); T.part.setSize(s2(w), s2(h)); mapOf = null; T.nearA.setSize(s4(w), s4(h)); T.nearB.setSize(s4(w), s4(h)); known = false; seen = null; if (frame) { frame.dispose(); frame = null; }
    }
    /* has the camera moved? Then what was remembered of the room no longer lines up with it */
    const mc = document.createElement('canvas'); mc.width = 32; mc.height = 18; const mx = mc.getContext('2d', { willReadFrequently: true });
    function moved(media, sg) { mx.drawImage(media, 0, 0, 32, 18); const d = mx.getImageData(0, 0, 32, 18).data, b = sg && sg.box; let s = 0, n = 0; if (seen) for (let j = 0; j < 18; j++) for (let i = 0; i < 32; i++) { if (b) { const u = ((i + 0.5) / 32 * W - b.x) / b.w * sg.w | 0, v = ((j + 0.5) / 18 * H - b.y) / b.h * sg.h | 0; if (u >= 0 && v >= 0 && u < sg.w && v < sg.h) { const q = (v * sg.w + u) * 4; if (sg.a[q] + sg.a[q + 1] + sg.a[q + 2] + sg.a[q + 3] > 20) continue; } } const p = (j * 32 + i) * 4; s += Math.abs(d[p] - seen[p]) + Math.abs(d[p + 1] - seen[p + 1]) + Math.abs(d[p + 2] - seen[p + 2]); n += 3; } seen = d; return n > 30 && s / n > 9; }
    /* a graphics chip that cannot build one of the programs: say so, and the garment is drawn the simple way instead */
    let ok = true; renderer.debug.onShaderError = (gl, prog, vs, fs) => { ok = false; console.warn('Fashion Teller try-on: this graphics chip cannot finish the picture.', gl.getShaderInfoLog(fs) || gl.getShaderInfoLog(vs) || gl.getProgramInfoLog(prog)); };
    const api = {
      get ok() { return ok; }, M, targets: T, get info() { return info; }, size,
      /** the masks for this frame (from segmenter.run), or null to go without */
      /** no new masks for this frame: move the last ones as the shoulders have moved. False when they cannot be used */
      follow(lm) {
        if (!hasSeg || !maskAt || !lm) return false; const at = l => [(l[11].x + l[12].x) / 2 * W, (l[11].y + l[12].y) / 2 * H, Math.hypot((l[11].x - l[12].x) * W, (l[11].y - l[12].y) * H)], a = at(lm), m = maskAt, k = clamp(a[2] / (m.c[2] || 1), 0.9, 1.1); if (Math.hypot(a[0] - m.c[0], a[1] - m.c[1]) > m.c[2] * 0.35) return false;
        box.set(a[0] + (m.box.x - m.c[0]) * k, a[1] + (m.box.y - m.c[1]) * k, m.box.w * k, m.box.h * k); moving = true; return true;
      },
      setMasks(s, media, now = performance.now(), still = false, lm = null) {
        moving = false; maskAt = s && lm ? { box: { ...s.box }, c: [(lm[11].x + lm[12].x) / 2 * W, (lm[11].y + lm[12].y) / 2 * H, Math.hypot((lm[11].x - lm[12].x) * W, (lm[11].y - lm[12].y) * H)] } : null;
        hasSeg = !!s; isStill = still; if (!s) { info = null; return; } if (seg.image.width !== s.w) { seg.dispose(); seg = new THREE.DataTexture(new Uint8Array(s.w * s.h * 4), s.w, s.h, THREE.RGBAFormat); seg.minFilter = seg.magFilter = LI; M.refine.uniforms.seg.value = seg; M.refine.uniforms.n1.value = s.w; } seg.image.data.set(s.a); seg.needsUpdate = true; box.set(s.box.x, s.box.y, s.box.w, s.box.h);
        if (still || now - infoAt > 420) { infoAt = now; const n = look(media, s); if (still || !info) info = n; else { const k = 0.3; for (const e of ['skin', 'cloth']) info[e] = n[e] ? (info[e] ? info[e].map((v, i) => lerp(v, n[e][i], k)) : n[e]) : info[e]; info.busy = lerp(info.busy, n.busy, k); info.side = lerp(info.side, n.side, k); if (n.bg) info.bg = n.bg; } }
        if (lm) { const q = parts(media, s, lm, W, H, still); if (!partTex || partTex.image.width !== q.w) { partTex?.dispose(); partTex = new THREE.DataTexture(q.a, q.w, q.h, THREE.RGBAFormat); partTex.minFilter = partTex.magFilter = LI; } else if (still) partTex.image.data.set(q.a); else { const o = partTex.image.data, k = clamp(0.5 + (now - partAt) / 260, 0.5, 1); for (let e = 0; e < o.length; e++) o[e] += (q.a[e] - o[e]) * k; } partAt = now; partTex.needsUpdate = true; if (!evenTex || evenTex.image.width !== q.w) { evenTex?.dispose(); evenTex = new THREE.DataTexture(q.even, q.w, q.h, THREE.RGBAFormat); evenTex.minFilter = evenTex.magFilter = LI; } else if (still) evenTex.image.data.set(q.even); else { const o = evenTex.image.data; for (let e = 0; e < o.length; e++) o[e] += (q.even[e] - o[e]) * 0.4; } evenTex.needsUpdate = true; api.parts = q.n; } else { partTex?.dispose(); partTex = null; evenTex?.dispose(); evenTex = null; }
        if (still) { known = false; seen = null; mapOf = null; asking = false; askNo++; } else if (moved(media, s)) { known = false; mapOf = null; askNo++; asking = false; }
        /* what is behind the wearer: worked out once for a picture; for a camera, once it holds still, and again when it has moved */
        if (!mapOf && !asking && (still || now - mapAt > 900)) {
          mapAt = now; asking = true; const mine = ++askNo, ask = fillAsk(media, s, W, H, still ? (phone ? 224 : 288) : (phone ? 112 : 160)); if (!ask) { mapOf = 'none'; asking = false; }
          else fillMap(ask).then(f => { asking = false; api.fillMs = performance.now() - now; if (mine !== askNo) return; mapOf = f || 'none'; if (!f) return; map.dispose(); map = new THREE.DataTexture(f.a, f.w, f.h, THREE.RGBAFormat); map.minFilter = map.magFilter = THREE.NearestFilter; map.needsUpdate = true; M.final.uniforms.map.value = map; M.final.uniforms.mapN.value.set(f.w, f.h); api.onfill?.(still); });
        }
      },
      /** one finished frame on the renderer's canvas. draw(target, what): draws the garment ('gar', 'arm') or the bare body ('body') */
      compose(media, draw, o) {
        if (!frame || frame.image !== media) { if (frame) frame.dispose(); frame = new THREE.CanvasTexture(media); frame.colorSpace = THREE.NoColorSpace; frame.generateMipmaps = true; frame.minFilter = LM; frame.magFilter = LI; } frame.needsUpdate = true;
        const keepT = renderer.getRenderTarget(), U = M.final.uniforms, has = hasSeg ? 1 : 0, i = info;
        M.refine.uniforms.frame.value = frame; M.refine.uniforms.has.value = has; quad.material = M.refine; M.refine.uniforms.size.value.set(W, H); renderer.setRenderTarget(T.mask); renderer.render(scene, cam);
        if (has) {
          const A = flip ? T.plateA : T.plateB, B = flip ? T.plateB : T.plateA; M.plate.uniforms.frame.value = frame; M.plate.uniforms.last.value = A.texture; M.plate.uniforms.keep.value = known ? 1 : 0; M.plate.uniforms.learn.value = moving && known ? 0 : 1; quad.material = M.plate; M.plate.uniforms.size.value.set(W, H); renderer.setRenderTarget(B); renderer.render(scene, cam); U.plate.value = B.texture; flip ^= 1; known = true;
          M.shade.uniforms.frame.value = frame; M.shade.uniforms.even.value = evenTex; M.shade.uniforms.hasEven.value = evenTex ? 1 : 0; pass(M.shade, T.shade, W, H); M.tone.uniforms.frame.value = frame; if (i && i.skin) M.tone.uniforms.skin.value.set(i.skin[1], i.skin[2], i.skin[3]); pass(M.tone, T.tones, W, H); if (partTex) { M.part.uniforms.frame.value = frame; M.part.uniforms.src.value = partTex; M.part.uniforms.n1.value = partTex.image.width; pass(M.part, T.part, W, H); M.legs.uniforms.frame.value = frame; pass(M.legs, T.legs, W, H); } U.hasPart.value = partTex ? 1 : 0; U.hasMap.value = mapOf && mapOf !== 'none' ? 1 : 0; U.still.value = isStill ? 1 : 0;
          let a = T.nearA, b = T.nearB; const nw = a.width, nh = a.height; M.near.uniforms.plate.value = B.texture; M.near.uniforms.jump.value = -1; M.near.uniforms.last.value = b.texture; pass(M.near, a, nw, nh);
          for (let j = 1 << Math.floor(Math.log2(Math.max(8, o.sw / 4))); j >= 1; j >>= 1) { M.near.uniforms.last.value = a.texture; M.near.uniforms.jump.value = j; pass(M.near, b, nw, nh); [a, b] = [b, a]; } U.near1.value = a.texture;
        } else { U.plate.value = T.plateA.texture; U.near1.value = T.nearA.texture; }
        draw(T.gar, 'gar'); draw(T.arm, 'arm'); const bare = has && o.bare && i && i.skin; if (bare) draw(T.body, 'body');
        U.frame.value = frame; U.has.value = has; U.hasBody.value = bare ? 1 : 0; if (bare) { U.skin.value.set(i.skin[1], i.skin[2], i.skin[3]); }
        /* plain clothes tell the truth about the light; printed or nearly black ones do not */
        const trust = i && i.cloth ? clamp((i.cloth[0] - 0.006) / 0.03, 0, 1) : 0, calm = i ? 1 - i.busy : 0; U.low.value = has * trust * lerp(0.35, 0.85, calm); U.detail.value = has * trust * calm * 0.9;
        for (const k of ['grain', 'soft', 'time', 'shadow', 'exposure', 'openFront', 'hemY', 'hemL', 'sleeve', 'topOn', 'legsOn', 'sw', 'scale', 'cuff', 'neck', 'bareLegs']) if (o[k] != null) U[k].value = o[k];
        o.J.forEach((p, k) => Js[k].set(p[0], p[1])); pass(M.final, null, W, H); renderer.setRenderTarget(keepT);
      },
      dispose() { for (const k in T) T[k].dispose(); for (const k in M) M[k].dispose(); seg.dispose(); map.dispose(); partTex?.dispose(); evenTex?.dispose(); frame?.dispose(); quad.geometry.dispose(); },
    };
    return api;
  }

  /** how grainy and how sharp a picture is, read from its middle: the garment is given the same */
  const nc = document.createElement('canvas'); nc.width = nc.height = 128; const nx = nc.getContext('2d', { willReadFrequently: true });
  function texture(media, w, h) {
    nx.drawImage(media, clamp(w / 2 - 64, 0, w), clamp(h * 0.42 - 64, 0, h), 128, 128, 0, 0, 128, 128); const d = nx.getImageData(0, 0, 128, 128).data, L = new Float32Array(16384), q = []; for (let i = 0; i < 16384; i++) L[i] = 0.299 * d[i * 4] + 0.587 * d[i * 4 + 1] + 0.114 * d[i * 4 + 2]; let e1 = 0, e2 = 0;
    for (let j = 2; j < 126; j++) for (let i = 2; i < 126; i++) { const p = j * 128 + i, v = Math.abs(4 * L[p] - L[p - 1] - L[p + 1] - L[p - 128] - L[p + 128]); q.push(v); e1 += Math.abs(L[p] - L[p + 1]); e2 += Math.abs(L[p - 1] - L[p + 2]); }
    q.sort((a, b) => a - b); const sigma = q[q.length >> 2] / 1.35 / 4.47 * 2.1; const r = e2 > 1 ? e1 / e2 : 0.5; return { grain: clamp(sigma / 255, 0.002, 0.045), soft: clamp((0.52 - r) / 0.16, 0, 1) * 1.1 };
  }
  window.FTBlend = { segmenter, create, look, texture, N };
})();
