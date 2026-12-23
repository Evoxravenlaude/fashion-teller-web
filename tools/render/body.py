"""The mannequin: MakeHuman's CC0 base body, shaped, posed and skinned with numpy. Metres, Z up, facing -Y; +X is the figure's left."""
import json, gzip, numpy as np, os, functools
D = os.environ.get('MPFB_DATA', 'mpfb2/src/mpfb/data') + '/'
@functools.lru_cache(None)
def base():
    V, F, FG, joints, g = [], [], [], {}, ''
    for ln in open(D + '3dobjs/base.obj'):
        if ln.startswith('v '): V.append([float(x) for x in ln.split()[1:4]])
        elif ln.startswith('g '): g = ln[2:].strip()
        elif ln.startswith('f '):
            f = [int(p.split('/')[0]) - 1 for p in ln.split()[1:]]
            if g.startswith('joint-'): joints.setdefault(g, set()).update(f)
            else: F.append(f); FG.append(g)
    return np.array(V), F, FG, {k: sorted(v) for k, v in joints.items()}
def target(path):
    ix, d = [], []
    for ln in gzip.open(D + 'targets/' + path + '.target.gz', 'rt'):
        if ln[0] in '#"' or not ln.strip(): continue
        a = ln.split(); ix.append(int(a[0])); d.append([float(x) for x in a[1:4]])
    return np.array(ix, int), np.array(d, float).reshape(-1, 3)
def shape(sex, extra=()):
    V = base()[0].copy(); s = sex
    T = [(f'macrodetails/universal-{s}-young-averagemuscle-averageweight', .55 if s == 'male' else .35), (f'macrodetails/universal-{s}-young-averagemuscle-minweight', .45 if s == 'male' else .65),
         (f'macrodetails/african-{s}-young', 1.0),
         (f'macrodetails/proportions/{s}-young-averagemuscle-averageweight-idealproportions', .8), (f'macrodetails/height/{s}-young-averagemuscle-averageweight-maxheight', .42)]
    # real proportions: a man this tall has his shoulder joints about 37 cm apart; a grown-up is a little under eight heads tall
    T += [('head/head-scale-horiz-incr', .3), ('head/head-scale-vert-incr', .3), ('head/head-scale-depth-incr', .3)]
    if s == 'male': T += [('torso/measure-shoulder-dist-decr', 1.5), ('torso/torso-vshape-decr', .4), ('arms/l-upperarm-shoulder-muscle-decr', .7), ('arms/r-upperarm-shoulder-muscle-decr', .7)]
    T += list(extra)
    for p, w in T:
        i, d = target(p); V[i] += d * w
    return V
def rig(): return json.load(open(D + 'rigs/standard/rig.game_engine.json')), json.load(open(D + 'rigs/standard/weights.game_engine.json'))['weights']
def rot(ax, deg):
    a = np.radians(deg); c, s = np.cos(a), np.sin(a); x, y, z = ax
    return np.array([[c + x*x*(1-c), x*y*(1-c) - z*s, x*z*(1-c) + y*s], [y*x*(1-c) + z*s, c + y*y*(1-c), y*z*(1-c) - x*s], [z*x*(1-c) - y*s, z*y*(1-c) + x*s, c + z*z*(1-c)]])
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
def conv(V): return np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1) * .0885
class Body:
    def __init__(s, sex, extra=()):
        s.sex = sex; raw = shape(sex, extra); s.V = conv(raw); _, F, FG, J = base(); s.J = {k: s.V[v].mean(0) for k, v in J.items()}
        keep = ('body', 'helper-l-eye', 'helper-r-eye'); s.F = [f for f, g in zip(F, FG) if g in keep]
        s.used = np.unique(np.concatenate([np.array(f) for f in s.F])); s.remap = -np.ones(len(s.V), int); s.remap[s.used] = np.arange(len(s.used)); s.Fr = [[int(s.remap[i]) for i in f] for f in s.F]
        bones, W = rig(); s.bones = bones
        def pos(e): return s.J[e['cube_name']] if e['strategy'] == 'CUBE' else s.V[e['vertex_index']] if e['strategy'] == 'VERTEX' else s.V[e['vertex_indices']].mean(0)
        s.head = {b: pos(d['head']) for b, d in bones.items()}; s.par = {b: d.get('parent') or None for b, d in bones.items()}
        s.order = []; 
        def add(b):
            if b in s.order: return
            if s.par[b]: add(s.par[b])
            s.order.append(b)
        for b in bones: add(b)
        s.W = np.zeros((len(s.V), len(s.order)))
        for b, l in W.items():
            if b in s.order:
                for i, w in l: s.W[i, s.order.index(b)] = w
        t = s.W.sum(1, keepdims=True); s.W[t[:, 0] == 0, s.order.index('head')] = 1; s.W /= s.W.sum(1, keepdims=True)
        s.floor = s.V[s.used][:, 2].min()
    def pose(s, P=None, raw=False):
        """P: bone -> list of (axis, degrees), in the rest frame's world axes, applied from the pelvis outwards"""
        P = P or {}; G = {}
        for b in s.order:
            R = np.eye(3)
            for e in P.get(b, []): R = (rot(*e) if isinstance(e, tuple) else e) @ R
            h = s.head[b]; M = np.eye(4); M[:3, :3] = R; M[:3, 3] = h - R @ h
            if b == 'pelvis' and 'move' in P: M[:3, 3] += np.array(P['move'])
            G[b] = (G[s.par[b]] if s.par[b] else np.eye(4)) @ M
        T = np.stack([G[b] for b in s.order]); A = np.einsum('vb,bij->vij', s.W, T); H = np.concatenate([s.V, np.ones((len(s.V), 1))], 1)
        out = np.einsum('vij,vj->vi', A, H)[:, :3]; s.G = G
        return out if raw else out[s.used]
def mirror(P):
    M = {}
    for b, r in P.items():
        if b == 'move': M[b] = (-r[0], r[1], r[2]); continue
        n = b[:-2] + ('_r' if b.endswith('_l') else '_l') if b[-2:] in ('_l', '_r') else b
        M[n] = [(ax, -d if ax in (Y, Z) else d) for ax, d in r]
    return M
if __name__ == '__main__':
    for sx in ('male', 'female'):
        b = Body(sx); v = b.pose(); print(sx, 'height', round(v[:, 2].max() - v[:, 2].min(), 3), 'verts', len(v), 'faces', len(b.Fr)); print({k: b.head[k].round(3).tolist() for k in ('pelvis', 'thigh_l', 'calf_l', 'foot_l', 'upperarm_l', 'lowerarm_l', 'hand_l', 'neck_01', 'head')})
