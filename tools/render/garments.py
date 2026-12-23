"""The wardrobe: each piece = how it is cut, what it is made of, what is stitched on it, and the solid trims (collars, buttons, ribs, cords)."""
import numpy as np, math, bpy
from matplotlib.tri import Triangulation
from scipy.spatial import cKDTree
from draft import *
from paint import *
from scene import *
GOLD, WHITE, BLACK = rgb('#D4AF37'), (1, 1, 1), (0, 0, 0)
# ─────────────────────────── cutting the wide robes (agbada, boubou, haori)
def robe(F, h=.015, half=.66, hem=.30, arm=.36, neckw=.10, nf=.13, nb=.02, flare=.02, vneck=False, open_=False, taper=0, rise=.006, gap=0):
    """half: half the width of the cloth, along the arm. arm: how deep the arm opening is. A rectangle, sewn up the sides below the opening."""
    q = F.V[(abs(F.V[:, 0] - neckw) < .012) & F.tor]; zn = q[:, 2].max() + rise; NS = np.array([neckw, zn]); q = F.V[(abs(F.V[:, 0] - F.S[0]) < .012) & (F.V[:, 2] > F.S[2])]; SH = np.array([F.S[0], q[:, 2].max() + rise])
    ax = np.array([F.W[0] - F.S[0], F.W[2] - F.S[2]]); ax /= np.hypot(*ax); r = F.armgirth(.4) / 4
    sl = np.array([ax[0], ax[1] * .92]); L = (half - SH[0]) / sl[0]; TC = SH + sl * L; top_ = curve([NS, (NS + SH) / 2 + [0, .002], SH] + [SH + sl * L * t for t in (.33, .66, 1)], 80)
    B = np.array([half - taper, TC[1] - arm]); Hm = np.array([half - taper + flare, hem]); NF, NB = np.array([0, zn - nf]), np.array([0, zn - nb])
    def out(front, op):
        N = NF if front else NB; c0 = 0
        if op and gap: N = NF + [gap * .5, .0]; c0 = gap
        nk = np.array([N, NS]) if front and vneck else bez(N, [neckw * .95, N[1]], NS); R = [('o:neck', nk), ('s:sh', top_), ('o:cuff', np.array([TC, B])), ('s:si', np.array([B, Hm])), ('o:hem', bez(Hm, [half * .5, hem - .03], [c0, hem - .03]))]
        if not op: return R + [(t if t[0] == 'o' else t + 'R', flip(p)) for t, p in R[::-1]]
        return R + [('o:front', np.array([[c0, hem - .03], N]))]
    if open_: R = out(True, True); Lf = [(t + 'R' if t[0] == 's' else t, flip(p)) for t, p in R[::-1]]; P = [(Panel(R, h), -1), (Panel(Lf, h), -1)]
    else: P = [(Panel(out(True, False), h), -1)]
    g = Garment(P + [(Panel(out(False, False), h), 1)], h, bulge=.03); g.info = dict(NS=NS, NF=NF, NB=NB, SH=SH, A=B, H=Hm, hem=hem, zn=zn, TC=TC, ax=ax); return g
# ─────────────────────────── finding a flat point on the draped cloth
class Surf:
    def __init__(s, g, V):
        s.g, s.V = g, V; s.t = {}; f = g.F; n = np.cross(V[f[:, 1]] - V[f[:, 0]], V[f[:, 2]] - V[f[:, 0]]); s.N = np.zeros_like(V); [np.add.at(s.N, f[:, k], n) for k in range(3)]; s.N /= np.linalg.norm(s.N, axis=1, keepdims=True) + 1e-9
        sd = g.uvf[:, 0, 2]
        for d in (-1, 1): ff = f[sd == d]; s.t[d] = (ff, cKDTree(g.P[ff].mean(1)))
    def at(s, side, P):
        P = np.atleast_2d(np.array(P, float)); ff, kd = s.t[side]; _, K = kd.query(P, k=14); T = ff[K]; A, B, C = (s.g.P[T[..., k]] for k in range(3)); e1, e2, q = B - A, C - A, P[:, None] - A; det = e1[..., 0] * e2[..., 1] - e1[..., 1] * e2[..., 0]; det = np.where(np.abs(det) < 1e-12, 1e-12, det)
        u = (q[..., 0] * e2[..., 1] - q[..., 1] * e2[..., 0]) / det; v = (e1[..., 0] * q[..., 1] - e1[..., 1] * q[..., 0]) / det; w = np.stack([1 - u - v, u, v], -1); best = np.argmax(w.min(-1), 1); r = np.arange(len(P)); w = w[r, best]; T = T[r, best]; w = np.clip(w, -1.5, 2.5); w /= w.sum(1, keepdims=True)
        out = (s.V[T] * w[..., None]).sum(1); m = np.clip(w, 0, 1); nr = (s.N[T] * m[..., None]).sum(1); return out, nr / (np.linalg.norm(nr, axis=1, keepdims=True) + 1e-9)
def loop_sub(V, F, C):
    """one step of Loop subdivision (Blender's own takes gigabytes on these meshes). C: per-corner data, split at the midpoints"""
    n = len(V); e = np.stack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]], 1); es = np.sort(e.reshape(-1, 2), 1); u, inv, cnt = np.unique(es, axis=0, return_inverse=True, return_counts=True); inv = inv.ravel(); opp = F[:, [2, 0, 1]].reshape(-1); so = np.zeros((len(u), 3)); np.add.at(so, inv, V[opp]); bd = cnt != 2; sd = np.repeat(C[:, 0, 2] < 0, 3); f_ = np.bincount(inv, sd, len(u)); bd = bd | ((f_ > 0) & (f_ < cnt))          # a sewn edge is a crease: it subdivides as a line
    E = np.where(bd[:, None], (V[u[:, 0]] + V[u[:, 1]]) / 2, (V[u[:, 0]] + V[u[:, 1]]) * .375 + so * .125)
    k = np.zeros(n); s = np.zeros((n, 3)); ii = u[~bd]; [np.add.at(s, ii[:, a], V[ii[:, 1 - a]]) or np.add.at(k, ii[:, a], 1) for a in (0, 1)]; kb = np.zeros(n); sb = np.zeros((n, 3)); ib = u[bd]; [np.add.at(sb, ib[:, a], V[ib[:, 1 - a]]) or np.add.at(kb, ib[:, a], 1) for a in (0, 1)]
    k = np.maximum(k, 1); b = np.where(k == 3, 3 / 16, 3 / (8 * k)); W_ = V * (1 - k * b)[:, None] + s * b[:, None]; W_ = np.where((kb == 2)[:, None], V * .75 + sb * .125, np.where((kb > 0)[:, None], V, W_)); m = inv.reshape(-1, 3) + n
    a, bb, c = F.T; x, y, z = m.T; Fn = np.concatenate([np.stack(t, 1) for t in ((a, x, z), (x, bb, y), (z, y, c), (x, y, z))]); A, B, D = C[:, 0], C[:, 1], C[:, 2]; X_, Y_, Z_ = (A + B) / 2, (B + D) / 2, (D + A) / 2
    return np.concatenate([W_, E]), Fn, np.concatenate([np.stack(t, 1) for t in ((A, X_, Z_), (X_, B, Y_), (Z_, Y_, D), (X_, Y_, Z_))])
# ─────────────────────────── solid trims
def grid_faces(n, m, close=False): return [[i * m + j, i * m + j + 1, ((i + 1) % n) * m + j + 1, ((i + 1) % n) * m + j] for i in range(n if close else n - 1) for j in range(m - 1)]
def patch(S, side, x0, x1, z0, z1, up=.0016, r=.012, n=26, name='patch', shape=None, tilt=0):
    """a piece of the same cloth laid on top: a pocket, a flap, a placket"""
    nx = max(4, int((x1 - x0) / .008)); nz = max(4, int((z1 - z0) / .008)); u = np.linspace(-1, 1, nx); v = np.linspace(-1, 1, nz); G = np.array([[(x0 + x1) / 2 + a * (x1 - x0) / 2, (z0 + z1) / 2 + b * (z1 - z0) / 2] for a in u for b in v])
    if shape: G = np.array([shape(a, b, p) for (a, b), p in zip([(a, b) for a in u for b in v], G)])
    p, nn = S.at(side, G); e = np.minimum(1 - abs(np.repeat(u, nz)) * (nx - 1) / nx, 9); o = mesh_obj(name, p + nn * up, grid_faces(nx, nz), uv=G); o['flat'] = 1
    m = o.data.uv_layers[0]; m.name = 'UVm'; sd = o.modifiers.new('so', 'SOLIDIFY'); sd.thickness = .0012; sd.offset = -1; b = o.modifiers.new('b', 'SUBSURF'); b.levels = 0; b.render_levels = 1; b.boundary_smooth = 'PRESERVE_CORNERS'; return o, G, side
def tube(P, r, name='tube', n=10, close=False, flat=1.):
    P = np.array(P, float); c = len(P); t = np.gradient(P, axis=0); 
    if close: t = np.roll(P, -1, 0) - np.roll(P, 1, 0)
    t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9; up = np.tile([0, -1., .2], (c, 1)); a = np.cross(t, up); a /= np.linalg.norm(a, axis=1, keepdims=True) + 1e-9; b = np.cross(t, a); V = []
    for i in range(c): V += [P[i] + r * (a[i] * math.cos(k) + b[i] * math.sin(k) * flat) for k in np.linspace(0, 2 * np.pi, n, endpoint=False)]
    f = [[i * n + j, i * n + (j + 1) % n, ((i + 1) % c) * n + (j + 1) % n, ((i + 1) % c) * n + j] for i in range(c if close else c - 1) for j in range(n)]
    return mesh_obj(name, V, f)
def button(S, side, x, z, r=.0058, mat=None, holes=True):
    p, n = S.at(side, [[x, z]]); p, n = p[0], n[0]; a = np.cross(n, [0, 0, 1.]); a /= np.linalg.norm(a) + 1e-9; b = np.cross(n, a); prof = [(0, .0014), (.55, .0014), (.72, .0024), (.9, .0026), (1, .0016), (1, 0)]; k = 20; V, f = [], []
    for q, h in prof: V += [p + n * (h + .0022) + (a * math.cos(t) + b * math.sin(t)) * r * q for t in np.linspace(0, 2 * np.pi, k, endpoint=False)]
    for i in range(len(prof) - 1): f += [[i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j] for j in range(k)]
    o = mesh_obj('btn', V, f); o.data.materials.append(mat); 
    if holes:
        for dx, dy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
            q = p + n * .0040 + (a * dx + b * dy) * r * .2; h = mesh_obj('hole', [q + (a * math.cos(t) + b * math.sin(t)) * r * .11 for t in np.linspace(0, 2 * np.pi, 8, endpoint=False)], [list(range(8))]); h.data.materials.append(MATS['dark']())
    return o
def neckline(g, V, n=96):
    """the neck edge, from the centre front round to the centre front (or open front to open front), evenly spaced: positions, outward direction (flat), side"""
    pts = []
    for d in (-1, 1):
        ids = [i for i in g.where('o:neck') if g.side[i] in (d, 0)]; pts.append((d, ids))
    F_ = sorted([i for i in pts[0][1]], key=lambda i: g.P[i][0]); B_ = sorted([i for i in pts[1][1]], key=lambda i: -g.P[i][0])
    right = [i for i in F_ if g.P[i][0] >= -1e-6]; left = [i for i in F_ if g.P[i][0] < 1e-6]
    right = sorted(right, key=lambda i: (g.P[i][0], g.P[i][1])); left = sorted(left, key=lambda i: (g.P[i][0], -g.P[i][1])); back = [i for i in B_]
    seq = right + back + left; out = [seq[0]]
    for i in seq[1:]:
        if i != out[-1]: out.append(i)
    if len(out) > 2 and np.linalg.norm(V[out[0]] - V[out[-1]]) < .02 and out[0] == out[-1]: out = out[:-1]
    P = V[out]; d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; u = np.linspace(0, d[-1], n); L = np.stack([np.interp(u, d, P[:, k]) for k in range(3)], 1); from scipy.ndimage import gaussian_filter1d; L[1:-1] = gaussian_filter1d(L, 1.5, axis=0, mode='nearest')[1:-1]; fl = np.stack([np.interp(u, d, g.P[out][:, k]) for k in range(2)], 1); sd = np.interp(u, d, g.side[out].astype(float)); return L, fl, sd
def frame_out(L):
    c = L.mean(0); o = L - c; o[:, 2] = 0; o /= np.linalg.norm(o, axis=1, keepdims=True) + 1e-9; return o
def rib_collar(g, V, hgt=.02, thick=.0022, lean=.35, closed=True, name='ribcollar', down=.004):
    L, fl, sd = neckline(g, V); O = frame_out(L); n = len(L); pr = [(-down, .0035), (0, .0030), (hgt * .5, .0012), (hgt, -.0004 - 0)]; rows = []
    for up, ou in pr: rows.append(L + np.array([0, 0, 1.]) * up * (1 - .25 * lean) + O * (ou - lean * max(0, up)))
    A = np.stack(rows, 1).reshape(-1, 3); m = len(pr); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(L, axis=0), axis=1))]; UV = np.array([[d[i], pr[j][0]] for i in range(n) for j in range(m)])
    f = grid_faces(n, m); 
    if closed: f += [[(n - 1) * m + j, (n - 1) * m + j + 1, j + 1, j] for j in range(m - 1)]
    o = mesh_obj(name, A, f, uv=UV); o.data.uv_layers[0].name = 'UVm'; s = o.modifiers.new('so', 'SOLIDIFY'); s.thickness = thick; b = o.modifiers.new('s', 'SUBSURF'); b.levels = 0; b.render_levels = 2; return o
def shirt_collar(g, V, S, stand=.028, fall=.044, point=.074, gap=.0040, wide=.42, name='collar'):
    """a stand round the neck, a roll at its top, and a fall that lies down over the stand and the shoulders to two points at the front"""
    from scipy.ndimage import gaussian_filter1d as gf
    L, fl, sd = neckline(g, V, 110); n = len(L); O = frame_out(L); u = np.linspace(0, 1, n); e = np.minimum(u, 1 - u) * 2; Zp = np.array([0, 0, 1.]); sg = np.where(u < .5, 1., -1.) * np.sign(L[2, 0] if abs(L[2, 0]) > 1e-4 else L[8, 0]); X_ = np.array([1., 0, 0])
    st = stand * np.interp(e, [0, .10, .5, 1], [.80, .96, 1.05, 1.18]); lean = np.interp(e, [0, .3, 1], [.10, .16, .22]); top_ = L + Zp * st[:, None] - O * (st * lean)[:, None]; fr = np.clip(1 - e / .30, 0, 1)
    ln = (fall + (point - fall) * fr ** 1.6) * np.interp(e, [0, .5, 1], [1, .95, 1.0]); d = -Zp * np.interp(e, [0, .2, .45, 1], [.90, .93, .80, .97])[:, None] + O * np.interp(e, [0, .2, .45, 1], [.16, .30, .60, .26])[:, None] + X_ * (sg * wide * fr ** .8)[:, None]; d /= np.linalg.norm(d, axis=1, keepdims=True)
    tree = cKDTree(V); N = S.N; rows = [L + (top_ - L) * a + O * .0014 for a in (0, .5, 1)]; rows += [top_ + O * .0022 + Zp * .0028, top_ + O * (gap * 1.35) + Zp * .0016]; b0 = rows[-1]; up_ = np.interp(e, [0, .3, 1], [.0052, .0046, .0040])
    for q in np.linspace(.12, 1, 9):
        p = b0 + d * (ln * q)[:, None]
        for _ in range(6):                                  # it rests on the cloth below it, a finger's thickness of air near the fold
            dd, ii = tree.query(p); h = ((p - V[ii]) * N[ii]).sum(1); push = np.clip(up_ - h, 0, .05); p = p + N[ii] * push[:, None] * .7
        r = p - (L + Zp * np.minimum(st, np.maximum(p[:, 2] - L[:, 2], 0))[:, None]); out_ = (r * O).sum(1); p = p + O * np.clip(gap * 1.25 - out_, 0, .02)[:, None]; rows.append(p)
    A = np.stack(rows, 1); A[:, 3:] = gf(A[:, 3:], 1.8, axis=0, mode='nearest'); A[:, 5:] = gf(A[:, 5:], .7, axis=1, mode='nearest'); m = A.shape[1]; dd = np.r_[0, np.cumsum(np.linalg.norm(np.diff(L, axis=0), axis=1))]
    UV = np.array([[dd[i], .5 + .012 * j] for i in range(n) for j in range(m)]); o = mesh_obj(name, A.reshape(-1, 3), grid_faces(n, m), uv=UV); o.data.uv_layers[0].name = 'UVm'; s = o.modifiers.new('so', 'SOLIDIFY'); s.thickness = .0017; s.offset = 0; b = o.modifiers.new('s', 'SUBSURF'); b.levels = 0; b.render_levels = 2; b.boundary_smooth = 'PRESERVE_CORNERS'; return o
def hood(g, V, S, back=.23, front=.05, name='hood'):
    """down: it stands behind the neck, rolls over and hangs on the back in soft folds"""
    L, fl, sd = neckline(g, V, 110); n = len(L); O = frame_out(L); u = np.linspace(0, 1, n); e = np.minimum(u, 1 - u) * 2; Zp = np.array([0, 0, 1.]); tree = cKDTree(V); N = S.N; rows = []; bk = e ** 1.25
    st = .022 + .050 * bk; ln = front + (back - front) * e ** 2.0; fold = np.sin(e * 9 + 1) * .5
    for a, ou in ((0, .002), (.5, .006), (1, .004)): rows.append(L + Zp * (st * a)[:, None] - O * (.010 * a * bk)[:, None] + O * ou)
    top_ = rows[-1]; rows.append(top_ + O * (.012 + .012 * bk)[:, None] + Zp * (.007 + .008 * bk)[:, None]); rows.append(top_ + O * (.030 + .034 * bk)[:, None] + Zp * (.002 - .002 * bk)[:, None]); p0 = rows[-1]
    for j, q in enumerate(np.linspace(.12, 1, 10)):
        bulge = .040 * np.sin(np.pi * min(1, q * 1.02)) * bk + .004; p = p0 + (O * .25 + Zp * -.95) * (ln * q)[:, None]
        for _ in range(4): dd, ii = tree.query(p); h = ((p - V[ii]) * N[ii]).sum(1); push = np.clip(.010 + bulge + .006 * np.sin(e * 13 + q * 5) * bk - h, 0, .08); p = p + N[ii] * push[:, None] * .8
        rows.append(p)
    q = rows[-1]; rows.append(q - Zp * .004 * bk[:, None] - O * (.012)); A = np.stack(rows, 1); from scipy.ndimage import gaussian_filter1d; A[:, 3:] = gaussian_filter1d(A[:, 3:], 1.6, axis=0, mode='nearest'); m = A.shape[1]; d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(L, axis=0), axis=1))]
    UV = np.array([[d[i], .6 + .025 * j] for i in range(n) for j in range(m)]); o = mesh_obj(name, A.reshape(-1, 3), grid_faces(n, m), uv=UV); o.data.uv_layers[0].name = 'UVm'; s = o.modifiers.new('so', 'SOLIDIFY'); s.thickness = .0045; s.offset = 0; b = o.modifiers.new('s', 'SUBSURF'); b.levels = 0; b.render_levels = 2; return o
def edge_band(S, side, P, w=.045, up=.0028, name='band'):
    """a strip folded over an open edge, lying inwards from it. P: flat polyline of the edge"""
    P = resample(np.array(P, float), .010); Q = offset(P, w); m = 6; G = np.array([P[i] + (Q[i] - P[i]) * (j / (m - 1)) for i in range(len(P)) for j in range(m)]); p, n = S.at(side, G); o = mesh_obj(name, p + n * up, grid_faces(len(P), m), uv=G + 3); o.data.uv_layers[0].name = 'UVm'; s = o.modifiers.new('so', 'SOLIDIFY'); s.thickness = up * 1.6; s.offset = -1; b = o.modifiers.new('s', 'SUBSURF'); b.levels = 0; b.render_levels = 1; return o
def cord(S, side, P, r=.0026, lift=.004, name='cord'):
    P = curve(P, 40); p, n = S.at(side, P); return tube(p + n * lift, r, name)
# ─────────────────────────── cloth materials
def img(nt, f, cs='sRGB', interp='Cubic', ext='REPEAT'): n = nt.nodes.new('ShaderNodeTexImage'); n.image = bpy.data.images.load(f, check_existing=True); n.image.colorspace_settings.name = cs; n.interpolation = interp; n.extension = ext; return n
def cloth(name, col, rough=.8, sheen=.25, weave=900, bump=.12, tile=None, tile_m=.1, atlas=None, side=-1, vary=.05, rib=0, metal=0, spec=.35, twill=False, sheen_col=None, trans=0, rot90=False, trim=False, coat=0, crumple=.2):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N, L = nt.nodes, nt.links; b = N['Principled BSDF']; um = N.new('ShaderNodeUVMap'); um.uv_map = 'UVm'
    def mix(a, bb, f, mode='MIX'):
        x = N.new('ShaderNodeMix'); x.data_type = 'RGBA'; x.blend_type = mode; x.clamp_result = True
        for s, v in ((x.inputs[0], f), (x.inputs[6], a), (x.inputs[7], bb)):
            if hasattr(v, 'links'): L.new(v, s)
            else: s.default_value = v
        return x.outputs[2]
    c = srgb(col)
    if tile:
        mp = N.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (1 / tile_m[0], 1 / tile_m[1], 1) if isinstance(tile_m, tuple) else (1 / tile_m, 1 / tile_m, 1); 
        if rot90: mp.inputs['Rotation'].default_value = (0, 0, math.pi / 2)
        wob = N.new('ShaderNodeTexNoise'); wob.inputs['Scale'].default_value = 28; wob.inputs['Detail'].default_value = 3; L.new(um.outputs[0], wob.inputs['Vector']); vm = N.new('ShaderNodeVectorMath'); vm.operation = 'MULTIPLY_ADD'; L.new(wob.outputs['Color'], vm.inputs[0]); vm.inputs[1].default_value = (.0035,) * 3; L.new(um.outputs[0], vm.inputs[2]); L.new(vm.outputs[0], mp.inputs[0]); t = img(nt, tile); L.new(mp.outputs[0], t.inputs[0]); c = t.outputs[0]
    nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 60; nz.inputs['Detail'].default_value = 8; nz.inputs['Roughness'].default_value = .7; L.new(um.outputs[0], nz.inputs['Vector']); rp = N.new('ShaderNodeMapRange'); rp.inputs[1].default_value = .25; rp.inputs[2].default_value = .75; rp.inputs[3].default_value = 1 - vary * 2; rp.inputs[4].default_value = 1 + vary; L.new(nz.outputs[0], rp.inputs[0]); vv = N.new('ShaderNodeCombineColor'); [L.new(rp.outputs[0], vv.inputs[k]) for k in range(3)]; c = mix(c, vv.outputs[0], 1., 'MULTIPLY')
    # the weave: fine crossed waves, or a diagonal for twill, or ribs
    def wave(sc, d): w = N.new('ShaderNodeTexWave'); w.bands_direction = d; w.inputs['Scale'].default_value = sc; w.inputs['Distortion'].default_value = .6; w.inputs['Detail'].default_value = 1; L.new(um.outputs[0], w.inputs['Vector']); return w.outputs[1]
    if rib: h = wave(rib, 'X')
    elif twill: h = wave(weave * .28, 'DIAGONAL')
    else: ma = N.new('ShaderNodeMath'); ma.operation = 'MULTIPLY'; L.new(wave(weave * .3, 'X'), ma.inputs[0]); L.new(wave(weave * .3, 'Y'), ma.inputs[1]); h = ma.outputs[0]
    bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump if not rib else .75; bp.inputs['Distance'].default_value = .0006 if not rib else .0018; L.new(h, bp.inputs['Height']); nrm = bp
    cr = N.new('ShaderNodeTexNoise'); cr.inputs['Scale'].default_value = 9; cr.inputs['Detail'].default_value = 4; cr.inputs['Distortion'].default_value = .8; L.new(um.outputs[0], cr.inputs['Vector']); b2 = N.new('ShaderNodeBump'); b2.inputs['Strength'].default_value = crumple; b2.inputs['Distance'].default_value = .008; L.new(cr.outputs[0], b2.inputs['Height']); L.new(bp.outputs[0], b2.inputs['Normal']); nrm = b2
    ro = rough
    if atlas and (side, 'c') in atlas:
        ua = N.new('ShaderNodeUVMap'); ua.uv_map = 'UVMap'; ac = img(nt, atlas[(side, 'c')], ext='CLIP'); ah = img(nt, atlas[(side, 'h')], 'Non-Color', ext='CLIP'); L.new(ua.outputs[0], ac.inputs[0]); L.new(ua.outputs[0], ah.inputs[0]); c = mix(c, ac.outputs[0], ac.outputs[1]); b3 = N.new('ShaderNodeBump'); b3.inputs['Strength'].default_value = 1; b3.inputs['Distance'].default_value = .0040; L.new(ah.outputs[0], b3.inputs['Height']); L.new(nrm.outputs[0], b3.inputs['Normal']); nrm = b3
        rr = N.new('ShaderNodeMapRange'); rr.inputs[3].default_value = rough; rr.inputs[4].default_value = min(rough, .42); L.new(ac.outputs[1], rr.inputs[0]); L.new(rr.outputs[0], b.inputs['Roughness'])
    else: b.inputs['Roughness'].default_value = ro
    if hasattr(c, 'links'): L.new(c, b.inputs['Base Color'])
    else: b.inputs['Base Color'].default_value = c
    L.new(nrm.outputs[0], b.inputs['Normal']); b.inputs['Sheen Weight'].default_value = sheen; b.inputs['Sheen Roughness'].default_value = .45; b.inputs['Specular IOR Level'].default_value = spec
    if sheen_col: b.inputs['Sheen Tint'].default_value = srgb(sheen_col)
    if coat: b.inputs['Coat Weight'].default_value = coat; b.inputs['Coat Roughness'].default_value = .35
    return m
MATS = {'dark': lambda: principled('dark', Base_Color=srgb('#15110d'), Roughness=.6)[0], 'horn': lambda: principled('horn', Base_Color=srgb('#5a4028'), Roughness=.25, Coat_Weight=.5)[0], 'pearl': lambda: principled('pearl', Base_Color=srgb('#EFEBE2'), Roughness=.2, Coat_Weight=.6)[0], 'steel': lambda: principled('steel', Base_Color=srgb('#B9BCC0'), Roughness=.28, Metallic=1.)[0], 'gold': lambda: principled('gold', Base_Color=srgb('#CFA544'), Roughness=.26, Metallic=1.)[0], 'gun': lambda: principled('gun', Base_Color=srgb('#55585c'), Roughness=.35, Metallic=1.)[0]}
