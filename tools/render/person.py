"""People: the same bodies the clothes are cut for, with real skin, eyes, brows, lashes and hair that grows from the scalp, strand by strand.
Skins, eyes, brows, lashes and the hairline come from MakeHuman's CC0 set (see README)."""
import gzip, json, struct, functools, numpy as np, bpy, math, os
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation as Ro
from body import base, target, shape, conv, D as MH
from scene import *
A = os.environ.get('ARA', 'community/')
TYPES = {'Uint32Array': np.uint32, 'Float32Array': np.float32, 'Uint8Array': np.uint8}
@functools.lru_cache(None)
def pack(n):
    b = gzip.open(A + f'proxies/{n}.pack', 'rb').read(); h = struct.unpack('<I', b[4:8])[0]; m = json.loads(b[8:8 + h]); o0 = 8 + h; o0 += -o0 % 4; return m['meta'], {a['name']: np.frombuffer(b, TYPES[a['type']], a['length'], o0 + a['offset']) for a in m['arrays']}
def fit(n, raw):
    """a MakeHuman piece fitted to this face: every point hangs on three points of the body. In the rest pose, metres."""
    m, a = pack(n); R = a['refs'].reshape(-1, 3).astype(int); w = a['weights'].reshape(-1, 3); of = a['offsets'].reshape(-1, 3); sc = np.array([abs(raw[int(i), k] - raw[int(j), k]) / d for k, (i, j, d) in enumerate(m['scale'])]); P = (raw[R] * w[..., None]).sum(1) + of * sc
    c = np.r_[0, np.cumsum(a['faceSizes'].astype(int))]; F = [a['faceVerts'][c[i]:c[i + 1]].astype(int).tolist() for i in range(len(c) - 1)]; return conv(P), F, a['uvs'].reshape(-1, 2)[a['faceUVs'].astype(int)]
@functools.lru_cache(None)
def skin_uv():
    """uv of every corner of the skin, face by face, in the order body.py keeps them"""
    vt, out, g = [], [], ''
    for ln in open(MH + '3dobjs/base.obj'):
        if ln.startswith('vt '): vt.append([float(x) for x in ln.split()[1:3]])
        elif ln.startswith('g '): g = ln[2:].strip()
        elif ln.startswith('f ') and not g.startswith('joint-'): out.append((g, [int(p.split('/')[1]) - 1 for p in ln.split()[1:]]))
    vt = np.array(vt); return [(g, vt[i]) for g, i in out if g in ('body', 'helper-l-eye', 'helper-r-eye')]
def mesh_uv(name, V, F, U, mat, smooth=True):
    m = bpy.data.meshes.new(name); m.from_pydata([tuple(p) for p in V], [], F); m.update(); m.polygons.foreach_set('use_smooth', [smooth] * len(m.polygons)); l = m.uv_layers.new(name='UVMap'); l.data.foreach_set('uv', np.asarray(U, float).ravel()); o = bpy.data.objects.new(name, m); bpy.context.scene.collection.objects.link(o); m.materials.append(mat); return o
def img(f, data=False):
    i = bpy.data.images.load(f, check_existing=True); i.colorspace_settings.name = 'Non-Color' if data else 'sRGB'; return i
class Nodes:
    def __init__(s, name): s.m = bpy.data.materials.new(name); s.m.use_nodes = True; s.t = s.m.node_tree; s.b = s.t.nodes['Principled BSDF']; s.out = s.t.nodes['Material Output']
    def new(s, k, **a):
        n = s.t.nodes.new('ShaderNode' + k)
        for x, v in a.items(): setattr(n, x, v)
        return n
    def link(s, a, b): s.t.links.new(a, b)
def skin_mat(tex, tone=(1, 1, 1), gain=1., gamma=1., sat=1., rough=.56, key='skin'):
    N = Nodes(key); b = N.b; t = N.new('TexImage', image=img(tex)); hs = N.new('HueSaturation'); hs.inputs['Saturation'].default_value = sat; hs.inputs['Value'].default_value = 1; g = N.new('Gamma'); g.inputs[1].default_value = gamma; mx = N.new('Mix', data_type='RGBA', blend_type='MULTIPLY'); mx.inputs[0].default_value = 1; mx.inputs[7].default_value = (*[c * gain for c in tone], 1); mx.clamp_result = False
    N.link(t.outputs[0], g.inputs[0]); N.link(g.outputs[0], hs.inputs['Color']); N.link(hs.outputs[0], mx.inputs[6]); N.link(mx.outputs[2], b.inputs['Base Color'])
    # blotches: no skin is one colour; pores and fine lines; shine that comes and goes
    co = N.new('TexCoord'); n1 = N.new('TexNoise'); n1.inputs['Scale'].default_value = 26; n1.inputs['Detail'].default_value = 5; r = N.new('MapRange'); r.inputs[3].default_value = rough - .07; r.inputs[4].default_value = rough + .12; N.link(co.outputs['Object'], n1.inputs['Vector']); N.link(n1.outputs[0], r.inputs[0]); N.link(r.outputs[0], b.inputs['Roughness'])
    v = N.new('TexVoronoi'); v.inputs['Scale'].default_value = 780; n2 = N.new('TexNoise'); n2.inputs['Scale'].default_value = 420; n2.inputs['Detail'].default_value = 4; N.link(co.outputs['Object'], v.inputs['Vector']); N.link(co.outputs['Object'], n2.inputs['Vector']); ad = N.new('Math', operation='ADD'); N.link(v.outputs[0], ad.inputs[0]); N.link(n2.outputs[0], ad.inputs[1]); bp = N.new('Bump'); bp.inputs['Strength'].default_value = .16; bp.inputs['Distance'].default_value = .0006; N.link(ad.outputs[0], bp.inputs['Height']); N.link(bp.outputs[0], b.inputs['Normal'])
    b.subsurface_method = 'RANDOM_WALK'; b.inputs['Subsurface Weight'].default_value = .22; b.inputs['Subsurface Radius'].default_value = (1, .32, .18); b.inputs['Subsurface Scale'].default_value = .006; b.inputs['Specular IOR Level'].default_value = .36; b.inputs['Coat Weight'].default_value = .025; b.inputs['Coat Roughness'].default_value = .34; return N.m
def card_mat(tex, col=None, key='card', rough=.6):
    N = Nodes(key); t = N.new('TexImage', image=img(tex)); N.link(t.outputs[1], N.b.inputs['Alpha']); N.b.inputs['Roughness'].default_value = rough; N.b.inputs['Specular IOR Level'].default_value = .2
    if col: N.b.inputs['Base Color'].default_value = (*col, 1)
    else: N.link(t.outputs[0], N.b.inputs['Base Color'])
    return N.m
def eye_mat(tex):
    N = Nodes('eye'); t = N.new('TexImage', image=img(tex)); mx = N.new('Mix', data_type='RGBA', blend_type='MULTIPLY'); mx.inputs[0].default_value = 1; mx.inputs[7].default_value = (.70, .66, .63, 1); N.link(t.outputs[0], mx.inputs[6]); N.link(mx.outputs[2], N.b.inputs['Base Color']); N.link(t.outputs[1], N.b.inputs['Alpha']); N.b.inputs['Roughness'].default_value = .22; N.b.inputs['Coat Weight'].default_value = 1; N.b.inputs['Coat Roughness'].default_value = .02; N.b.inputs['Subsurface Weight'].default_value = .1; N.b.inputs['Subsurface Scale'].default_value = .002; return N.m
def hair_mat(col=(.012, .009, .007), rough=.55, spec=.18):
    N = Nodes('hair'); N.b.inputs['Base Color'].default_value = (*col, 1); N.b.inputs['Roughness'].default_value = rough; N.b.inputs['Specular IOR Level'].default_value = spec; return N.m
def strands(name, P, r0, mat, r1=.35):
    """P: (n, k, 3) points of n strands"""
    n, k = P.shape[:2]; h = bpy.data.hair_curves.new(name); h.add_curves([k] * n); h.position_data.foreach_set('vector', P.astype(np.float32).ravel()); rad = np.tile(np.linspace(1, r1, k), n) * r0; at = h.attributes.get('radius') or h.attributes.new('radius', 'FLOAT', 'POINT'); at.data.foreach_set('value', rad.astype(np.float32)); o = bpy.data.objects.new(name, h); h.materials.append(mat); bpy.context.scene.collection.objects.link(o); return o
def tri(F, U=None): T = [[f[0], f[i], f[i + 1]] for f in F for i in range(1, len(f) - 1)]; return np.array(T)
@functools.lru_cache(None)
def alpha(tex):
    from PIL import Image
    return np.asarray(Image.open(tex).convert('RGBA'))[..., 3].astype(float) / 255
def roots(raw, V, Fs, n, cap='hair_short02', seed=3, lim=.03):
    """n points spread evenly over the part of the scalp where hair grows, with the direction out of the head"""
    P, F, U = fit(cap, raw); T, UT, c = [], [], 0
    for f in F:
        for i in range(1, len(f) - 1): T.append([f[0], f[i], f[i + 1]]); UT.append([U[c], U[c + i], U[c + i + 1]])
        c += len(f)
    T, UT = np.array(T), np.array(UT); r = np.random.RandomState(seed); q = P[T]; ar = np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1); k = r.choice(len(T), n * 3, p=ar / ar.sum()); a, b = r.rand(2, n * 3); m = a + b > 1; a[m], b[m] = 1 - a[m], 1 - b[m]; w = np.stack([1 - a - b, a, b], 1); X = (q[k] * w[..., None]).sum(1); uv = (UT[k] * w[..., None]).sum(1); al = alpha(A + f'textures/{cap}.png'); H, W = al.shape; av = al[np.clip(((1 - uv[:, 1]) * H).astype(int), 0, H - 1), np.clip((uv[:, 0] * W).astype(int), 0, W - 1)]
    from mathutils.bvhtree import BVHTree
    t = BVHTree.FromPolygons([tuple(p) for p in V], Fs); o, nr, sd = [], [], []
    for x, d in zip(X, av):
        if d < .25 or r.rand() > d * 1.2: continue
        l, nn, _, dist = t.find_nearest(Vector(x), lim)
        if l is not None: o.append(l); nr.append(nn); sd.append(dist)
        if len(o) >= n: break
    return np.array(o), np.array(nr)
def hairline(R, N, C, r, up=.050, temple=.020, seed=0):
    """leave the forehead bare: the line runs up at the temples, wavers a little and thins out towards its edge"""
    x = np.abs(R[:, 0]); zl = C[2] + up + .006 * np.sin(R[:, 0] * 70 + seed) + temple * .22 * np.exp(-((x - .048) / .014) ** 2) + .005 * np.exp(-(x / .022) ** 2) - .034 * np.clip((x - .057) / .02, 0, 1); d = R[:, 2] - zl; front = R[:, 1] < C[1] - .045; keep = ~front | (r.rand(len(R)) < np.clip(d / .007 + .15, 0, 1)); return R[keep], N[keep]
def unit(a): return a / (np.linalg.norm(a, axis=-1, keepdims=True) + 1e-12)
def noise3(P, f, seed=0):
    """smooth random direction field"""
    r = np.random.RandomState(seed); out = np.zeros_like(P)
    for i in range(5): k = r.normal(size=(3, 3)) * f; ph = r.rand(3) * 6.28; out += np.sin(P @ k.T + ph)
    return out / 5
def crop(R, N, C, top_=.011, side=.003, zf=None, kink=.0011, k=6, seed=1):
    """cut close: longer on top, fading to nothing at the ears and the nape. C: centre of the head"""
    r = np.random.RandomState(seed); n = len(R); z = R[:, 2]; hi, lo = z.max(), z.min(); u = np.clip((z - lo) / (hi - lo), 0, 1); f = zf or (.34, .70); t = np.clip((u - f[0]) / (f[1] - f[0]), 0, 1); t = t * t * (3 - 2 * t); L = side + (top_ - side) * t; L = L * np.clip(u / .10, .12, 1) * (.85 + .3 * r.rand(n)); d = unit(N + .30 * r.normal(size=(n, 3)) + .22 * noise3(R, 160, 5)); s = np.linspace(0, 1, k)[None, :, None]; P = R[:, None] + d[:, None] * L[:, None, None] * s + r.normal(size=(n, k, 3)) * kink * s; return P
def afro(R, N, C, size=.070, k=13, seed=2, flat=.0, back=0):
    """a round natural: strands reach for one round outline, whatever part of the head they start from"""
    r = np.random.RandomState(seed); n = len(R); O = C + [0, .012 + back, .020]; d = unit(R - O); e = np.array([1.0, 1.04, 1.0]); T = O + d * (np.array([.082, .100, .100]) * e + size) * (1 + .035 * noise3(d, 7, 3)[:, :1] + .03 * r.normal(size=(n, 1))); low = R[:, 2] < C[2] - .02; T[:, 2] = np.where(T[:, 2] < C[2] - .055, C[2] - .055 + (T[:, 2] - C[2] + .055) * .25, T[:, 2]); fr = R[:, 1] < C[1] - .06; T[fr] += [0, .012, .004]
    s = np.linspace(0, 1, k)[None, :, None]; ln = r.rand(n, 1, 1) ** .45; P = R[:, None] + (T - R)[:, None] * s * ln; q = R[:, None] + N[:, None] * .010 * s; P = P * (1 - (1 - s) ** 3 * .5) + q * (1 - s) ** 3 * .5; ph = r.rand(n, 1, 1) * 6.28; a1 = unit(np.cross(d, [0, 0, 1.0])); a2 = np.cross(d, a1); w = np.linspace(0, 1, k)[None, :, None]; cr = .0034 * np.minimum(1, w * 4); P = P + (a1[:, None] * np.cos(w * 40 + ph) + a2[:, None] * np.sin(w * 40 + ph)) * cr + .006 * noise3(P.reshape(-1, 3), 210, 9).reshape(P.shape) * w; return P
def sleek(R, N, C, V, Fs, bun=(0, .098, .012), k=16, seed=4):
    """drawn back over the head into a knot"""
    from mathutils.bvhtree import BVHTree
    t = BVHTree.FromPolygons([tuple(p) for p in V], Fs); r = np.random.RandomState(seed); n = len(R); B = C + np.array(bun); s = np.linspace(0, 1, k); P = np.zeros((n, k, 3)); X = R.copy(); lay = .0015 + .0045 * r.rand(n)
    tgt = B + r.normal(size=(n, 3)) * .010
    for j in range(k):
        P[:, j] = X
        nx = R + (tgt - R) * s[min(j + 1, k - 1)] ** 1.0; mid = unit(nx - C)
        for i in range(n):
            l, nn, _, dd = t.find_nearest(Vector(nx[i]), .2); h = (Vector(nx[i]) - l).dot(nn)
            if h < lay[i] or dd > .02 and h < .02: nx[i] = np.array(l + nn * lay[i])
        X = nx
    q = r.rand(9000, 2); th = q[:, 0] * 6.283; rr = .030 * (1 + .1 * r.normal(size=9000)); kk = 14; w = np.linspace(0, 1, kk); a0 = r.rand(9000) * 6.28; K = np.zeros((9000, kk, 3))
    for j in range(kk): a = a0 + w[j] * 1.5; ph = q[:, 1] * 6.28 + w[j] * .9; ring = .0205; tube_ = .0165 * (.75 + .3 * q[:, 0]); K[:, j] = B + np.array([0, .016, 0]) + np.stack([np.cos(a) * (ring + tube_ * np.cos(ph)), .85 * tube_ * np.sin(ph), np.sin(a) * (ring + tube_ * np.cos(ph))], 1)
    return P, K + .0006 * r.normal(size=K.shape)
PEOPLE = {
 'tobi':  dict(sex='male', skin='skin_young_african_male_bare', gamma=1.12, gain=.92, tone=(1, .97, .93), hair=('crop', dict(top_=.010, side=.002)), brow='eyebrow001'),
 'kofi':  dict(sex='male', skin='skin_young_african_male_bare', gamma=1.0, gain=1.35, tone=(1, .98, .95), hair=('crop', dict(top_=.020, side=.005, kink=.0022)), brow='eyebrow001', face=[('head/head-oval', .5), ('head/head-fat-decr', .35)]),
 'amara': dict(sex='female', skin='skin_young_african_female_bare', gamma=1.02, gain=1.05, tone=(.93, 1.04, 1.0), sat=.86, hair=('afro', dict(size=.052)), brow='eyebrow009'),
 'zuri':  dict(sex='female', skin='skin_young_african_female_bare', gamma=1.18, gain=.88, tone=(.92, 1.05, 1.03), sat=.84, hair=('crop', dict(top_=.014, side=.007, kink=.0016, zf=(.1, .6))), brow='eyebrow010'),
 'sami':  dict(sex='male', race='caucasian', skin='skin_young_caucasian_male_bare', gamma=1.42, gain=.86, sat=.80, tone=(1, .955, .905), hair=('crop', dict(top_=.022, side=.006, kink=.0020)), brow='eyebrow001'),
 'mei':   dict(sex='female', race='asian', skin='skin_young_asian_female_bare', gamma=1.28, gain=.88, sat=.84, tone=(1, .955, .905), line=.064, hair=('sleek', {}), brow='eyebrow009'),
 'ife':   dict(sex='female', skin='skin_young_african_female_bare', gamma=.96, gain=1.32, tone=(.95, 1.03, .98), sat=.86, hair=('sleek', {}), brow='eyebrow011'),
}
EX = 'expression/units/african/'
FACE = {'male': [(EX + 'mouth-corner-puller', .55), (EX + 'eyebrows-left-down', .16), (EX + 'eyebrows-right-down', .16), (EX + 'eye-left-slit', .14), (EX + 'eye-right-slit', .14)], 'female': [(EX + 'mouth-corner-puller', .34), (EX + 'eye-left-slit', .08), (EX + 'eye-right-slit', .08)]}
def raw_of(who):
    p = PEOPLE[who]; r = p.get('race'); swap = ((f"macrodetails/african-{p['sex']}-young", -1.0), (f"macrodetails/{r}-{p['sex']}-young", 1.0)) if r else (); return shape(p['sex'], swap + tuple(p.get('face', ())) + tuple(FACE[p['sex']]))
def build(who, F, body, hide=None, hairn=1.0, sub_=1):
    """F: the figure the clothes were cut on; body: its points in the pose; hide: points under cloth. -> objects"""
    p = PEOPLE[who]; raw = raw_of(who); used = F.b.used; raw0 = shape(p['sex']); nb = used[(F.grp('neck') > .5)]; raw = raw + (raw0[nb].mean(0) - raw[nb].mean(0)); R0 = conv(raw); rest = conv(raw0)[used]; hw = F.grp('head') > .6; P, Q = rest[hw], body[hw]; cp, cq = P.mean(0), Q.mean(0); U, _, Vt = np.linalg.svd((P - cp).T @ (Q - cq)); M = (Vt.T * [1, 1, np.sign(np.linalg.det(Vt.T @ U.T))]) @ U.T; go = lambda X: (X - cp) @ M.T + cq; dr = lambda X: X @ M.T
    # this person's own face on the shared body
    diff = (R0[used] - rest); body = body + (diff * F.grp('head', 'neck')[:, None]) @ M.T
    uv_ = skin_uv(); keep = np.array([g == 'body' for g, _ in uv_]); h = hide if hide is not None else np.zeros(len(body), bool); f, u = [], []
    for ok, q, (g, t) in zip(keep, F.F, uv_):
        if ok and not all(h[i] for i in q): f.append(q); u.append(t)
    obs = [mesh_uv('skin', body, f, np.concatenate(u), skin_mat(A + f"textures/{p['skin']}.jpg", p.get('tone', (1, 1, 1)), p.get('gain', 1), p.get('gamma', 1), p.get('sat', 1)))]; sub(obs[0], sub_)
    X, f2, u2 = fit('eyes_high-poly', raw); e = mesh_uv('eyes', go(X), f2, u2, eye_mat(A + f"textures/eyes_{p.get('eyes', 'darkbrown')}.png")); sub(e, 1); obs.append(e)
    X, f2, u2 = fit(f"eyebrows_{p['brow']}", raw); obs.append(mesh_uv('brows', go(X) , f2, u2, card_mat(A + f"textures/eyebrows_{p['brow']}.png", (.010, .007, .006), 'brow')))
    X, f2, u2 = fit(f"eyelashes_eyelashes0{4 if p['sex'] == 'female' else 1}", raw); obs.append(mesh_uv('lashes', go(X), f2, u2, card_mat(A + f"textures/eyelashes_eyelashes0{4 if p['sex'] == 'female' else 1}.png", (.004, .003, .003), 'lash')))
    # hair, grown in the rest pose and carried with the head
    Vr = R0[used]; Fs = [q for ok, q in zip(keep, F.F) if ok]; hv = Vr[hw]; C = np.array([0, (hv[:, 1].min() + hv[:, 1].max()) / 2 + .008, hv[:, 2].max() - .105]); kind, kw = p['hair']; S = []; hm = hair_mat(p.get('haircol', (.0060, .0045, .0038)))
    rs = np.random.RandomState(5); up = p.get('line', .052 if p['sex'] == 'male' else .046); G_ = lambda k: hairline(*roots(raw, Vr, Fs, int(k * hairn)), C, rs, up)
    if kind == 'crop': r, n = G_(46000); S = [(crop(r, n, C, **kw), .00010)]
    if kind == 'afro': r, n = G_(50000); S = [(afro(r, n, C, **kw), .00012), (crop(r[::3], n[::3], C, .008, .005), .00012)]
    if kind == 'sleek': r, n = G_(16000); a, b = sleek(r, n, C, Vr, Fs); S = [(a, .00014), (b, .00016), (crop(r[::2], n[::2], C, .0016, .0012), .00012)]
    if p.get('beard'):
        try: r, n = roots(raw, Vr, Fs, int(9000 * hairn), cap='beard'); S.append((crop(r, n, C, p['beard'], p['beard'], kink=.0006), .00009))
        except FileNotFoundError: pass
    for q, w in S: obs.append(strands('hair', go(q.reshape(-1, 3)).reshape(q.shape), w, hm))
    return obs, body
def curves_on(S): S.cycles_curves.shape = 'RIBBONS'; S.cycles_curves.subdivisions = 2; S.render.hair_type = 'STRIP' if hasattr(S.render, 'hair_type') else None
