"""Dressing with our own cloth solver (cloth.c). Each layer rests on the body plus the thickness of what is under it, so layers never snag."""
import ctypes, os, subprocess, numpy as np, time
from scipy.spatial import cKDTree, ConvexHull
from scipy.ndimage import gaussian_filter, grey_dilation
from draft import *
SO = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cloth.so')
if not os.path.exists(SO): subprocess.check_call(['gcc', '-O3', '-march=native', '-ffast-math', '-shared', '-fPIC', '-o', SO, SO[:-2] + 'c', '-lm'])
L_ = ctypes.CDLL(SO)
# stretch compliance, bend compliance, air drag, thickness
FAB = {'jersey': (2e-7, 2.2e-4, 1.1), 'cotton': (6e-8, 7e-5, 1.2), 'poplin': (5e-8, 1.4e-4, 1.3), 'linen': (6e-8, 7e-5, 1.2), 'nylon': (4e-8, 9e-5, 1.2), 'silk': (1.0e-7, 4e-4, 1.1), 'brocade': (4e-8, 3e-5, 1.1), 'fleece': (1e-7, 3e-5, 1.2)}
def cons(g, fab, shrink=()):
    F, P, n = g.F, g.P, len(g.P); e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1); u, inv = np.unique(e, axis=0, return_inverse=True); inv = inv.ravel(); opp = np.concatenate([F[:, 2], F[:, 0], F[:, 1]]); cs, cb, dr = FAB[fab]
    r = np.linalg.norm(P[u[:, 0]] - P[u[:, 1]], axis=1); k = np.ones(n)
    for ids, d, f in shrink: near = cKDTree(P[ids]).query(P)[0] < d; k[near] = np.minimum(k[near], 1 - f)
    ho = np.abs(P[u[:, 0], 0] - P[u[:, 1], 0]) / np.maximum(r, 1e-9); kk = np.minimum(k[u[:, 0]], k[u[:, 1]]); r = r * (1 - (1 - kk) * ho)
    o = np.argsort(inv, kind='stable'); si = inv[o]; first = np.searchsorted(si, np.arange(len(u))); cnt = np.bincount(inv, minlength=len(u)); two = cnt == 2; a, b = opp[o[first[two]]], opp[o[np.minimum(first[two] + 1, len(o) - 1)]]; sa, sb = g.side[a], g.side[b]; same = ~((sa * sb) < 0); a, b = a[same], b[same]; rb = np.linalg.norm(P[a] - P[b], axis=1)
    # ties that stop long cloth from stretching: points a hand apart down the cloth, one-way
    A_, B_, R_ = [], [], []
    for sd in (-1, 1):
        ids = np.where((g.side == sd) | (g.side == 0))[0]; t = cKDTree(P[ids])
        for dx, dz in ((0, -.09), (0, -.24), (.07, -.07), (-.07, -.07)):
            d, j = t.query(P[ids] + [dx, dz]); ok = d < g.h * .7; A_.append(ids[ok]); B_.append(ids[j[ok]]); R_.append(np.linalg.norm(P[ids[ok]] - P[ids[j[ok]]], axis=1) * 1.004)
    ta, tb, tr = map(np.concatenate, (A_, B_, R_)); hl = np.isin(ta, np.where(k < 1)[0]) | np.isin(tb, np.where(k < 1)[0]); ta, tb, tr = ta[~hl], tb[~hl], tr[~hl]
    ea = np.r_[u[:, 0], a, ta]; eb = np.r_[u[:, 1], b, tb]; er = np.r_[r, rb, tr]; ec = np.r_[np.full(len(u), cs), np.full(len(a), cb), np.full(len(ta), 1e-7)]; et = np.r_[np.zeros(len(u)), np.zeros(len(a)), np.ones(len(ta))]
    p = np.random.RandomState(2).permutation(len(ea)); m = er[p] > 1e-6; p = p[m]; return ea[p].astype(np.int32), eb[p].astype(np.int32), er[p].astype(np.float32), ec[p].astype(np.float32), et[p].astype(np.int32), dr
def normals(V, quads): n = np.zeros_like(V); a, b, c, d = (V[quads[:, k]] for k in range(4)); q = np.cross(c - a, d - b); [np.add.at(n, quads[:, k], q) for k in range(4)]; return n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-9)
def c_(a): return a.ctypes.data_as(ctypes.c_void_p)
class Sim:
    def __init__(s, g, fab, X, margin, shrink=(), pins=None, selfc=True, thick=None, sub=14, iters=2, fric=.35):
        s.g = g; s.n = len(X); s.X = X.astype(np.float32).copy(order='C'); s.V = np.zeros_like(s.X); s.c = cons(g, fab, shrink); s.w = np.ones(s.n, np.float32); s.pins = pins; s.margin = margin; s.sub, s.iters, s.fric = sub, iters, fric
        if pins is not None: s.w[pins[0]] = 0
        s.th = thick or g.h * .62; s.selfc = int(selfc); se = np.array([any(t.startswith('s:') for t in tg) for tg in g.tag]); d = cKDTree(g.P[se]).query(g.P)[0] if se.any() else np.full(s.n, 9.); s.on = (d > s.th * 1.3).astype(np.int32); s.flat = g.P.astype(np.float32).copy(order='C'); s.side = g.side.astype(np.int32); s.p = s.X.copy()
    def step(s, b0, b1, bn, p1=None, g=9.81, drag=None, dt=.04, air=(0, 0, 0)):
        ea, eb, er, ec, et, dr = s.c; q = s.X.copy(); 
        if p1 is not None and s.pins is not None: q[s.pins[0]] = p1
        b0, b1, bn = (np.ascontiguousarray(a, np.float32) for a in (b0, b1, bn)); f = ctypes.c_float; ar = np.array(air, np.float32)
        L_.frame(s.n, c_(s.X), c_(s.V), c_(s.w), c_(s.p), c_(q), len(ea), c_(ea), c_(eb), c_(er), c_(ec), c_(et), len(b0), c_(b0), c_(b1), c_(bn), f(s.margin), f(s.fric), f(g), f(dr if drag is None else drag), f(dt), s.sub, s.iters, s.selfc, c_(s.on), f(s.th), c_(s.flat), c_(s.side), c_(ar)); s.p = s.X.copy()
def wrap(F, g, off):
    """lay the flat panels on the figure: the front on its front, the back on its back"""
    V = F.V; R = .008; x0, z0 = V[:, 0].min() - .5, -.2; nx, nz = int((V[:, 0].max() + .5 - x0) / R), int((V[:, 2].max() + .3 - z0) / R); X = np.zeros((len(g.P), 3)); X[:, 0] = g.P[:, 0]; X[:, 2] = g.P[:, 1]; mid = np.full((nx, nz), np.nan); fr = np.full((nx, nz), 9.); bk = np.full((nx, nz), -9.); q = np.asarray([f for f in F.F]); C = np.concatenate([V, V[q].mean(1), (V[q[:, 0]] + V[q[:, 1]]) / 2, (V[q[:, 1]] + V[q[:, 2]]) / 2]); i, k = ((C[:, 0] - x0) / R).astype(int), ((C[:, 2] - z0) / R).astype(int); np.minimum.at(fr, (i, k), C[:, 1]); np.maximum.at(bk, (i, k), C[:, 1])
    from scipy.ndimage import minimum_filter, maximum_filter
    fr = minimum_filter(fr, 3); bk = maximum_filter(bk, 3); em = fr > 8; from scipy.ndimage import distance_transform_edt as edt; m = np.where(em, 0, (fr + bk) / 2); idx = edt(em, return_distances=False, return_indices=True); m = m[tuple(idx)]; m = gaussian_filter(m, 3); fr = np.where(em, m, fr); bk = np.where(em, m, bk); fr = np.minimum(gaussian_filter(fr, 1.6), fr); bk = np.maximum(gaussian_filter(bk, 1.6), bk)
    i, k = ((g.P[:, 0] - x0) / R).astype(int).clip(0, nx - 1), ((g.P[:, 1] - z0) / R).astype(int).clip(0, nz - 1); X[:, 1] = np.where(g.side < 0, fr[i, k] - off, np.where(g.side > 0, bk[i, k] + off, m[i, k])); return X
from scipy.spatial.transform import Rotation as Ro, Slerp
def rmat(l): M = np.eye(3); [M := (rot(*e) if isinstance(e, tuple) else e) @ M for e in l]; return M
def between(P0, P1, t):
    out = {}
    for b in set(P0) | set(P1):
        if b == 'move': continue
        out[b] = [Slerp([0, 1], Ro.from_matrix([rmat(P0.get(b, [])), rmat(P1.get(b, []))]))(t).as_matrix()]
    return out
class Shell:
    """the body as the cloth feels it: skin without head, hands and feet, a point every centimetre or so"""
    def __init__(s, F, hands=False):
        w = F.grp('head', 'foot', 'ball', *(() if hands else ('hand', 'index', 'middle', 'ring', 'pinky', 'thumb'))); q = np.asarray(F.F); keep = w[q].max(1) < .5; s.all = q; s.q = q[keep]; s.v = np.unique(s.q); e = np.concatenate([s.q[:, [0, 1]], s.q[:, [1, 2]], s.q[:, [2, 3]], s.q[:, [3, 0]]]); s.e = np.unique(np.sort(e, 1), axis=0)
        V = F.V; L = np.linalg.norm(V[s.e[:, 0]] - V[s.e[:, 1]], axis=1); s.e = s.e[L > .012]; s.F = F
    def at(s, V): N = normals(V, s.all); P = np.concatenate([V[s.v], (V[s.e[:, 0]] + V[s.e[:, 1]]) / 2, V[s.q].mean(1)]); n = np.concatenate([N[s.v], N[s.e[:, 0]] + N[s.e[:, 1]], N[s.q].sum(1)]); return P, n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-9)
def tuck(V, g, over, og, it=2):
    """a layer that shows through the one above it is put back just under it"""
    from mathutils.bvhtree import BVHTree
    from mathutils import Vector
    t = BVHTree.FromPolygons([tuple(p) for p in over], og.F.tolist()); V = V.copy()
    for i in range(len(V)):
        loc, nr, _, d = t.find_nearest(Vector(V[i]), .075)
        if loc is None or d < 1e-6: continue
        dv = Vector(V[i]) - loc; h = dv.dot(nr)
        if h > -.0025 and h > .72 * d: V[i] = np.array(loc - nr * .0035)
    return V
def covered(V, g, over, og, rings=3):
    """points of a layer that have another layer over them (well inside its edge): these are never drawn"""
    from mathutils.bvhtree import BVHTree
    from mathutils import Vector
    from scipy.sparse import coo_matrix
    F = g.F; N = np.zeros_like(V); n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); [np.add.at(N, F[:, k], n) for k in range(3)]; N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-9; t = BVHTree.FromPolygons([tuple(p) for p in over], og.F.tolist()); c = np.array([t.ray_cast(Vector(p - q * .02), Vector(q), .11)[0] is not None for p, q in zip(V, N)])
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); A = coo_matrix((np.ones(len(e) * 2), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (len(V),) * 2).tocsr()
    for _ in range(rings): c = c & (A @ (~c).astype(float) == 0)
    return c
def tidy(F, garments, body, Vs):
    """one moment of a walk, made fit to be looked at: smooth, outside the body, each layer inside the next, and what nobody can see left out"""
    from drape import smooth, outside
    sh = Shell(F); shh = Shell(F, True); out = []
    for q, ((g, fab, op), V) in enumerate(zip(garments, Vs)):
        V = seamline(g, smooth(g, V, 3), 24); V = outside(V, None, [(body, [list(map(int, x)) for x in (shh if op.get('hands') else sh).all])], .003 + .002 * q, it=4, g=g)
        for r in range(q): out[r] = tuck(out[r], garments[r][0], V, g)
        out.append(V)
    for r in range(len(out) - 2, -1, -1): out[r] = tuck(out[r], garments[r][0], out[r + 1], garments[r + 1][0])
    cov = [np.any([covered(out[q], garments[q][0], out[r], garments[r][0], 2) for r in range(q + 1, len(out))], axis=0) if q + 1 < len(out) else np.zeros(len(out[q]), bool) for q in range(len(out))]
    class B: F = np.concatenate([sh.all[:, [0, 1, 2]], sh.all[:, [0, 2, 3]]])
    return out, cov, np.any([covered(body, B, V, g[0], 1) for V, g in zip(out, garments)], axis=0)
def ground(F, P): v = F.at(P); v[:, 2] -= v[:, 2].min(); return v
def dress(F, garments, pose, cycle=None, log=True, nw=28):
    """garments from the inside out: (Garment, fabric, opts). cycle(phase) -> pose. Returns settled layers, body, and the frames of one walking cycle"""
    from drape import pins, smooth, outside
    sh = Shell(F); shh = Shell(F, True); fr = [ground(F, F.P0)] * 12; dz = fr[0][:, 2].min()
    for t in np.linspace(0, 1, 25)[1:]: fr.append(ground(F, between(F.P0, pose, t * t * (3 - 2 * t))))
    fr += [fr[-1]] * 12; st = len(fr); walk = [ground(F, cycle(p)) for p in np.linspace(0, 1, nw + 1)[1:]] if cycle else []; fr += walk + [fr[-1] if not walk else walk[-1]] * 14; Sb = [sh.at(v) for v in fr]; Sh = [shh.at(v) for v in fr]; out, mov = [], []; under = []
    for k, (g, fab, op) in enumerate(garments):
        t0 = time.time(); m = op.get('margin', .0035 + .0055 * k); X = wrap(F, g, m + .004); S_ = Sh if op.get('hands') else Sb; op = {**op, 'off': max(op.get('off', 0), m)}; pn = pins(F, g, op); X[:, 0] += op.get('open', 0) * np.sign(X[:, 0]) * (g.side < 0) * np.clip(1 - np.abs(X[:, 0]) / g.info['SH'][0], 0, 1) * (X[:, 2] < g.info['NF'][1] + .05) if op.get('open') else 0; s = Sim(g, fab, X, m, [(g.where(t), d, f) for t, d, f in op.get('shrink', [])], (pn[0],) if pn else None, selfc=op.get('selfc', True)); fol = None
        if pn: fol = (pn[1], pn[2]); s.p[pn[0]] = pn[1]
        rec = []
        for i in range(1, len(fr)):
            g_ = 9.81 * np.clip((i - 5) / 10, .08, 1); p1 = fol[0] + (fr[i][fol[1]] - F.V[fol[1]]) if fol else None; s.step(S_[i-1][0], S_[i][0], S_[i][1], p1, g=g_, drag=14 if i < 8 else 5 if i < 14 else None)
            if walk and st - 1 <= i < st + nw: rec.append(s.X.copy())
        V = seamline(g, smooth(g, s.X.astype(float), 3), 24); V = outside(V, None, [(fr[-1], [list(map(int, x)) for x in (shh if op.get('hands') else sh).all])], .003, it=3, g=g)
        for q in range(len(out)): out[q] = tuck(out[q], under[q][1], V, g)
        under.append((V, g)); out.append(V); mov.append(rec)
        if log: print('  ', g.name, len(g.P), round(time.time() - t0, 1), 's', V.min(0).round(2), V.max(0).round(2), flush=True)
    cov, mc = [], []
    for q in range(len(out)):
        c = np.zeros(len(out[q]), bool); cw = [np.zeros(len(out[q]), bool) for _ in mov[q]]
        for r in range(q + 1, len(out)):
            c |= covered(out[q], garments[q][0], out[r], garments[r][0])
            for j in range(len(cw)): cw[j] |= covered(mov[q][j].astype(float), garments[q][0], mov[r][j].astype(float), garments[r][0])
        cov.append(c); mc.append(np.array(cw))
    class B: F = np.concatenate([sh.all[:, [0, 1, 2]], sh.all[:, [0, 2, 3]]])
    bc = np.zeros(len(F.V), bool); bw = [np.zeros(len(F.V), bool) for _ in walk]
    for r in range(len(out)):
        bc |= covered(fr[-1], B, out[r], garments[r][0], 1)
        for j in range(len(bw)): bw[j] |= covered(walk[j], B, mov[r][j].astype(float), garments[r][0], 1)
    return out, fr[-1], mov, walk, cov, mc, bc, np.array(bw)
def seamline(g, V, it=60, reach=.035):
    """a sewn edge runs in one clean line: smooth along each seam only, and carry the cloth beside it along"""
    from scipy.sparse import coo_matrix, diags
    F = g.F; sd = np.array([-1 if g.side[f].min() < 0 else 1 for f in F]); e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); q = np.tile(sd, 3); e = np.sort(e, 1); u, k = np.unique(e, axis=0, return_inverse=True); k = k.ravel(); a = np.zeros(len(u)); b = np.zeros(len(u)); np.add.at(a, k, q < 0); np.add.at(b, k, q > 0); m = u[(a > 0) & (b > 0)]; n = len(V)
    if not len(m): return V
    A = coo_matrix((np.ones(2 * len(m)), (np.r_[m[:, 0], m[:, 1]], np.r_[m[:, 1], m[:, 0]])), (n, n)).tocsr(); deg = np.asarray(A.sum(1)).ravel(); mid = deg == 2; W = V.copy(); D = diags(1 / np.maximum(deg, 1)) @ A
    for _ in range(it): L = D @ W - W; W[mid] += .5 * L[mid]
    s = np.where(deg > 0)[0]; d, j = cKDTree(g.P[s]).query(g.P, k=4); w = np.exp(-(d / (reach * .4)) ** 2); d0 = d[:, 0]; w /= w.sum(1, keepdims=True) + 1e-12; off = (W - V)[s]; fall = np.clip(1 - d0 / reach, 0, 1) ** 2 * (3 - 2 * np.clip(1 - d0 / reach, 0, 1)); return V + (off[j] * w[:, :, None]).sum(1) * fall[:, None]
def apart(g, V, reach=.09, gap=.0045):
    """beside a seam the front and the back of a hanging piece lie almost on each other: keep them the right way round"""
    sm = np.where(g.side == 0)[0]; f = np.where(g.side < 0)[0]; b = np.where(g.side > 0)[0]
    if not len(sm): return V
    d0 = cKDTree(g.P[sm]).query(g.P)[0]; V = V.copy()
    for a, o, sg in ((f, b, 1), (b, f, -1)):
        for _ in range(3):
            a_ = a[d0[a] < reach]; d, j = cKDTree(g.P[o]).query(g.P[a_], k=3); ok = d[:, 0] < .02; a_, d, j = a_[ok], d[ok], j[ok]; w = 1 / (d + 1e-5); w /= w.sum(1, keepdims=True); y = (V[o, 1][j] * w).sum(1); need = np.minimum(gap, d0[a_] * .35); m = (y - V[a_, 1]) * sg; q = np.maximum(0, need - m); V[a_, 1] -= sg * q * .5
    return V
def hang(p, N=90):
    g, i = p.g, p.g.info; top_ = p.hang == 'top'; x, z = g.P[:, 0], g.P[:, 1]; X = g.V0.copy(); r = np.random.RandomState(1); X[:, 1] += .002 * np.sin(x * 37 + z * 9)
    if top_: sh = np.concatenate([g.where('s:sh'), g.where('s:shR')]); ex = i['SH'][0] - .004; on = sh[np.abs(x[sh]) < ex]; d = cKDTree(g.P[on]).query(g.P)[0]; q = np.where((d < .0125) & (np.abs(x) < ex + .004))[0]; D = X[q].copy(); D[:, 1] = np.sign(X[q, 1]) * np.minimum(.0085, .0045 + d[q] * .5) - .010 * (1 - (np.abs(x[q]) / ex) ** 2) + .004; D[:, 0] *= .985
    else: q = np.where(z > i['wz'] - .024)[0]; D = X[q].copy(); D[:, 0] = x[q] * .925 + .006 * np.sin(x[q] * 62); D[:, 1] = np.sign(X[q, 1]) * .0042
    s = Sim(g, p.fab, X, .003, [(g.where(t), d_, f) for t, d_, f in p.opts.get('shrink', [])], (q,), selfc=True); o = np.zeros((1, 3), np.float32) + 99; X0 = X[q].copy()
    for k in range(N): t = min(1, (k + 1) / 14); a = 1.4 * max(0, 1 - k / 34); s.step(o, o, o * 0, X0 * (1 - t) + D * t, drag=5 if k < 10 else 1.6 if k < 60 else 4, air=(a * np.sin(k * .9), a * 2.4 * np.cos(k * .7), 0))
    from drape import smooth
    return apart(g, seamline(g, smooth(g, s.X.astype(float), 3)))
