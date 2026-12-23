/**
 * Fashion Teller: what is behind the wearer (used by blend.js for the try-on, in the background).
 *
 * For every small patch of the hole this finds the best matching patch of the room that can be seen, from coarse to fine (patch
 * matching), so planks, tiles, leaves and curtains carry on behind the person. Runs on the device; nothing is sent anywhere.
 * In: a small picture (img, w x h, rgb) and which of its cells are covered (hole). Out: for every cell, where to take it from.
 */
function fill(w0, h0, img, hole) {
    const lv = [{ w: w0, h: h0, img, hole }]; while (Math.min(lv[lv.length - 1].w, lv[lv.length - 1].h) > 26) { const a = lv[lv.length - 1], w = a.w >> 1, h = a.h >> 1, im = new Float32Array(w * h * 3), ho = new Uint8Array(w * h); for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { let n = 0, r = 0, g = 0, c = 0; for (let j = 0; j < 2; j++) for (let i = 0; i < 2; i++) { const p = (y * 2 + j) * a.w + x * 2 + i; if (a.hole[p]) continue; n++; r += a.img[p * 3]; g += a.img[p * 3 + 1]; c += a.img[p * 3 + 2]; } const q = y * w + x; if (n < 2) ho[q] = 1; if (n) { im[q * 3] = r / n; im[q * 3 + 1] = g / n; im[q * 3 + 2] = c / n; } } lv.push({ w, h, img: im, hole: ho }); }
    let seed = 7; const rnd = () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; }, R = 3; let src = null, last = null;
    for (let l = lv.length - 1; l >= 0; l--) {
      const L = lv[l], { w, h, img: I, hole: Ho } = L, n = w * h, ok = new Uint8Array(n), good = [], todo = [], S1 = new Int32Array(n);
      for (let y = R; y < h - R; y++) for (let x = R; x < w - R; x++) { let c = 1; for (let j = -R; j <= R && c; j++) for (let i = -R; i <= R; i++) if (Ho[(y + j) * w + x + i]) { c = 0; break; } if (c) { ok[y * w + x] = 1; good.push(y * w + x); } }
      if (good.length < 20) { if (!l) return null; last = null; continue; }
      for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const p = y * w + x; let t = 0; for (let j = -R; j <= R && !t; j++) for (let i = -R; i <= R; i++) { const X = x + i, Y = y + j; if (X >= 0 && Y >= 0 && X < w && Y < h && Ho[Y * w + X]) { t = 1; break; } } if (t) todo.push(p); S1[p] = p; }
      /* how far inside the hole: what is near its edge is surer than its middle */
      const deep = new Float32Array(n); { const D = new Int32Array(n).fill(0); for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const p = y * w + x; if (Ho[p]) D[p] = 1 + Math.min(x ? D[p - 1] : 99, y ? D[p - w] : 99); } for (let y = h - 1; y >= 0; y--) for (let x = w - 1; x >= 0; x--) { const p = y * w + x; if (Ho[p]) D[p] = Math.min(D[p], 1 + Math.min(x < w - 1 ? D[p + 1] : 99, y < h - 1 ? D[p + w] : 99)); deep[p] = Math.pow(1.3, -D[p]); } }
      if (!src) {       /* first guess: smooth colour from the nearest edges, random matches */
        for (const p of todo) S1[p] = good[rnd() * good.length | 0]; let open = Ho.slice(), left = 1; while (left) { left = 0; const o2 = open.slice(); for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const p = y * w + x; if (!open[p]) continue; let r = 0, g = 0, c = 0, m = 0; for (const [i, j] of [[-1, 0], [1, 0], [0, -1], [0, 1]]) { const X = x + i, Y = y + j; if (X < 0 || Y < 0 || X >= w || Y >= h || open[Y * w + X]) continue; const q = (Y * w + X) * 3; r += I[q]; g += I[q + 1]; c += I[q + 2]; m++; } if (m) { I[p * 3] = r / m; I[p * 3 + 1] = g / m; I[p * 3 + 2] = c / m; o2[p] = 0; left = 1; } } open = o2; }
      } else { for (const p of todo) { const x = p % w, y = p / w | 0, X = Math.min(last.w - 1, x >> 1), Y = Math.min(last.h - 1, y >> 1), q = src[Y * last.w + X], sx = Math.min(w - 1 - R, Math.max(R, (q % last.w) * 2 + (x & 1))), sy = Math.min(h - 1 - R, Math.max(R, (q / last.w | 0) * 2 + (y & 1))), s = sy * w + sx; S1[p] = ok[s] ? s : good[rnd() * good.length | 0]; } }
      const near2 = 700 / (w * w + h * h), cost = new Float32Array(n), dist = (p, s, best) => { const x = p % w, y = p / w | 0, sx = s % w, sy = s / w | 0; let e = ((x - sx) * (x - sx) + (y - sy) * (y - sy) * 0.6) * near2 * 49 * 0.6; for (let j = -R; j <= R; j++) { const Y = y + j; if (Y < 0 || Y >= h) continue; for (let i = -R; i <= R; i++) { const X = x + i; if (X < 0 || X >= w) continue; const a = (Y * w + X) * 3, c = ((sy + j) * w + sx + i) * 3, r = I[a] - I[c], g = I[a + 1] - I[c + 1], bl = I[a + 2] - I[c + 2], k = Ho[a / 3] ? 1 : 2.2; e += (r * r + g * g + bl * bl) * k; } if (e > best) return e; } return e; };
      const vote = () => { const I2 = new Map(); for (const p of todo) { if (!Ho[p]) continue; const x = p % w, y = p / w | 0; let r = 0, g = 0, c = 0, t = 1e-9; for (let j = -R; j <= R; j++) for (let i = -R; i <= R; i++) { const X = x + i, Y = y + j; if (X < 0 || Y < 0 || X >= w || Y >= h) continue; const q = Y * w + X, s = S1[q] - j * w - i; if (Ho[s] || s < 0 || s >= n) continue; const k = deep[q] * Math.exp(-cost[q] / 49 / 900) + 1e-6; r += I[s * 3] * k; g += I[s * 3 + 1] * k; c += I[s * 3 + 2] * k; t += k; } I2.set(p, [r / t, g / t, c / t]); } for (const [p, v] of I2) { I[p * 3] = v[0]; I[p * 3 + 1] = v[1]; I[p * 3 + 2] = v[2]; } };
      if (src) vote();
      const rounds = l ? 5 : 3; for (let it = 0; it < rounds; it++) {
        for (const p of todo) cost[p] = dist(p, S1[p], 1e30);
        for (let t = 0; t < 2; t++) { const f = t & 1, st = f ? -1 : 1; for (let k = f ? todo.length - 1 : 0; k >= 0 && k < todo.length; k += st) { const p = todo[k], x = p % w; let s = S1[p], c = cost[p]; const go = q => { if (q >= 0 && q < n && ok[q] && q !== s) { const e = dist(p, q, c); if (e < c) { c = e; s = q; } } }; if (x - st >= 0 && x - st < w) go(S1[p - st] + st); const pv = p - st * w; if (pv >= 0 && pv < n) go(S1[pv] + st * w); for (let r = Math.max(w, h); r >= 1; r = r / 2.4) { const X = Math.round(s % w + (rnd() * 2 - 1) * r), Y = Math.round((s / w | 0) + (rnd() * 2 - 1) * r); if (X >= R && Y >= R && X < w - R && Y < h - R) go(Y * w + X); } S1[p] = s; cost[p] = c; } }
        vote();
      }
      src = S1; last = L;
    }
    const out = new Uint8Array(w0 * h0 * 4); for (let p = 0; p < src.length; p++) { const s = hole[p] ? src[p] : p, x = s % w0, y = s / w0 | 0; out[p * 4] = x & 255; out[p * 4 + 1] = x >> 8; out[p * 4 + 2] = y & 255; out[p * 4 + 3] = y >> 8; } return { a: out, w: w0, h: h0 };
  }
onmessage = e => { const { id, w, h, img, hole } = e.data; let out = null; try { out = fill(w, h, img, hole); } catch (err) { console.warn('Fashion Teller try-on:', err); } postMessage({ id, out }, out ? [out.a.buffer] : []); };
