"""Helpers for dressing and hanging: smoothing, keeping layers apart, where a garment is held, and the hangers."""
import bpy, numpy as np, time, sys
from scene import *
from draft import *
from scipy.spatial import cKDTree
def smooth(g, V, it=5):
    """take the solver's grain out of the cloth (Taubin: no shrinking). Open edges only slide along themselves."""
    from scipy.sparse import coo_matrix, diags
    F = g.F; n = len(V); e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); e = np.sort(e, 1); u, c = np.unique(e, axis=0, return_counts=True); bd = u[c == 1]; isb = np.zeros(n, bool); isb[bd.ravel()] = True; k = u[~(isb[u[:, 0]] | isb[u[:, 1]])]; half = u[isb[u[:, 0]] ^ isb[u[:, 1]]]
    i, j = [], []
    for a, b in ((k[:, 0], k[:, 1]), (k[:, 1], k[:, 0]), (bd[:, 0], bd[:, 1]), (bd[:, 1], bd[:, 0])): i.append(a); j.append(b)
    q = half[isb[half[:, 0]]]; i.append(q[:, 1]); j.append(q[:, 0]); q = half[isb[half[:, 1]]]; i.append(q[:, 0]); j.append(q[:, 1])
    A = coo_matrix((np.ones(sum(map(len, i))), (np.concatenate(i), np.concatenate(j))), (n, n)).tocsr(); A = diags(1 / np.maximum(1, np.asarray(A.sum(1)).ravel())) @ A
    for _ in range(it):
        for w in (.55, -.57): V = V + w * (A @ V - V)
    return V
def lerp(a, b, t): return a + (b - a) * t
def outside(V, F_, under, gap, it=6, g=None, tris=None, hold=None):
    """keep a layer outside what is under it: points that ended up inside are carried to the surface, and the cloth round them eased after them"""
    from mathutils.bvhtree import BVHTree
    from scipy.sparse import coo_matrix, diags
    V = V.copy(); trees = [BVHTree.FromPolygons([tuple(p) for p in v], [tuple(f) for f in f_]) for v, f_ in under]; F3 = g.F; n = len(V); e = np.concatenate([F3[:, [0, 1]], F3[:, [1, 2]], F3[:, [2, 0]]]); A = coo_matrix((np.ones(len(e) * 2), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (n, n)).tocsr(); A.data[:] = 1; A = diags(1 / np.maximum(1, np.asarray(A.sum(1)).ravel())) @ A; moved = np.zeros(n)
    for k in range(it):
        cnt = 0
        for t, lim in zip(trees, [.10] + [.035] * 9):
            for i in range(n):
                loc, nr, _, dist = t.find_nearest(Vector(V[i]), lim)
                if loc is None: continue
                h = (Vector(V[i]) - loc).dot(nr)
                if h < gap: d = np.array(nr) * (gap - h) if h > -.002 else np.array(loc + nr * gap) - V[i]; V[i] += d; moved[i] = 1; cnt += 1
        if k < it - 1:
            for _ in range(3): moved = np.maximum(moved, .8 * (A @ moved))
            w = (np.clip(moved, 0, 1) * .5)[:, None]; V = V + w * (A @ V - V)
        if not cnt: break
    return V
def pins(F, g, op):
    """what a wearer's body holds up: a waistband at the waist; the back of the neck and the inner shoulder of a coat. -> ids, place at the cutting pose, body vertex to follow"""
    V = F.V; T = np.where(F.tor)[0]; ids, pos = [], []
    if g.info.get('waist'):
        wz, q = g.info['wz'], g.info['gw'] / 4; b = V[T][np.abs(V[T][:, 2] - wz) < .010]; h = b[ConvexHull(b[:, :2]).vertices][:, :2]; h = h[np.argsort(np.arctan2(h[:, 0], -h[:, 1] + b[:, 1].mean()))]; c = h.mean(0); L = np.concatenate([h, h[:1]]); d = np.r_[0, np.cumsum(np.hypot(*np.diff(L, axis=0).T))]; per = d[-1]
        f0 = np.argmin(np.abs(L[:-1, 0]) + (L[:-1, 1] > c[1]) * 9); s0 = d[f0]; at = lambda u: np.stack([np.interp((s0 + u * per) % per, d, L[:, k]) for k in (0, 1)], -1)
        for i in np.where(g.P[:, 1] > wz - .030)[0]:
            x, sd = g.P[i][0] / q, g.side[i]; x = np.clip(x, -1, 1); u = x * .25 if sd <= 0 else (.5 - x * .25); p = at(u); o = p - c; o /= np.hypot(*o); ids.append(i); pos.append([p[0] + o[0] * op.get('off', .005), p[1] + o[1] * op.get('off', .005), g.P[i][1]])
    elif op.get('coat'):
        NS = g.info['NS']; NB = g.info['NB']
        for i in range(len(g.P)):
            x, z = g.P[i]; sh = any(t.startswith('s:sh') for t in g.tag[i]); nk = 'o:neck' in g.tag[i] and g.side[i] > 0
            if sh and abs(x) < NS[0] + op['coat']: q = T[(np.abs(V[T][:, 0] - x) < .014)]; q = q[np.argmax(V[q][:, 2])]; ids.append(i); pos.append(V[q] + [0, 0, op.get('off', .008)])
            elif nk: q = T[(np.abs(V[T][:, 0] - x) < .014) & (np.abs(V[T][:, 2] - z) < .02)]; 
            if nk and not sh and len(q): q = q[np.argmax(V[q][:, 1])]; ids.append(i); pos.append(V[q] + [0, op.get('off', .008), 0])
    if not ids: return None
    pos = np.array(pos); return np.array(ids), pos, cKDTree(V).query(pos)[1]

def hanger_mesh(kind, i, name='hanger', off=0.):
    """kind top: a shaped wooden hanger under the shoulder line. kind waist: a wooden clamp bar."""
    obs = []; wood = wood_mat()
    if kind == 'top':
        NS, SH = i['NS'], i['SH']; ex = SH[0] - .012 if SH[0] > .1 else .16; zt = i['zn'] + .012; pts = np.array([[0, zt], [NS[0] * .55, zt - .004], [NS[0], NS[1] - .020], [(NS[0] + ex) / 2, (NS[1] + SH[1]) / 2 - .021], [ex, SH[1] - .030]]); c = curve(pts, 26); n = 14; V, f = [], []; L = np.concatenate([c[::-1][:-1] * [-1, 1], c]); L = np.array(L); u = np.linspace(-1, 1, len(L)); t = np.gradient(L, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True)
        for (x, z), a, (tx, tz) in zip(L, u, t):
            e = abs(a); hh = np.interp(e, [0, .75, .97, 1], [.0135, .0115, .010, .004]); dd = np.interp(e, [0, .6, .97, 1], [.0065, .008, .013, .004]); y = off - .020 * (1 - e ** 2) + .010
            for k in np.linspace(0, 2 * np.pi, n, endpoint=False): r = np.array([np.sign(np.cos(k)) * abs(np.cos(k)) ** .75, np.sign(np.sin(k)) * abs(np.sin(k)) ** .75]); V.append([x - tz * hh * r[0], y + dd * r[1], z + tx * hh * r[0]])
        m = len(L); f = [[a * n + b, a * n + (b + 1) % n, (a + 1) * n + (b + 1) % n, (a + 1) * n + b] for a in range(m - 1) for b in range(n)] + [list(range(n))[::-1], [(m - 1) * n + b for b in range(n)]]; o = mesh_obj(name, V, f); obs.append((o, wood)); top_z = zt + .008; y0 = off - .010
    else:
        w = i['gw'] / 4 + .012; z = i['wz'] - .008
        for y in (-.0105, .0105):
            o = rbox((0, off + y, z + .004), (w, .0062, .0155), name); obs.append((o, wood))
        o = rbox((0, off, z + .012), (.012, .0185, .010), 'clip'); obs.append((o, 'steel')); top_z = z + .018; y0 = off
    th = np.linspace(-np.pi / 2, np.pi * 1.05, 26); R_ = .019; hook = [(0, y0, top_z + q) for q in np.linspace(-.006, .030, 6)] + [(R_ * np.cos(a) * 1.0, y0, top_z + .030 + R_ + R_ * np.sin(a)) for a in th[1:]]; from garments import tube, MATS
    h = tube(hook, .0017, 'hook', 8); obs.append((h, 'steel')); top = top_z + .030 + 2 * R_
    for o, mt in obs: o.data.materials.append(mt if not isinstance(mt, str) else MATS[mt]())
    return [o for o, _ in obs], top
def inside_cloth(hs, V, F, i):
    """the wood sits inside the shoulders: every point of it that has cloth in front and behind is kept between the two, and under the seam"""
    from mathutils.bvhtree import BVHTree
    t = BVHTree.FromPolygons([tuple(p) for p in V], F.tolist()); o = hs[0]; v = np.zeros(len(o.data.vertices) * 3); o.data.vertices.foreach_get('co', v); v = v.reshape(-1, 3)
    def cast(x, z):
        a = t.ray_cast(Vector((x, -1, z)), Vector((0, 1, 0)), 2)[0]; b = t.ray_cast(Vector((x, 1, z)), Vector((0, -1, 0)), 2)[0]; return (a[1], b[1]) if a is not None and b is not None and b[1] - a[1] > .002 else None
    S = V[np.concatenate([i['sh']])] if i.get('sh') is not None else None
    for k in range(len(v)):
        x, y, z = v[k]
        if i.get('ex'): x = float(np.clip(x, -i['ex'] + .045, i['ex'] - .045))
        if S is not None and S[:, 0].min() - .006 < x < S[:, 0].max() + .006:
            n = np.abs(S[:, 0] - x) < .012                      # the highest the cloth is just here (a wide robe folds back under itself)
            if n.any(): z = max(z - .012, min(z, S[n, 2].max() - .006))
        c = cast(x, z)
        if c: a, b = c; g = min(.0055, (b - a) * .42); y = np.clip(y, a + g, b - g)
        v[k] = x, y, z
    o.data.vertices.foreach_set('co', v.ravel()); o.data.update()
def rbox(c, r, name):
    import bmesh; bm = bmesh.new(); bmesh.ops.create_cube(bm, size=2.); m = bpy.data.meshes.new(name); bm.to_mesh(m); bm.free(); o = bpy.data.objects.new(name, m); bpy.context.scene.collection.objects.link(o); v = np.zeros(24); m.vertices.foreach_get('co', v); v = v.reshape(-1, 3) * r + c; m.vertices.foreach_set('co', v.ravel()); b = o.modifiers.new('b', 'BEVEL'); b.width = min(r) * .55; b.segments = 3; return o
def wood_mat():
    m, b = principled('wood', Roughness=.34, Coat_Weight=.35, Coat_Roughness=.2); nt = m.node_tree; tc = nt.nodes.new('ShaderNodeTexCoord'); mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (3, 60, 60); n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 3; n.inputs['Detail'].default_value = 6; r = nt.nodes.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].color = srgb('#A87443'); r.color_ramp.elements[1].color = srgb('#D9AE79'); r.color_ramp.elements[0].position = .3; r.color_ramp.elements[1].position = .7
    nt.links.new(tc.outputs['Object'], mp.inputs[0]); nt.links.new(mp.outputs[0], n.inputs['Vector']); nt.links.new(n.outputs[0], r.inputs[0]); nt.links.new(r.outputs[0], b.inputs['Base Color']); return m
