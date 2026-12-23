"""The site's live mannequins: the same CC0 bodies as the pictures, posed and proportioned to the studio's drawing frame
(720 x 1150, floor at 1128), with a distance field round each one for the cloth to rest on.   python3 webbody.py <site root>"""
import sys, os, json, bpy, numpy as np
import person
from scipy.interpolate import PchipInterpolator
from scipy.spatial import cKDTree
from draft import *
from body import rot, conv, shape
ROOT = sys.argv[1]; S = .01; CX = 360; FL = 1128; A = 0.4363323; U = .00172
B = dict(crotch=664, knee=855, ankle=1078, waist=505, hip=615)
TORSO = dict(man=[[194,32,34,0],[224,34,36,0],[244,54,40,0],[260,97,45,0],[276,113,52,0],[300,115,59,1],[356,104,68,2],[430,91,62,1],[505,82,57,0],[560,88,60,0],[615,96,64,0],[664,94,61,0]],
  woman=[[194,26,28,0],[224,27,29,0],[244,43,33,0],[260,85,39,0],[276,100,46,1],[300,101,53,4],[338,96,60,9],[372,91,58,8],[430,78,51,2],[505,67,47,0],[560,86,58,-1],[615,102,66,-2],[664,99,62,-1]])
LEG = dict(man=[[630,52,45,49,0],[700,52,42,45,0],[800,51,36,38,0],[855,50,31,33,2],[930,50,33,35,-3],[1020,50,24,26,-4],[1078,50,19,21,-2],[1100,50,20,23,0]],
  woman=[[630,52,47,50,0],[700,52,43,46,0],[800,51,35,37,0],[855,50,29,31,2],[930,50,30,32,-3],[1020,50,22,24,-4],[1078,50,17,19,-2],[1100,50,18,21,0]])
def build(form):
    F = Fig('male' if form == 'man' else 'female'); H = F.b.head; lift = F.lift; P = {}
    for d, k in (('l', 1), ('r', -1)):
        u = H['lowerarm_' + d] - H['upperarm_' + d]; f = H['hand_' + d] - H['lowerarm_' + d]; P['upperarm_' + d] = [align(u, [k * np.sin(A), 0, -np.cos(A)])]; Ru = align(u, [k * np.sin(A), 0, -np.cos(A)]); g = Ru @ f
        P['lowerarm_' + d] = [Ru.T @ align(g, [k * np.sin(A * .92), -.10, -np.cos(A)]) @ Ru] if False else [align(f, u)]
        t = H['calf_' + d] - H['thigh_' + d]; hx = H['thigh_' + d][0]; an = H['foot_' + d]; want = np.array([k * .088, an[1], an[2]]) - H['thigh_' + d]; whole = an - H['thigh_' + d]; P['thigh_' + d] = [align(whole, want)]
        for q in ('index', 'middle', 'ring', 'pinky'): P[f'{q}_01_{d}'] = [((0, 1, 0), 0)]
    for k in list(P):
        if k not in F.b.head: del P[k]
    v = F.b.pose(P); G = F.b.G; jt = lambda n: (G[n] @ np.r_[H[n], 1])[:3]; face = person.raw_of('tobi' if form == 'man' else 'amara'); face = conv(face + (shape(F.sex)[F.b.used[F.grp('neck') > .5]].mean(0) - face[F.b.used[F.grp('neck') > .5]].mean(0))); v = v + (face[F.b.used] - conv(shape(F.sex))[F.b.used]) * F.grp('head', 'neck')[:, None]; low = v[:, 2].min(); v = v.copy(); v[:, 2] -= low; j = {n: jt(n) - [0, 0, low] for n in ('upperarm_l', 'hand_l', 'calf_l', 'foot_l', 'neck_01', 'thigh_l', 'head')}
    arm = F.grp('upperarm_l', 'lowerarm_l', 'hand_l', 'index', 'middle', 'ring', 'pinky', 'thumb'); wl = np.where(v[:, 0] > 0, 1, 0) * F.grp('upperarm', 'lowerarm', 'hand', 'index', 'middle', 'ring', 'pinky', 'thumb'); wr = np.where(v[:, 0] <= 0, 1, 0) * F.grp('upperarm', 'lowerarm', 'hand', 'index', 'middle', 'ring', 'pinky', 'thumb'); wa = wl + wr
    q = v[F.tor & (np.abs(v[:, 0]) < .0015)]; crotch = q[:, 2].min(); top = v[:, 2].max(); chin = v[(F.grp('head') > .9) & (np.abs(v[:, 0]) < .02) & (v[:, 1] < v[:, 1].min() + .09)][:, 2]; shz = j['upperarm_l'][2]
    zs = [0, j['foot_l'][2] + .015, j['calf_l'][2], crotch, None, shz, j['neck_01'][2], top]; waist = crotch + (shz - crotch) * (.40 if form == 'man' else .42); zs[4] = waist
    ys = [1128, 1072, 855, 668, 505, 290, 246, 74 if form == 'man' else 80]; fy = PchipInterpolator(zs, ys); y = fy(v[:, 2]); x = v[:, 0] / U; z = -v[:, 1] / U; zm = np.median(z[(wa < .1) & (y > 420) & (y < 560)]); z -= zm
    # the torso, the neck and the legs take the frame's own measurements, height by height
    rows = np.array(TORSO[form], float); leg = np.array(LEG[form], float); body = wa < .35; Y_ = np.arange(236, 672, 6.); hw, hd, zc = [], [], []
    for t in Y_:
        m = body & (np.abs(y - t) < 7) & (np.abs(x) < 200); q = np.abs(x[m]); hw.append(np.percentile(q, 99)); c = np.abs(x[m]) < 90; hd.append((z[m][c].max() - z[m][c].min()) / 2); zc.append((z[m][c].max() + z[m][c].min()) / 2)
    from scipy.ndimage import gaussian_filter1d as gf
    hw, hd, zc = (gf(np.array(a), 2.) for a in (hw, hd, zc)); want = lambda k: np.interp(Y_, rows[:, 0], rows[:, k])
    ax = gf(np.clip((want(1) - 2) / hw, .78, 1.2), 2); az = gf(np.clip((want(2) - 2) / hd, .78, 1.2), 2); up = np.clip((y - 232) / 40, 0, 1) * (1 - np.clip((y - 655) / 60, 0, 1)); fx = 1 + (np.interp(y, Y_, ax) - 1) * up * np.where(y < 300, .5, 1); fz = 1 + (np.interp(y, Y_, az) - 1) * up
    dz = (np.interp(y, Y_, want(3) - zc * az)) * up; bx, bz = x * fx, z * fz + dz
    print(form, 'scale x', ax.min().round(2), ax.max().round(2), 'z', az.min().round(2), az.max().round(2), 'crotch', round(crotch, 3), 'chin', chin.min().round(3))
    sd = np.sign(x); L = (y > 640) & body
    for t in [0]:
        yy = np.arange(690, 1100, 10.); c, w, d, e = [], [], [], []
        for h in yy:
            m = L & (np.abs(y - h) < 9)
            for r_ in (14, 20, 30): m = m if m.sum() > 16 else L & (np.abs(y - h) < r_)
            q = np.abs(bx[m]); c.append((q.max() + q.min()) / 2); w.append((q.max() - q.min()) / 2); d.append((bz[m].max() - bz[m].min()) / 2); e.append((bz[m].max() + bz[m].min()) / 2)
        c, w, d, e = (gf(np.array(a), 1.5) for a in (c, w, d, e)); wl_ = lambda k: np.interp(yy, leg[:, 0], leg[:, k]); k1 = (lambda t: t * t * (3 - 2 * t))(np.clip((y - 650) / 130, 0, 1)) * (1 - np.clip((y - 1050) / 30, 0, 1)); foot = np.clip((y - 1050) / 30, 0, 1)
        s1 = gf(np.clip(wl_(2) / w, .8, 1.2), 5); s2 = gf(np.clip(wl_(3) / d, .8, 1.2), 5); C = np.interp(y, yy, c); nx = sd * (np.interp(y, yy, wl_(1)) + (np.abs(bx) - C) * np.interp(y, yy, s1)); nz = np.interp(y, yy, wl_(4)) + (bz - np.interp(y, yy, e)) * np.interp(y, yy, s2)
        bx = np.where(L, bx + (nx - bx) * k1 + sd * (wl_(1)[-1] - c[-1]) * foot, bx); bz = np.where(L, bz + (nz - bz) * k1 + (wl_(4)[-1] - e[-1]) * foot, bz)
    # arms: carried by the shoulder, stretched along their own line so the wrist is where the sleeves expect it
    J = j['upperarm_l']; W_ = j['hand_l']; jx = 110 + (0 if form == 'man' else -6) - 3; jy = 300; Lm = np.linalg.norm(W_ - J) / U; k = 352 / Lm; ax_ = np.array([np.sin(A), np.cos(A)]); out = np.stack([bx, y, bz], 1)
    for s_, w in ((1, wl), (-1, wr)):
        px, py, pz = s_ * v[:, 0] / U - J[0] / U, -(v[:, 2] - J[2]) / U, -(v[:, 1] - J[1]) / U; t = px * ax_[0] + py * ax_[1]; n = px * ax_[1] - py * ax_[0]; tt = np.where(t > 0, np.minimum(t * k, 352 + (t - Lm) * .98), t * .9); g = 1.0 if form == 'man' else 1.0; q = np.stack([s_ * (jx + tt * ax_[0] + n * g * ax_[1]), jy + tt * ax_[1] - n * g * ax_[0], pz * g + 1], 1); ww = np.clip(w, 0, 1)[:, None]; out = out * (1 - ww) + q * ww
    # the head keeps its own proportions
    hd_ = F.grp('head'); o = np.array([0, 212, 0]); hz = v[:, 2] - (j['neck_01'][2] + .06)
    # rest the shape: a display figure, not an anatomy lesson
    Fq = np.array(F.F); T = np.concatenate([Fq[:, [0, 1, 2]], Fq[:, [0, 2, 3]]]); from scipy.sparse import coo_matrix, diags
    e = np.concatenate([Fq[:, [0, 1]], Fq[:, [1, 2]], Fq[:, [2, 3]], Fq[:, [3, 0]]]); N = len(out); Am = coo_matrix((np.ones(len(e) * 2), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (N, N)).tocsr(); Am.data[:] = 1; Am = diags(1 / np.asarray(Am.sum(1)).ravel()) @ Am
    soft = np.clip((out[:, 1] - 300) / 20, 0, 1) * np.clip((700 - out[:, 1]) / 30, 0, 1) * (wa < .5); soft = np.maximum(soft, np.where(out[:, 1] > 660, .9, .35) * (hd_ < .5) * (F.grp('hand', 'index', 'middle', 'ring', 'pinky', 'thumb', 'foot', 'ball') < .3))[:, None]
    for _ in range(34):
        for w in (.5, -.52): out = out + soft * w * (Am @ out - out)
    out[:, 1] = np.minimum(out[:, 1], FL); onhead = lambda P: np.stack([P[:, 0] / U, fy(P[:, 2] - low), -P[:, 1] / U - zm], 1); return out, T, F, onhead, face
def world(o): return np.stack([o[:, 0] * S, (FL - o[:, 1]) * S, o[:, 2] * S], 1)
def sdf(V, T, lo, hi, h, solid=True):
    """signed distance to the body on a grid, in the band the cloth needs"""
    import ctypes, subprocess
    n = np.ceil((np.array(hi) - lo) / h).astype(int) + 1; g = np.full(tuple(n), 9., np.float32); from mathutils.bvhtree import BVHTree; from mathutils import Vector
    t = BVHTree.FromPolygons([tuple(p) for p in V], T.tolist()); near = cKDTree(V); X = np.stack(np.meshgrid(*[lo[i] + np.arange(n[i]) * h for i in range(3)], indexing='ij'), -1).reshape(-1, 3); d, _ = near.query(X); band = np.where(d < .62)[0]; f = np.full(len(X), 1., np.float32)
    for i in band:
        l, nr, _, q = t.find_nearest(Vector(X[i])); s = (Vector(X[i]) - l).dot(nr); f[i] = q if s >= 0 else -q
    deep = np.where(d >= .62)[0]                               # far inside the chest? count crossings along x
    for i in deep if solid else []:
        if abs(X[i][0]) < 1.2 and 4 < X[i][1] < 9 and abs(X[i][2]) < .7: l, nr, _, q = t.find_nearest(Vector(X[i])); f[i] = 1. if (Vector(X[i]) - l).dot(nr) >= 0 else -1.
    return f.reshape(tuple(n)), n
def shoes_(V, T, f, lo, h):
    """plain slip-on shoes drawn round the feet: a loft of rounded sections along the foot, open at the ankle"""
    out, tri, base = [], [], 0
    for sd in (1, -1):
        P = V[(V[:, 0] * sd > 0) & (V[:, 1] < .62)]; low = P[P[:, 1] < .30]; z0, z1 = low[:, 2].min() - .045, low[:, 2].max() + .16; n, m = 34, 40; ts = np.linspace(0, 1, n); cx, w, top = [], [], []
        for t in ts:
            z = z0 + (z1 - z0) * t; q = P[np.abs(P[:, 2] - z) < .09]; q = q if len(q) > 6 else P[np.argsort(np.abs(P[:, 2] - z))[:20]]; k = q[q[:, 1] < .30]; k = k if len(k) else q; a, b = k[:, 0].min(), k[:, 0].max(); cx.append((a + b) / 2); w.append((b - a) / 2 + .045); top.append(min(.50, q[:, 1].max() + .03))
        from scipy.ndimage import gaussian_filter1d as gf
        cx, w, top = gf(np.array(cx), 3), gf(np.array(w), 2.5), gf(np.array(top), 2); nose = np.clip((ts - .80) / .20, 0, 1); heel = np.clip((.12 - ts) / .12, 0, 1); w = w * np.clip(1 - nose ** 3.2, 0, 1) ** .42 * np.sqrt(np.clip(1 - .75 * heel ** 2, 0, 1)); top = np.where(ts > .42, np.clip(top, .20, .44 - .20 * np.clip((ts - .42) / .5, 0, 1)), np.minimum(top, .46)) * (1 - .62 * nose ** 4); top = gf(top, 1.2); R = []
        for i, t in enumerate(ts):
            z = z0 + (z1 - z0) * t; ring = []
            for a in np.linspace(0, 2 * np.pi, m, endpoint=False):
                c, s = np.cos(a), np.sin(a); x = np.sign(c) * abs(c) ** .80; y = s; yy = .02 + (top[i] - .02) * (.5 + .5 * np.sign(y) * abs(y) ** (.62 if y < 0 else .9)); ww = w[i] * (1.0 if y < 0 else 1 - .30 * y * y); ring.append([cx[i] + x * ww, max(0, yy), z])
            R.append(ring)
        R = np.array(R)
        for i in range(n):                                    # the opening: a rounded dip round the ankle
            t = ts[i]
            if t < .44: d = np.sin(np.clip(t / .44, 0, 1) * np.pi) ** .5; j = R[i][:, 1] > top[i] * .62; R[i][j, 1] = top[i] * .62 + (R[i][j, 1] - top[i] * .62) * (1 - .55 * d)
        out.append(R.reshape(-1, 3)); cap = [R[0].mean(0), R[-1].mean(0)]; F_ = []
        for i in range(n - 1):
            for j in range(m): a, b, c, d = i * m + j, i * m + (j + 1) % m, (i + 1) * m + j, (i + 1) * m + (j + 1) % m; F_ += [[a, b, c], [b, d, c]] if True else []
        k = n * m; F_ += [[k, (j + 1) % m, j] for j in range(m)] + [[k + 1, (n - 1) * m + j, (n - 1) * m + (j + 1) % m] for j in range(m)]; out.append(np.array(cap)); F_ = np.array(F_) + base; tri.append(F_); base += k + 2
    return np.concatenate(out), np.concatenate(tri)

PART = {'torso': 0, 'arm': 1, 'hand': 2, 'leg': 3, 'neck': 4, 'head': 5, 'foot': 6}
def corners(F):
    """the skin without the eyeballs, as triangles over points that have one place on the skin picture each"""
    uv_ = person.skin_uv(); key, ids, P, UV, T = {}, None, [], [], []
    fs = [(q, t) for (g, t), q in zip(uv_, F.F) if g == 'body']; first = {}
    for q, t in fs:
        for v, w in zip(q, t): first.setdefault(v, tuple(np.round(w, 5)))
    order = sorted(first); idx = {v: i for i, v in enumerate(order)}; P = list(order); UV = [first[v] for v in order]; extra = {}
    def at(v, w):
        w = tuple(np.round(w, 5))
        if first[v] == w: return idx[v]
        k = (v, w)
        if k not in extra: extra[k] = len(P); P.append(v); UV.append(w)
        return extra[k]
    for q, t in fs: c = [at(v, w) for v, w in zip(q, t)]; T += [[c[0], c[1], c[2]], [c[0], c[2], c[3]]] if len(c) == 4 else [c]
    return np.array(P), np.array(UV), np.array(T), len(order), np.array([idx[v] for v in P[len(order):]])
def merge(V, F_, U):
    key, P, UV, T, c = {}, [], [], [], 0
    for f in F_:
        k = []
        for i, v in enumerate(f):
            q = (v, round(float(U[c + i][0]), 5), round(float(U[c + i][1]), 5))
            if q not in key: key[q] = len(P); P.append(V[v]); UV.append(q[1:])
            k.append(key[q])
        c += len(f); T += [[k[0], k[i], k[i + 1]] for i in range(1, len(k) - 1)]
    return np.array(P), np.array(UV), np.array(T)
def scalp(F, form, face, Vv):
    """how much hair grows at each point of the skin, 0 to 1"""
    raw = person.raw_of('tobi' if form == 'man' else 'amara'); uv_ = person.skin_uv(); Fs = [q for (g, _), q in zip(uv_, F.F) if g == 'body']; Vr = person.conv(raw)[F.b.used]; hw = F.grp('head') > .6; hv = Vr[hw]; C = np.array([0, (hv[:, 1].min() + hv[:, 1].max()) / 2 + .008, hv[:, 2].max() - .105]); r, n = person.hairline(*person.roots(raw, Vr, Fs, 42000), C, np.random.RandomState(5), .052 if form == 'man' else .046)
    t = cKDTree(r); k = np.array([len(x) for x in t.query_ball_point(Vr, .0075)], float); k /= np.percentile(k[k > 0], 80); return np.clip(k * 1.15 - .12, 0, 1) * (hw > 0)
if __name__ == '__main__':
    os.makedirs(ROOT + '/assets/people', exist_ok=True); meta = {}; u16 = lambda a: np.clip(np.round(a), 0, 65535).astype('<u2').tobytes(); i16 = lambda V: np.round(V * 3000).astype('<i2').tobytes()
    for form in ('man', 'woman'):
        o, T0, F, onhead, face = build(form); ids, UV, T, n0, twin = corners(F); V = world(o)[ids]
        lo = np.array([-3.4, -.1, -1.3]); hi = np.array([3.4, 10.7, 1.5]); h = .1; f, n = sdf(world(o), T0, lo, hi, h); SV, ST = shoes_(V[:n0], None, f, lo, h); f = np.minimum(f, sdf(SV, ST, lo, hi, h, False)[0]); q = np.clip(np.round(f * 200), -127, 127).astype(np.int8)   # 1 step = 0.005
        g = {k: F.grp(*w) for k, w in dict(torso=('pelvis', 'spine', 'clavicle', 'Root'), arm=('upperarm', 'lowerarm'), hand=('hand', 'index', 'middle', 'ring', 'pinky', 'thumb'), leg=('thigh', 'calf'), neck=('neck',), head=('head',), foot=('foot', 'ball')).items()}; names = list(PART); W = np.stack([g[k] for k in names], 1); part = np.array([PART[names[i]] for i in W.argmax(1)], np.uint8)[ids]; hair = scalp(F, form, face, None)[ids]
        d = open(ROOT + f'/assets/people/{form}.bin', 'wb'); d.write(i16(V)); d.write(q.transpose(2, 1, 0).tobytes()); d.close(); meta[form] = dict(verts=len(V), grid=n.tolist(), lo=lo.tolist(), h=h, shoes=[len(SV), len(ST)]); open(ROOT + f'/assets/people/{form}-shoes.bin', 'wb').write(i16(SV) + ST.astype('<u2').tobytes())
        # the pieces of the face
        raw = person.raw_of('tobi' if form == 'man' else 'amara'); raw0 = shape(F.sex); nb = F.b.used[F.grp('neck') > .5]; raw = raw + (raw0[nb].mean(0) - raw[nb].mean(0)); e = open(ROOT + f'/assets/people/{form}-face.bin', 'wb'); meta[form]['face'] = {}
        for name, pc in (('eyes', 'eyes_high-poly'), ('brows', 'eyebrows_' + ('eyebrow001' if form == 'man' else 'eyebrow009')), ('lashes', 'eyelashes_eyelashes0' + ('1' if form == 'man' else '4'))):
            X, F2, U2 = person.fit(pc, raw); P, U_, T_ = merge(world(onhead(X)), F2, U2); meta[form]['face'][name] = [len(P), len(T_)]; e.write(i16(P)); e.write(u16(U_ * 65535)); e.write(T_.astype('<u2').tobytes())
        e.close(); open(ROOT + f'/assets/people/{form}-hair.bin', 'wb').write(np.round(hair * 255).astype(np.uint8).tobytes()); np.savez('out/web-' + form, V=np.concatenate([V, SV]), T=np.concatenate([T, ST + len(V)])); print(form, len(V), n0, len(T), V.min(0).round(2), V.max(0).round(2), meta[form]['face'], flush=True)
        topo = (T, UV, part, twin, n0)
    T, UV, part, twin, n0 = topo; open(ROOT + '/assets/people/faces.bin', 'wb').write(T.astype('<u2').tobytes() + u16(UV * 65535) + twin.astype('<u2').tobytes() + part.tobytes()); json.dump(dict(faces=len(T), verts=len(UV), twins=len(twin), forms=meta, scale=3000, step=.005, parts=PART), open(ROOT + '/assets/people/meta.json', 'w'))
