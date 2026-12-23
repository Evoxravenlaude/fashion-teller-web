/**
 * Cloth. Takes the garment the viewer has built (tubes and panels, still stiff and symmetrical) and lets it hang on the
 * mannequin: every point of the mesh is a particle, joined to its neighbours by threads that do not stretch, resist
 * shearing and bending as much as the fabric does, fall under gravity and rest on the body. In the 3D view it goes on
 * running while the figure turns, so a skirt swings out and settles; in the try-on it is settled once.
 *
 * Extended position-based dynamics with small steps (one pass over the threads per step). Units: the viewer's
 * (1 = 100 drawing units = 17.2 cm). The body is a distance field made with the mannequin (tools/render/webbody.py).
 */
(() => {
  const DIR = '/assets/people/', G = 57, CLEAR = 0.16, ANKLE = 0.8, clamp = (v, a, b) => (v < a ? a : v > b ? b : v), smooth = t => { t = clamp(t, 0, 1); return t * t * (3 - 2 * t); };
  /* bend: how strongly it keeps from folding (compliance: larger = softer). shear likewise. drag: air. grip: friction on the body. */
  const FAB = {
    silk: [3.2e-3, 1.6e-3, 1.5, 0.12], chiffon: [4.5e-3, 2.4e-3, 3.2, 0.1], velvet: [2.6e-3, 1.2e-3, 1.4, 0.4], wool: [9e-4, 6e-4, 1.0, 0.4], linen: [1.5e-3, 6e-4, 1.5, 0.35], cotton: [2.4e-3, 8e-4, 1.5, 0.35], ankara: [1.6e-3, 6e-4, 1.4, 0.35],
    jersey: [3.6e-3, 2e-3, 1.4, 0.45], denim: [4e-4, 3e-4, 0.9, 0.45], nylon: [1.6e-3, 7e-4, 1.8, 0.2], 'aso-oke': [6e-4, 5e-4, 1.1, 0.35], lace: [2.6e-3, 1.4e-3, 2.0, 0.3], brocade: [7e-4, 5e-4, 1.1, 0.3],
  };
  const get = async (f, type) => { const r = await fetch(DIR + f); if (!r.ok) throw new Error('model ' + f + ' ' + r.status); return type === 'json' ? r.json() : r.arrayBuffer(); };
  let shared = null; const bodies = {};
  /** The mannequin: {pos, index, field}. Both forms share their faces. */
  const body = form => bodies[form] || (bodies[form] = (async () => {
    shared = shared || Promise.all([get('meta.json', 'json'), get('faces.bin')]); const [[meta, faces], bin, sh, fc, hb] = await Promise.all([shared, get(form + '.bin'), get(form + '-shoes.bin'), get(form + '-face.bin'), get(form + '-hair.bin')]);
    const m = meta.forms[form], raw = new Int16Array(bin, 0, m.verts * 3), pos = new Float32Array(raw.length); for (let i = 0; i < raw.length; i++) pos[i] = raw[i] / meta.scale;
    const [sv, sf] = m.shoes, sr = new Int16Array(sh, 0, sv * 3), shoes = new Float32Array(sv * 3); for (let i = 0; i < sr.length; i++) shoes[i] = sr[i] / meta.scale;
    const nf = meta.faces * 3, all = new Uint16Array(faces, 0, nf), uvq = new Uint16Array(faces, nf * 2, meta.verts * 2), uv = new Float32Array(uvq.length), keep = [], inShoe = v => pos[v * 3 + 1] < (pos[v * 3 + 2] > 0.12 ? 0.50 : 0.24); for (let i = 0; i < uv.length; i++) uv[i] = uvq[i] / 65535; const twins = new Uint16Array(faces, nf * 2 + meta.verts * 4, meta.twins), kinds = new Uint8Array(faces, nf * 2 + meta.verts * 4 + meta.twins * 2, meta.verts);
    /* the pieces of the face: each its own points, picture coordinates and triangles */
    const face = {}; { let o = 0; for (const [k, [nv, nt]] of Object.entries(m.face)) { const p = new Int16Array(fc, o, nv * 3), q = new Uint16Array(fc, o + nv * 6, nv * 2), ix = new Uint16Array(fc, o + nv * 10, nt * 3); face[k] = { pos: Float32Array.from(p, v => v / meta.scale), uv: Float32Array.from(q, v => v / 65535), index: ix }; o += nv * 10 + nt * 6; } }
    /* the toes are inside the shoes; the last ring of skin is drawn in towards the ankle so it goes down into the shoe instead of stopping above it */
    const rim = new Set(); for (let i = 0; i < all.length; i += 3) { const t = [all[i], all[i + 1], all[i + 2]], n = t.filter(inShoe); if (n.length < 3) { keep.push(...t); n.forEach(v => rim.add(v)); } }
    const feet = [-1, 1].map(k => { const lo = [9, 9, 9], hi = [-9, -9, -9]; for (let i = 0; i < sv; i++) if (shoes[i * 3] * k > 0) for (let e = 0; e < 3; e++) { lo[e] = Math.min(lo[e], shoes[i * 3 + e]); hi[e] = Math.max(hi[e], shoes[i * 3 + e]); } return [(lo[0] + hi[0]) / 2, (lo[2] + hi[2]) / 2, (hi[0] - lo[0]) / 2 + 0.07, (hi[2] - lo[2]) / 2 + 0.07, hi[1] + 0.05]; });
    for (const v of rim) { const f = feet[pos[v * 3] < 0 ? 0 : 1], cz = f[1] - f[3] * 0.42; pos[v * 3] += (f[0] - pos[v * 3]) * 0.24; pos[v * 3 + 2] += (cz - pos[v * 3 + 2]) * 0.3; pos[v * 3 + 1] -= 0.05; }
    return { form, pos, uv, twins, kinds, parts: meta.parts, face, hair: new Uint8Array(hb), all, shoes, shoeIndex: new Uint16Array(sh, sv * 6, sf * 3), index: new Uint16Array(keep), field: new Field(new Int8Array(bin, m.verts * 6), m.grid, m.lo, m.h, meta.step, feet) };
  })().catch(e => { delete bodies[form]; shared = null; throw e; }));

  class Field {
    constructor(d, n, lo, h, step, feet) { Object.assign(this, { d, feet, nx: n[0], ny: n[1], nz: n[2], lo, k: 1 / h, step, gx: 0, gy: 0, gz: 0 }); }
    /** distance from the skin at a point; leaves the outward direction in gx, gy, gz */
    at(x, y, z) {
      const { d, nx, ny, nz, lo, k, step } = this; let u = (x - lo[0]) * k, v = (y - lo[1]) * k, w = (z - lo[2]) * k; if (u < 0 || v < 0 || w < 0 || u >= nx - 1 || v >= ny - 1 || w >= nz - 1) { this.gx = this.gy = this.gz = 0; return 1; }
      const i = u | 0, j = v | 0, l = w | 0; u -= i; v -= j; w -= l; const o = (l * ny + j) * nx + i, q = nx, r = nx * ny;
      const a = d[o], b = d[o + 1], c = d[o + q], e = d[o + q + 1], f = d[o + r], g = d[o + r + 1], s = d[o + r + q], t = d[o + r + q + 1];
      const ab = a + (b - a) * u, ce = c + (e - c) * u, fg = f + (g - f) * u, st = s + (t - s) * u, p0 = ab + (ce - ab) * v, p1 = fg + (st - fg) * v;
      const gx = ((b - a) * (1 - v) + (e - c) * v) * (1 - w) + ((g - f) * (1 - v) + (t - s) * v) * w, gy = (ce - ab) * (1 - w) + (st - fg) * w, gz = p1 - p0, L = Math.hypot(gx, gy, gz) || 1;
      this.gx = gx / L; this.gy = gy / L; this.gz = gz / L; return (p0 + gz * w) * step;
    }
  }

  /** built: what FT3D's buildGarment returns. field: body(form).field. up: how much finer the drawn mesh is than the cloth. */
  class Cloth {
    constructor(built, field, { frame, up = 1, panel = 0.12, ease = 0 }) {
      const { B, S, FLOOR } = frame; this.field = field; this.loose = ease > 0; this.up = up; this.parts = []; const fab = FAB[built.model.fabric] || FAB.cotton; this.fab = fab; let n = 0;
      for (const { part, geometry } of built.parts) {
        const gr = geometry.userData.grid; if (!gr) continue; const src = geometry.attributes.position.array, seg = gr.cols - 1, ring = seg * 2, rows = gr.rows; const q = { part, geometry, seg, ring, rows, at: n, src: src.slice() }; n += ring * rows; this.parts.push(q);
      }
      this.n = n; const P = (this.p = new Float32Array(n * 3)), W = (this.w = new Float32Array(n).fill(1)), M = (this.m = new Float32Array(n)), F = (this.f = new Float32Array(n)); this.q = new Float32Array(n * 3); this.v = new Float32Array(n * 3);
      this.topped = this.parts.some(q => q.part.id === 'body'); this.legs = this.parts.some(q => q.part.id === 'pelvis' || q.part.id === 'skirt');
      const I = [], J = [], R = [], C = []; const trim = this.trim = new Float32Array(n).fill(1); const add = (a, b, c, k = 1) => { const d = Math.hypot(P[a * 3] - P[b * 3], P[a * 3 + 1] - P[b * 3 + 1], P[a * 3 + 2] - P[b * 3 + 2]); if (d < 1e-4 || (!W[a] && !W[b])) return; I.push(a); J.push(b); R.push(d * k); C.push(c); };
      for (const q of this.parts) {
        const { part, seg, ring, rows, at, src } = q, per = (seg + 1) * 2, kind = part.type === 'tube' ? 'tube' : part.depth, y0 = part.rows ? part.rows[0][0] : 0;
        const under = this.topped && (kind === 'round' || part.id === 'skirt' || (kind === 'leg' && !ease)), margin = under ? (this.parts.some(q => q.part.sewn) ? 0.075 : 0.032) : kind === 'panel' ? panel : kind === 'drape' ? 0.12 : kind === 'jacket' ? 0.10 : kind === 'robe' ? 0.085 : kind === 'tube' ? 0.055 : this.topped && this.legs ? 0.075 : 0.05;
        const room = kind === 'tube' ? ease : kind === 'leg' ? ease * 0.8 : kind === 'panel' || under ? 0 : ease * 0.8;           // over a person's own clothes it needs more room
        /* a trouser leg goes round the whole leg at every height; from the ankle down it hangs straight, over the heel */
        const wrap = kind !== 'leg' ? null : Array.from({ length: rows }, (_, i) => {
          let x0 = 9, x1 = -9, z0 = 9, z1 = -9, y = 0; for (let j = 0; j < per; j++) { const s = (i * per + j) * 3; x0 = Math.min(x0, src[s]); x1 = Math.max(x1, src[s]); z0 = Math.min(z0, src[s + 2]); z1 = Math.max(z1, src[s + 2]); y += src[s + 1] / per; }
          let lo = 9, hi = -9; const cx = (x0 + x1) / 2, r = (x1 - x0) / 4; if (y < 3.6) for (let z = -1.2; z < 0.42; z += 0.03) for (let e = -1; e <= 1; e++) if (field.at(cx + e * r, Math.max(y, ANKLE), z) < 0) { lo = Math.min(lo, z); hi = Math.max(hi, z); }
          const a = Math.min(z0, lo - margin - 0.03), b = Math.max(z1, hi + margin + 0.03), k = (b - a) / Math.max(1e-6, z1 - z0); return [k, a - z0 * k];
        });
        /* a sash ties a robe in: under it the cloth lies round the waist */
        const tie = kind === 'drape' && built.model.spec.belt && part.core ? Array.from({ length: rows }, (_, i) => {
          const y = FLOOR - src[i * per * 3 + 1] / S; if (Math.abs(y - B.waist - 3) > 42) return null;
          const c = part.core, k = Math.max(1, c.findIndex(r => r[0] >= y)), h = (c[k][2] - c[k][1]) / 2 + 3, Yw = src[i * per * 3 + 1], at0 = (x, z) => field.at(x, Yw, z) < 0; let wx = 0, z0 = 9, z1 = -9;
          for (let x = 0; x < 1.5; x += 0.02) for (let z = -0.9; z < 0.9; z += 0.06) if (at0(x, z)) wx = x; for (let z = -1.2; z < 1.2; z += 0.02) if (at0(0, z)) { z0 = Math.min(z0, z); z1 = Math.max(z1, z); }
          return wx && z1 > z0 ? [h, wx + 0.1, (z0 + z1) / 2, (z1 - z0) / 2 + 0.1] : null;
        }) : null;
        for (let i = 0; i < rows; i++) for (let j = 0; j < ring; j++) {
          const s = (i * per + (j < seg ? j : seg + 1 + (j - seg))) * 3, d = at + i * ring + j; P[d * 3] = src[s]; P[d * 3 + 1] = src[s + 1]; P[d * 3 + 2] = wrap ? src[s + 2] * wrap[i][0] + wrap[i][1] : src[s + 2]; M[d] = margin + room; const y = FLOOR - src[s + 1] / S, off = Math.abs(src[s] / S);
          let hold = 0;                                  // 1: sewn in place, 0: free
          if (kind === 'tube') hold = i <= 7 ? 1 : i <= 10 ? 0.4 : 0;
          else if (kind === 'leg') hold = i <= 1 ? 1 : i <= 4 ? 0.25 : 0;
          else if (kind === 'round') hold = part.fork || y < B.waist + 26 ? 1 : 0;
          else if (kind === 'panel') hold = (y < 276 && off < 116) || i === 0 ? 1 : 0;
          else if (kind === 'drape') hold = y < 268 && off < 74 ? 1 : 0;
          else if (part.sewn && i >= rows - 2) hold = 1;
          else hold = y0 > 292 ? (i <= 1 ? 1 : 0) : y < 278 ? 1 : 0.3 * (1 - smooth((y - 278) / 26));
          if (kind === 'drape') { const u = Math.min(1, off / 300); trim[d] = y > 420 ? 1 - 0.17 * u * u : 1; if (off > 190 && y > 470) M[d] = 0.24; }
          if (kind === 'tube' && i > 9 && !part.puff) trim[d] = 1.05; if (kind === 'leg' && y > 760) trim[d] = 1.03;
          if (tie && tie[i] && off <= tie[i][0]) { const [h, rx, zc, rz] = tie[i], u = off / h * Math.PI / 2; P[d * 3] = Math.sign(src[s]) * rx * Math.sin(u); P[d * 3 + 2] = zc + (j < seg ? 1 : -1) * rz * Math.pow(Math.cos(u), 0.8); hold = 1; }
          W[d] = hold >= 1 ? 0 : 1; F[d] = hold < 1 ? hold : 0;
          /* nothing starts inside the body, and trousers under a top lie close to it */
          if (kind !== 'tube' || i > 9) for (let e = 0, o = d * 3; e < 4; e++) { const g = field.at(P[o], kind === 'leg' ? Math.max(P[o + 1], ANKLE) : P[o + 1], P[o + 2]) - margin - room, k = g < 0 ? -g : under && kind === 'round' && hold ? -g : 0; if (!k) break; P[o] += field.gx * k; P[o + 1] += field.gy * k * 0.3; P[o + 2] += field.gz * k; }
        }
        /* a hem that would lie on the floor is cut to clear it, so it hangs and does not crumple there */
        if (kind !== 'tube') { let low = 9, top = 0; for (let j = 0; j < ring; j++) low = Math.min(low, P[(at + (rows - 1) * ring + j) * 3 + 1]); const short = CLEAR - low; if (short > 0) { const from = rows >> 1; for (let j = 0; j < ring; j++) top = Math.max(top, P[(at + from * ring + j) * 3 + 1]); const k = 1 - short / Math.max(0.5, top - low); for (let i = from; i < rows; i++) for (let j = 0; j < ring; j++) trim[at + i * ring + j] *= k; } }
        /* threads */
        const id = (i, j) => at + i * ring + ((j % ring) + ring) % ring, [bend, shear] = fab, soft = kind === 'tube' ? 1.6 : kind === 'drape' ? 0.22 : 1;
        for (let i = 0; i < rows; i++) for (let j = 0; j < ring; j++) {
          const a = id(i, j); add(a, id(i, j + 1), 0); if (i + 1 < rows) { add(a, id(i + 1, j), 0, trim[a]); add(a, id(i + 1, j + 1), shear); add(a, id(i + 1, j - 1), shear); } if (i + 2 < rows) add(a, id(i + 2, j), bend * soft); add(a, id(i, j + 2), bend * soft);
        }
      }
      /* tethers: no point can hang further below the seam that holds it than the cloth between them is long */
      const T0 = [], T1 = [], TL = [];
      for (const q of this.parts) for (let j = 0; j < q.ring; j++) { let from = -1, len = 0; for (let i = 0; i < q.rows; i++) { const a = q.at + i * q.ring + j; if (i) { const b = a - q.ring; len += Math.hypot(P[a * 3] - P[b * 3], P[a * 3 + 1] - P[b * 3 + 1], P[a * 3 + 2] - P[b * 3 + 2]) * trim[b]; } if (!W[a]) { from = a; len = 0; } else if (from >= 0 && len > 0.2) { T0.push(from); T1.push(a); TL.push(len * 1.006); } } }
      this.t0 = Uint32Array.from(T0); this.t1 = Uint32Array.from(T1); this.tl = Float32Array.from(TL);
      this.i = Uint32Array.from(I); this.j = Uint32Array.from(J); this.r = Float32Array.from(R); this.c = Float32Array.from(C); const toe = this.toe = new Uint8Array(n); this.low = false; for (const q of this.parts) if (q.part.type !== 'tube' && q.part.depth !== 'leg') for (let k = q.at; k < q.at + q.ring * q.rows; k++) if (P[k * 3 + 1] < 0.8) toe[k] = this.low = 1; for (const q of this.parts) if (q.part.depth === 'leg') toe.fill(2, q.at, q.at + q.ring * q.rows); this.home = P.slice(); this.q.set(P); this.floor = 0.02; this.outputs();
    }
    /** advance by dt seconds. w, a: how fast the figure is turning, and how that is changing (rad/s, rad/s²) */
    step(dt, { sub = 5, w = 0, a = 0, drag = 1, wind = 0, t = 0 } = {}) {
      const { p, q, v, w: W, m: M, f: F, home, i: I, j: J, r: R, c: C, n, field, t0: T0, t1: T1, tl: TL } = this, h = dt / sub, ih = 1 / h, h2 = ih * ih, toe = this.toe, toes = this.low && field.feet ? Math.max(field.feet[0][4], field.feet[1][4]) : 0, air = this.fab[2] * drag, grip = this.fab[3], N = I.length;
      for (let s = 0; s < sub; s++) {
        const keep = Math.exp(-air * h);
        for (let k = 0, o = 0; k < n; k++, o += 3) {
          if (!W[k]) continue; const x = p[o], z = p[o + 2], vx = v[o], vz = v[o + 2], ax = -w * z, az = w * x;             // still air, seen from the turning figure
          let nx = ax + (vx - ax) * keep, ny = v[o + 1] * keep, nz = az + (vz - az) * keep; nx += h * (w * w * x - a * z - 2 * w * nz); nz += h * (w * w * z + a * x + 2 * w * nx); ny -= h * G; if (wind) { nx += h * wind * Math.sin(t * 1.7 + p[o + 1] * 0.8 + z); nz += h * wind * Math.cos(t * 1.3 + x * 1.1); }
          const l = Math.hypot(nx, ny, nz); if (l > 26) { const g = 26 / l; nx *= g; ny *= g; nz *= g; }
          q[o] = p[o]; q[o + 1] = p[o + 1]; q[o + 2] = p[o + 2]; p[o] += nx * h; p[o + 1] += ny * h; p[o + 2] += nz * h;
          const f = F[k]; if (f) { const g = 1 - Math.pow(1 - f, h * 60); p[o] += (home[o] - p[o]) * g; p[o + 1] += (home[o + 1] - p[o + 1]) * g; p[o + 2] += (home[o + 2] - p[o + 2]) * g; }
        }
        const back = s & 1; for (let e0 = 0; e0 < N; e0++) {
          const e = back ? N - 1 - e0 : e0, a_ = I[e] * 3, b_ = J[e] * 3, wa = W[I[e]], wb = W[J[e]], dx = p[a_] - p[b_], dy = p[a_ + 1] - p[b_ + 1], dz = p[a_ + 2] - p[b_ + 2], d = Math.sqrt(dx * dx + dy * dy + dz * dz) || 1e-6, g = (d - R[e]) / ((wa + wb + C[e] * h2) * d);
          if (wa) { p[a_] -= dx * g; p[a_ + 1] -= dy * g; p[a_ + 2] -= dz * g; } if (wb) { p[b_] += dx * g; p[b_ + 1] += dy * g; p[b_ + 2] += dz * g; }
        }
        for (let e = 0; e < T0.length; e++) { const a = T0[e] * 3, b = T1[e] * 3, dx = p[b] - p[a], dy = p[b + 1] - p[a + 1], dz = p[b + 2] - p[a + 2], d = Math.sqrt(dx * dx + dy * dy + dz * dz), L = TL[e]; if (d > L) { const g = L / d; p[b] = p[a] + dx * g; p[b + 1] = p[a + 1] + dy * g; p[b + 2] = p[a + 2] + dz * g; } }
        for (let k = 0, o = 0; k < n; k++, o += 3) {
          if (!W[k]) continue; const d = field.at(p[o], toe[k] === 2 && p[o + 1] < ANKLE ? ANKLE : p[o + 1], p[o + 2]) - M[k];
          if (d < 0) { const m = d < -0.25 ? 0.25 : -d; p[o] += field.gx * m; p[o + 1] += field.gy * m; p[o + 2] += field.gz * m; let tx = p[o] - q[o], ty = p[o + 1] - q[o + 1], tz = p[o + 2] - q[o + 2]; const nn = tx * field.gx + ty * field.gy + tz * field.gz; tx -= nn * field.gx; ty -= nn * field.gy; tz -= nn * field.gz; const l = Math.hypot(tx, ty, tz), g = l < 1e-9 ? 0 : Math.min(1, (grip * (m + 0.004)) / l); p[o] -= tx * g; p[o + 1] -= ty * g; p[o + 2] -= tz * g; }
          if (toes && p[o + 1] < toes && toe[k] === 1) for (const f of field.feet) if (p[o + 1] < f[4]) { const x = (p[o] - f[0]) / f[2], z = (p[o + 2] - f[1]) / f[3], r = x * x * x * x + z * z * z * z; if (r < 1) { const g = 1 / Math.sqrt(Math.sqrt(Math.max(r, 0.02))); p[o] = f[0] + x * g * f[2]; p[o + 2] = f[1] + z * g * f[3]; } }
          if (p[o + 1] < this.floor) p[o + 1] = this.floor; v[o] = (p[o] - q[o]) * ih; v[o + 1] = (p[o + 1] - q[o + 1]) * ih; v[o + 2] = (p[o + 2] - q[o + 2]) * ih;
        }
      }
    }
    /** what a tailor does at the last fitting: marks the hem level and takes it up or lets it down, column by column.
     *  Only for the display figure (in the try-on the garment is laid over a person afterwards), and only once the hem hangs still. */
    level() {
      if (this.loose) return; const { p, v, home, i: I, j: J, r: R, t1, tl } = this;
      for (const q of this.parts) {
        const { part, ring, rows, at } = q; if (part.type === 'tube' || part.styling || !['torso', 'dress', 'robe', 'jacket', 'drape', 'leg'].includes(part.depth)) continue;
        const from = rows >> 1, hem = j => (at + (rows - 1) * ring + (j + ring) % ring) * 3 + 1, up = [], f = [], len = []; let my = 0, mh = 0, fall = 0; for (let j = 0; j < ring; j++) fall += Math.abs(v[hem(j)]) / ring; if (fall > 0.6) continue; for (let j = 0; j < ring; j++) { my += p[hem(j)] / ring; mh += home[hem(j)] / ring; }
        for (let j = 0; j < ring; j++) { up[j] = (p[hem(j)] - my) - (home[hem(j)] - mh); let l = 0; for (let i = from + 1; i < rows; i++) { const a = (at + i * ring + j) * 3, b = a - ring * 3; l += Math.hypot(p[a] - p[b], p[a + 1] - p[b + 1], p[a + 2] - p[b + 2]); } len[j] = l || 1; }
        for (let j = 0; j < ring; j++) { const u = (up[(j + ring - 1) % ring] + 2 * up[j] + up[(j + 1) % ring]) / 4; f[j] = clamp(0.9 * u / len[j], -0.16, 0.16); }
        const end = at + ring * rows, k = a => (a - at >= (from + 1) * ring ? f[(a - at) % ring] : 0);
        for (let e = 0; e < I.length; e++) { const a = I[e], b = J[e]; if (a < at || a >= end || ((a - at) / ring | 0) === ((b - at) / ring | 0)) continue; R[e] *= 1 + (k(a) + k(b)) / 2; }
        for (let e = 0; e < t1.length; e++) { const a = t1[e]; if (a < at || a >= end) continue; const i = (a - at) / ring | 0; if (i > from) tl[e] += f[(a - at) % ring] * len[(a - at) % ring] * (i - from) / (rows - 1 - from); }
      }
    }
    /** the same, a little at a time so the page stays quick. go() returns false when the result is no longer wanted. */
    async hang(steps, go = () => true) { let t = performance.now(); for (let k = 0; k < steps; k++) { if (k === (steps * 0.5 | 0) || k === (steps * 0.75 | 0)) this.level(); this.step(1 / 60, { sub: 5, drag: k < 12 ? 6 : k < steps * 0.6 ? 1.4 : 4 }); if (performance.now() - t > 14) { await new Promise(r => setTimeout(r)); if (!go()) return false; t = performance.now(); } } this.press(); this.v.fill(0); return true; }
    /** trouser hems are pressed: the last hand's width of each leg runs round in one even line, with no corners caught on a heel */
    press() {
      const p = this.p; for (const { part, ring, rows, at } of this.parts) { if (part.type === 'tube' || part.depth !== 'leg') continue; const from = Math.max(1, rows - Math.max(4, Math.round(rows * 0.2))), t = new Float32Array(ring * 3);
        for (let i = from; i < rows; i++) { const k = 0.85 * smooth((i - from + 1) / (rows - from)); for (let e = 0; e < 9; e++) { for (let j = 0; j < ring; j++) for (let c = 0; c < 3; c++) t[j * 3 + c] = (p[(at + i * ring + (j + 1) % ring) * 3 + c] + p[(at + i * ring + (j + ring - 1) % ring) * 3 + c]) / 2; const s = e % 2 ? -0.42 : 0.6; for (let j = 0; j < ring; j++) for (let c = 0; c < 3; c++) { const o = (at + i * ring + j) * 3 + c; p[o] += (t[j * 3 + c] - p[o]) * k * s; } } }
        /* and it hangs straight: no wider at the hem than a little above it */
        const box = i => { let a = 9, b = -9, c = 9, d = -9; for (let j = 0; j < ring; j++) { const o = (at + i * ring + j) * 3; a = Math.min(a, p[o]); b = Math.max(b, p[o]); c = Math.min(c, p[o + 2]); d = Math.max(d, p[o + 2]); } return [a, b, c, d]; }, A = box(from), home = this.home, hb = i => { let a = 9, b = -9; for (let j = 0; j < ring; j++) { const x = home[(at + i * ring + j) * 3]; a = Math.min(a, x); b = Math.max(b, x); } return b - a; }, g = Math.max(1, hb(rows - 1) / Math.max(0.01, hb(from))) * 1.05;
        for (let i = from + 1; i < rows; i++) { const B2 = box(i), kx = Math.min(1, (A[1] - A[0]) * g / Math.max(0.01, B2[1] - B2[0])), kz = Math.min(1, (A[3] - A[2]) * g * 1.12 / Math.max(0.01, B2[3] - B2[2])), mx = (B2[0] + B2[1]) / 2, mz = (B2[2] + B2[3]) / 2; for (let j = 0; j < ring; j++) { const o = (at + i * ring + j) * 3; p[o] = mx + (p[o] - mx) * kx; p[o + 2] = mz + (p[o + 2] - mz) * kz; } } }
    }
    /** let it hang until it is still */
    settle(steps = 80) { for (let k = 0; k < steps; k++) { if (k === (steps * 0.5 | 0) || k === (steps * 0.75 | 0)) this.level(); this.step(1 / 60, { sub: 5, drag: k < 12 ? 6 : k < steps * 0.6 ? 1.4 : 4 }); } this.press(); this.v.fill(0); }
    get speed() { let m = 0; const v = this.v; for (let k = 0; k < v.length; k += 7) { const a = Math.abs(v[k]); if (a > m) m = a; } return m; }

    /* ───── drawing: a smooth surface through the particles, finer than they are ───── */
    outputs() {
      const T = window.FT3D.kit.three();
      for (const q of this.parts) {
        const U = this.up, { seg, rows, geometry: g } = q, cols = seg * U + 1, R = (rows - 1) * U + 1, per = cols * 2, src = g.attributes, per0 = (seg + 1) * 2, N = R * per; q.R = R; q.cols = cols;
        const lin = (a, k) => { const out = new Float32Array(N * k); for (let i = 0; i < R; i++) { const i0 = Math.min(rows - 2, (i / U) | 0), t = i / U - i0; for (let h = 0; h < 2; h++) for (let j = 0; j < cols; j++) { const j0 = Math.min(seg - 1, (j / U) | 0), s = j / U - j0, o = (i * per + h * cols + j) * k, b = (i0 * per0 + h * (seg + 1) + j0) * k, c = b + per0 * k; for (let e = 0; e < k; e++) out[o + e] = (a[b + e] * (1 - s) + a[b + k + e] * s) * (1 - t) + (a[c + e] * (1 - s) + a[c + k + e] * s) * t; } } return out; };
        q.base = lin(src.color.array, 3);
        if (U > 1) { const uv = lin(src.uv.array, 2), uv1 = lin(src.uv1.array, 2); g.setAttribute('uv', new T.BufferAttribute(uv, 2)); g.setAttribute('uv1', new T.BufferAttribute(uv1, 2)); g.setAttribute('position', new T.BufferAttribute(new Float32Array(N * 3), 3)); g.setAttribute('normal', new T.BufferAttribute(new Float32Array(N * 3), 3)); g.setAttribute('color', new T.BufferAttribute(new Float32Array(N * 3), 3));
          const flip = q.part.type === 'tube' && q.part.side < 0, idx = new Uint32Array((R - 1) * (cols - 1) * 12); let k = 0; for (let i = 0; i < R - 1; i++) for (let h = 0; h < 2; h++) for (let j = 0; j < cols - 1; j++) { const a = i * per + h * cols + j, b = a + 1, c = a + per, d = c + 1; if (flip) { idx[k++] = a; idx[k++] = c; idx[k++] = b; idx[k++] = b; idx[k++] = c; idx[k++] = d; } else { idx[k++] = a; idx[k++] = b; idx[k++] = c; idx[k++] = b; idx[k++] = d; idx[k++] = c; } } g.setIndex(new T.BufferAttribute(idx, 1)); g.userData.grid = { rows: R, cols }; }
        g.attributes.position.setUsage?.(35048); q.sign = q.part.type === 'tube' && q.part.side < 0 ? -1 : 1; q.tmp = new Float32Array(rows * seg * U * 2 * 3); q.fine = new Float32Array(R * seg * U * 2 * 3); q.nor = new Float32Array(R * seg * U * 2 * 3); q.occ = new Float32Array(R * seg * U * 2);
        /* weights of the four points a fine point is drawn from (a cubic B-spline, a little smoother than the cloth itself) */
        q.wt = Array.from({ length: U }, (_, e) => { const t = e / U, a = t * t, b = a * t, sm = [(1 - 3 * t + 3 * a - b) / 6, (4 - 6 * a + 3 * b) / 6, (1 + 3 * t + 3 * a - 3 * b) / 6, b / 6]; return sm; });
      }
    }
    write() {
      const p = this.p, U = this.up;
      for (const q of this.parts) {
        const { ring, rows, at, tmp, fine, nor, occ, wt, R, cols, geometry: g } = q, L = ring * U, per = cols * 2;
        for (let i = 0; i < rows; i++) for (let j = 0; j < ring; j++) { const a = (at + i * ring + (j + ring - 1) % ring) * 3, b = (at + i * ring + j) * 3, c = (at + i * ring + (j + 1) % ring) * 3, d = (at + i * ring + (j + 2) % ring) * 3; for (let e = 0; e < U; e++) { const w = wt[e], o = (i * L + j * U + e) * 3; for (let x = 0; x < 3; x++) tmp[o + x] = p[a + x] * w[0] + p[b + x] * w[1] + p[c + x] * w[2] + p[d + x] * w[3]; } }
        for (let i = 0; i < R; i++) { const i0 = Math.min(rows - 1, (i / U) | 0), w = wt[i % U], a = Math.max(0, i0 - 1) * L * 3, b = i0 * L * 3, c = Math.min(rows - 1, i0 + 1) * L * 3, d = Math.min(rows - 1, i0 + 2) * L * 3, edge = i0 === 0 && i % U === 0 || i === R - 1; for (let o = i * L * 3, k = 0; k < L * 3; k++, o++) fine[o] = edge ? tmp[b + k] : tmp[a + k] * w[0] + tmp[b + k] * w[1] + tmp[c + k] * w[2] + tmp[d + k] * w[3]; }
        const s = q.sign, r = 2 * U;
        for (let i = 0; i < R; i++) { const u = Math.max(0, i - 1) * L, d = Math.min(R - 1, i + 1) * L; for (let j = 0; j < L; j++) { const l = (i * L + (j + L - 1) % L) * 3, e = (i * L + (j + 1) % L) * 3, a = (u + j) * 3, b = (d + j) * 3, x1 = fine[e] - fine[l], y1 = fine[e + 1] - fine[l + 1], z1 = fine[e + 2] - fine[l + 2], x2 = fine[b] - fine[a], y2 = fine[b + 1] - fine[a + 1], z2 = fine[b + 2] - fine[a + 2]; let nx = (y1 * z2 - z1 * y2) * s, ny = (z1 * x2 - x1 * z2) * s, nz = (x1 * y2 - y1 * x2) * s; const m = Math.hypot(nx, ny, nz) || 1, o = (i * L + j) * 3; nor[o] = nx / m; nor[o + 1] = ny / m; nor[o + 2] = nz / m; } }
        /* the light that does not reach into a fold: how far the cloth either side stands above this point */
        for (let i = 0; i < R; i++) for (let j = 0; j < L; j++) { const o = (i * L + j) * 3, nx = nor[o], ny = nor[o + 1], nz = nor[o + 2]; let c = 0; for (let e = 1; e <= 2; e++) { const a = (i * L + (j + L - r * e) % L) * 3, b = (i * L + (j + r * e) % L) * 3; c += ((fine[a] + fine[b]) / 2 - fine[o]) * nx + ((fine[a + 1] + fine[b + 1]) / 2 - fine[o + 1]) * ny + ((fine[a + 2] + fine[b + 2]) / 2 - fine[o + 2]) * nz; } occ[i * L + j] = c > 0 ? Math.min(0.42, c * 1.25) : Math.max(-0.05, c * 0.12); }
        const P = g.attributes.position.array, N = g.attributes.normal.array, C = g.attributes.color.array, B = q.base;
        for (let i = 0; i < R; i++) for (let k = 0; k < per; k++) { const j = k < cols ? k : (k - 1) % L, a = (i * L + j) * 3, o = (i * per + k) * 3, v = B[o] * (1 - occ[i * L + j]); P[o] = fine[a]; P[o + 1] = fine[a + 1]; P[o + 2] = fine[a + 2]; N[o] = nor[a]; N[o + 1] = nor[a + 1]; N[o + 2] = nor[a + 2]; C[o] = C[o + 1] = C[o + 2] = v; }
        g.attributes.position.needsUpdate = g.attributes.normal.needsUpdate = g.attributes.color.needsUpdate = true; if (!q.sphere) { g.computeBoundingSphere(); g.boundingSphere.radius *= 1.3; q.sphere = true; }
      }
    }
  }
  window.FTDrape = { body, Cloth, Field, FAB };
})();
