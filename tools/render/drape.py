"""Dressing: the garments start flat round a flattened figure; the figure fills out, takes its pose, and the cloth settles (Blender's cloth solver)."""
import bpy, numpy as np, time, sys
from scene import *
from draft import *
from scipy.spatial import cKDTree
CLOTH = {  # mass per vertex scale, stretch, shear, bend, damping
 'jersey': (.22, 12, 6, .12), 'cotton': (.18, 28, 12, .14), 'poplin': (.14, 32, 15, .06), 'linen': (.2, 30, 14, .16), 'wool': (.34, 35, 18, 1.4), 'denim': (.42, 45, 25, 2.2), 'silk': (.12, 18, 8, .05), 'nylon': (.30, 32, 20, .25), 'brocade': (.36, 40, 22, 1.2), 'fleece': (.36, 22, 12, .9)}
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
def add_cloth(o, g, fab, q=6, selfc=True, coll=None, pin=None, coldist=.0035, press=0):
    m = o.modifiers.new('cloth', 'CLOTH'); s = m.settings; c = m.collision_settings; ms, st, sh, bd = CLOTH[fab]
    s.quality = q; s.mass = ms; s.tension_stiffness = s.compression_stiffness = st; s.shear_stiffness = sh; s.bending_stiffness = bd; s.tension_damping = s.compression_damping = 5; s.shear_damping = 5; s.bending_damping = .5; s.air_damping = 1.0
    c.use_collision = True; c.collision_quality = 3; c.distance_min = coldist; c.use_self_collision = selfc; c.self_distance_min = .0014; c.self_friction = 5; c.friction = 2
    seam = np.array([any(t.startswith('s:') for t in tg) for tg in g.tag]); d = cKDTree(g.P[seam]).query(g.P)[0] < g.h * 2.2; vg = o.vertex_groups.new(name='noself'); vg.add(np.where(d)[0].tolist(), 1., 'REPLACE'); c.vertex_group_self_collisions = 'noself'
    if coll: c.collection = coll
    if press: s.use_pressure = True; s.uniform_pressure_force = press
    return m
def add_rest(o, rest):
    b = o.shape_key_add(name='Basis'); k = o.shape_key_add(name='rest'); k.data.foreach_set('co', rest.ravel().astype(np.float32)); k.value = 0; return k
def animated(o, frames):
    """frames: list of (frame, verts): straight-line motion between them"""
    o.shape_key_add(name='Basis'); ks = []
    for i, (f, v) in enumerate(frames): k = o.shape_key_add(name=f'k{i}'); k.data.foreach_set('co', v.ravel().astype(np.float32)); k.value = 0; ks.append(k)
    for i, (f, _) in enumerate(frames):
        for j, k in enumerate(ks): k.value = 1. if i == j else 0.; k.keyframe_insert('value', frame=f)
    linear(o)
def linear(o):
    ad = o.data.shape_keys.animation_data.action
    try: fcs = ad.fcurves
    except AttributeError: fcs = [fc for l in ad.layers for st in l.strips for bag in st.channelbags for fc in bag.fcurves]
    for fc in fcs:
        for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'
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
    if op.get('hold'):                                       # an edge that is held where it is by boning or elastic: it stays on the skin
        tr = cKDTree(V); C = V[T].mean(0)
        for t in op['hold']:
            for i in g.where(t):
                x, z = g.P[i]; sd = g.side[i]; q = np.where((np.abs(V[:, 0] - x) < .02) & (np.abs(V[:, 2] - z) < .02))[0]
                if not len(q): q = tr.query([x, 0, z], k=6)[1]
                y = V[q][:, 1]; q = q[np.argmin(y) if sd <= 0 else np.argmax(y)]; o = V[q] - [C[0], C[1], V[q][2]]; o /= np.linalg.norm(o) + 1e-9; ids.append(i); pos.append(V[q] + o * op.get('off', .005))
    if not ids: return None
    pos = np.array(pos); return np.array(ids), pos, cKDTree(V).query(pos)[1]
def dress(F, garments, pose, N=(26, 54, 84), log=True, nohands=True):
    """garments: [(Garment, fabric, opts)] from the inside out. Returns world-space vertices for each and the posed body."""
    bpy.ops.wm.read_factory_settings(use_empty=True); S = bpy.context.scene; S.frame_start = 0; S.frame_end = N[2]; S.gravity = (0, 0, -9.81); S.render.fps = 25
    full = F.at(F.P0); mid = -.02; flat = full.copy(); flat[:, 1] = mid + (flat[:, 1] - mid) * .045
    w = F.b.W[F.b.used]; hand = F.grp('hand', 'index', 'middle', 'ring', 'pinky', 'thumb') > .5; fv = [f for f in F.b.Fr if not (nohands and all(hand[i] for i in f))]
    keys = [(0, flat)]; 
    for k in (.35, .7, 1): v = full.copy(); v[:, 1] = mid + (v[:, 1] - mid) * lerp(.045, 1, k); keys.append((int(1 + N[0] * k), v))
    def P_at(t):
        P = {}
        for b in set(F.P0) | set(pose):
            if b == 'move': P[b] = tuple(np.array(pose[b]) * t); continue
            e0 = F.P0.get(b, []); e1 = pose.get(b, []); M0 = np.eye(3); 
            for e in e0: M0 = (rot(*e) if isinstance(e, tuple) else e) @ M0
            M1 = np.eye(3)
            for e in e1: M1 = (rot(*e) if isinstance(e, tuple) else e) @ M1
            from scipy.spatial.transform import Rotation as R, Slerp
            P[b] = [Slerp([0, 1], R.from_matrix([M0, M1]))(t).as_matrix()]
        return P
    for t in np.linspace(0, 1, 9)[1:]: keys.append((int(N[0] + 1 + (N[1] - N[0] - 1) * t), F.at(P_at(t * t * (3 - 2 * t)))))
    body = mesh_obj('body', flat, fv); animated(body, keys); body.modifiers.new('c', 'COLLISION'); body.collision.thickness_outer = .004; body.collision.thickness_inner = .02; body.collision.cloth_friction = 3; body.collision.damping = .4
    obs = []; mid_off = np.array([0, mid, 0])
    for i, (g, fab, op) in enumerate(garments):
        v = g.V0.copy(); v[:, 1] *= 1 + .42 * i; o = mesh_obj(g.name, v + mid_off, g.F.tolist()); rest = add_rest(o, g.rest()); m = add_cloth(o, g, fab, **{'selfc': i == len(garments) - 1 and not g.info.get('waist'), **{k: x for k, x in op.items() if k in ('q', 'selfc', 'coldist')}}); m.settings.rest_shape_key = rest
        zones = [(g.where(t), d, f) for t, d, f in op.get('shrink', [])]
        if g.info.get('waist'): zones.append((g.where('o:waist'), .035, op.get('grip', .06)))
        if zones:
            sg = o.vertex_groups.new(name='shr'); mx = max(f for _, _, f in zones); w8 = np.zeros(len(g.P))
            for ids, d, f in zones: near = cKDTree(g.P[ids]).query(g.P)[0] < d; w8[near] = np.maximum(w8[near], f / mx)
            for v_ in np.unique(w8[w8 > 0]): sg.add(np.where(w8 == v_)[0].tolist(), float(v_), 'REPLACE')
            m.settings.vertex_group_shrink = 'shr'; m.settings.shrink_min = 0; m.settings.shrink_max = mx
        pn = pins(F, g, op)
        if pn is not None:
            ids, pos, fol = pn; vg = o.vertex_groups.new(name='pin'); vg.add(ids.tolist(), 1., 'REPLACE'); m.settings.vertex_group_mass = 'pin'; m.settings.pin_stiffness = 1; B0 = v + mid_off; ks = []
            for f_, bv in keys:
                D = B0.copy(); t_ = min(1, f_ / (N[0] + 1)); D[ids] = B0[ids] * (1 - t_) + (pos + (bv[fol] - full[fol] if f_ > N[0] else 0)) * t_; k_ = o.shape_key_add(name=f'p{f_}'); k_.data.foreach_set('co', D.ravel().astype(np.float32)); ks.append((f_, k_))
            for f_, _ in ks:
                for f2, k2 in ks: k2.value = 1. if f2 == f_ else 0.; k2.keyframe_insert('value', frame=f_)
            linear(o)
        ew = m.settings.effector_weights
        for f_, x_ in ((0, .0), (N[0] - 4, .05), (N[0] + 6, 1.)): ew.gravity = x_; ew.keyframe_insert('gravity', frame=f_)
        if i < len(garments) - 1: o.modifiers.new('c', 'COLLISION'); o.collision.thickness_outer = .005; o.collision.cloth_friction = 1
        m.point_cache.frame_start = 0; m.point_cache.frame_end = N[2]; obs.append(o)
    t0 = time.time(); dg = bpy.context.evaluated_depsgraph_get()
    for f in range(0, N[2] + 1):
        S.frame_set(f)
        if log and f % 10 == 0: print(f'  frame {f} {time.time() - t0:.0f}s', flush=True)
    dg = bpy.context.evaluated_depsgraph_get(); out = []
    for o in obs: e = o.evaluated_get(dg).data; a = np.zeros(len(e.vertices) * 3); e.vertices.foreach_get('co', a); out.append(smooth(garments[len(out)][0], a.reshape(-1, 3)))
    bd = F.at(pose); quads = F.b.Fr; under = [(bd, quads)]
    for k, (g, _, op) in enumerate(garments): out[k] = outside(out[k], None, under, .0035 + .0005 * k, g=g); under.append((out[k], g.F.tolist()))
    return out, bd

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
def hang(p, N=84, log=False):
    """let a piece hang from its hanger until it is still"""
    g, i = p.g, p.g.info; bpy.ops.wm.read_factory_settings(use_empty=True); S = bpy.context.scene; S.frame_start = 0; S.frame_end = N; S.gravity = (0, 0, -9.81); V0 = g.V0.copy(); top_ = p.hang == 'top'
    if not top_: z = g.P[:, 1]; k = np.clip((i['wz'] - z) / .10, 0, 1); V0[:, 1] = np.sign(V0[:, 1]) * (.0035 + (np.abs(V0[:, 1]) * .9) * k)
    r = np.random.RandomState(1); V0[:, 1] += .0015 * np.sin(g.P[:, 0] * 37 + g.P[:, 1] * 9)
    o = mesh_obj(p.g.name, V0, g.F.tolist()); rest = add_rest(o, g.rest()); m = add_cloth(o, g, p.fab, q=7); m.settings.rest_shape_key = rest; m.settings.air_damping = 2.5
    zones = [(g.where(t), d, f) for t, d, f in p.opts.get('shrink', [])]
    if zones:
        sg = o.vertex_groups.new(name='shr'); mx = max(f for _, _, f in zones); w8 = np.zeros(len(g.P))
        for ids, d, f in zones: near = cKDTree(g.P[ids]).query(g.P)[0] < d; w8[near] = np.maximum(w8[near], f / mx)
        for v_ in np.unique(w8[w8 > 0]): sg.add(np.where(w8 == v_)[0].tolist(), float(v_), 'REPLACE')
        m.settings.vertex_group_shrink = 'shr'; m.settings.shrink_max = mx
    vg = o.vertex_groups.new(name='pin'); x, z = g.P[:, 0], g.P[:, 1]; D = V0.copy()
    if top_:                                                # it rests on the hanger along the shoulder seams
        sh = g.where('s:sh'); sh = np.concatenate([sh, g.where('s:shR')]); ex = i['SH'][0] - .004; on = sh[np.abs(x[sh]) < ex]; d, j = cKDTree(g.P[on]).query(g.P); q = np.where((d < .0125) & (np.abs(x) < ex + .004))[0]
        D[q, 1] = np.sign(D[q, 1]) * np.minimum(.0085, .0045 + d[q] * .5) - .010 * (1 - (np.abs(x[q]) / ex) ** 2) * 1.0 + .004; D[q, 0] *= .985
    else: q = np.where(z > i['wz'] - .024)[0]; D[q, 0] = x[q] * .945 + .0045 * np.sin(x[q] * 70); D[q, 1] = np.sign(V0[q, 1]) * .0042
    vg.add(q.tolist(), 1., 'REPLACE'); k0 = o.data.shape_keys; ky = o.shape_key_add(name='place'); ky.data.foreach_set('co', D.ravel().astype(np.float32)); ky.value = 0; ky.keyframe_insert('value', frame=0); ky.value = 1; ky.keyframe_insert('value', frame=16)
    # a little air to begin with, so the cloth finds its own folds
    bpy.ops.object.effector_add(type='TURBULENCE'); w = bpy.context.object
    for f_, v_ in ((0, p.opts.get('air', 5.)), (26, p.opts.get('air', 5.)), (40, 0.)): w.field.strength = v_; w.field.keyframe_insert('strength', frame=f_)
    w.field.size = .35; w.field.noise = 1
    m.settings.vertex_group_mass = 'pin'; m.settings.pin_stiffness = 1; m.point_cache.frame_start = 0; m.point_cache.frame_end = N
    for f in range(N + 1): S.frame_set(f)
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data; a = np.zeros(len(e.vertices) * 3); e.vertices.foreach_get('co', a); return smooth(g, a.reshape(-1, 3))
