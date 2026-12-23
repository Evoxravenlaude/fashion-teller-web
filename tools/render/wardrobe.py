"""Every piece on the rail and in the looks. Names, colours and prints are the studio's own templates."""
import os; HERE_ = os.path.dirname(os.path.abspath(__file__)) + '/'
from garments import *
import os
HERE = HERE_
def near(g, tag, d):
    ids = np.concatenate([g.where(t) for t in ([tag] if isinstance(tag, str) else tag)]); return cKDTree(g.P[ids]).query(g.P)[0] < d
def mid(a, b, t): return (np.array(a) * (1 - t) + np.array(b) * t)
def hem_line(g, d, inset=.02): i = g.info; return None
def tagline(g, tag, side):
    ids = [i for i in g.where(tag) if g.side[i] in (side, 0)]; P = g.P[ids]; return P[np.argsort(P[:, 0])]
def stitch_edges(a, g, tags, d=.016, col=(0, 0, 0, .25), sides=(-1, 1), gap=0):
    for sd in sides:
        for t in tags:
            ids = [i for i in g.where(t) if g.side[i] == sd]
            if len(ids) < 3: continue
            P = g.P[ids]
            for sg in (-1, 1):                               # each side of the figure on its own
                Q = P[P[:, 0] * sg > -1e-6] if t != 'o:hem' and t != 'o:waist' else (P if sg > 0 else P[:0])
                if len(Q) < 3: continue
                ax = 0 if np.ptp(Q[:, 0]) > np.ptp(Q[:, 1]) else 1; Q = Q[np.argsort(Q[:, ax])]; c = g.P.mean(0); O = offset(Q, d)
                if t != 'o:neck' and np.linalg.norm(O.mean(0) - c) > np.linalg.norm(Q.mean(0) - c): O = offset(Q, -d)
                if t == 'o:neck' and O[len(O)//2][1] > Q[len(Q)//2][1]: O = offset(Q, -d)
                a.stitch(sd, O[1:-1], col=col)
def armhole(a, g, sides=(-1, 1), t=.0):
    i = g.info; A, SH = i['A'], i['SH']
    for sd in sides:
        for s in (1, -1): P = bez([SH[0] + .012 + t, SH[1]], [SH[0] - .028, (SH[1] + A[1]) / 2 - .01], A, 30) * [s, 1]; a.crease(sd, P); a.stitch(sd, offset(P, .004 * s), col=(0, 0, 0, .15))
def yoke_back(a, g, dz=.10): i = g.info; P = np.array([[-i['SH'][0] - .02, i['SH'][1] - dz], [0, i['SH'][1] - dz + .004], [i['SH'][0] + .02, i['SH'][1] - dz]]); a.crease(1, curve(P)); a.stitch(1, curve(P) - [0, .005])
class Piece:
    def __init__(s, g, fab, mat, paint=None, trims=None, rib=None, opts=None, hang='top'): s.g, s.fab, s.mat, s.paint, s.trims, s.rib, s.opts, s.hang = g, fab, mat, paint, trims, rib, opts or {}, hang
    def grain(s):
        """where the cloth lies on each piece: body cut straight up and down, sleeves cut along the arm"""
        g = s.g; uv_ = g.uvf[:, :, :2].copy(); i = g.info; tile = s.mat.get('tile')
        if not tile or 'ax' not in i: return uv_
        ax = np.array(i['ax'], float); ax /= np.linalg.norm(ax); c = uv_.mean(1); x = np.abs(c[:, 0]); SH = np.array(i['SH'], float)
        if 'TC' in i: out = x > SH[0] + .10
        else: A = np.array(i['A'], float); d = A - SH; out = (x - SH[0]) * d[1] - (c[:, 1] - SH[1]) * d[0] < 0
        sg = np.sign(c[:, 0])[:, None]; p = np.stack([np.abs(uv_[:, :, 0]) * 1.0, uv_[:, :, 1]], 2) - SH; t = p @ ax; w = p[..., 0] * ax[1] - p[..., 1] * ax[0]; rot = np.stack([w * sg + sg * .31, SH[1] - t], 2); uv_[out] = rot[out]; return uv_
    def build(s, V, key):
        g = s.g; a = Atlas(); a.on(-1); a.on(1); 
        if s.paint: s.paint(a, g)
        at = a.save(HERE + f'out/atlas-{key}', ); ms = [cloth(f'{key}-f', **s.mat, atlas=at, side=-1), cloth(f'{key}-b', **s.mat, atlas=at, side=1)]; rm = {k: v for k, v in s.mat.items() if k not in ('tile', 'tile_m', 'rot90', 'twill')}; rm['bump'] = .3; ms.append(cloth(f'{key}-r', **{**rm, 'rib': 150, **(s.rib or {}).get('mat', {})}))
        nv = len(V); zone = s.rib['where'](g)[g.F].all(1) if s.rib else np.zeros(len(g.F), bool); tag = np.where(zone, 2, (g.uvf[:, 0, 2] > 0).astype(int)); C = np.concatenate([g.uvf, np.repeat(tag[:, None, None], 3, 1).astype(float), s.grain()], 2); keep = g.P[g.F][:, :, 1].min(1) < getattr(s, 'cover', 9); cov = getattr(s, 'cov', None); keep &= ~cov[g.F].all(1) if cov is not None else True; W2, F2, C2 = loop_sub(V, g.F[keep], C[keep]); q = C2.reshape(-1, 6)
        o = mesh_obj(key, W2, F2.tolist()); m = o.data; u1 = m.uv_layers.new(name='UVMap'); u2 = m.uv_layers.new(name='UVm'); a0, a1 = uv(q[:, 0], q[:, 1]); u1.data.foreach_set('uv', np.stack([a0, a1], 1).ravel()); u2.data.foreach_set('uv', (np.stack([q[:, 4], q[:, 5]], 1) + np.where(q[:, 2:3] > 0, 1.37, 0)).ravel())
        [m.materials.append(x) for x in ms]; m.polygons.foreach_set('material_index', C2[:, 0, 3].astype(np.int32)); so = o.modifiers.new('so', 'SOLIDIFY'); so.thickness = s.opts.get('thick', .0014); so.offset = 0; so.use_rim = True; obs = [o]
        S = Surf(g, V)
        for t in (s.trims(S, g, V) if s.trims and not hasattr(s, 'cover') else []):
            ob, kind = t[0], t[1]
            if isinstance(ob, tuple): ob, G, sd = ob
            if not ob.data.materials: ob.data.materials.append(ms[2] if kind == 'rib' else ms[0] if kind == 'self' and False else {'cloth': lambda: cloth(f'{key}-t', **s.mat), 'rib': None}.get(kind, MATS.get(kind))() if not hasattr(kind, 'name') else kind)
            obs.append(ob)
        return obs
RIB = lambda *tags, d=.05: (lambda g: near(g, list(tags), d))
def shrink_zone(g, tags, d): return near(g, tags, d)
# ───── his
def tee(F, col='#F4F3EF', ease=.09, sleeve=.40):
    g = top(F, sleeve=sleeve, head=0 if sleeve else 1.02, hem=F.hipz - .07, cuff=.36 if F.sex == 'male' else .30, ease=ease, nf=.075, neckw=.078)
    def P(a, g): armhole(a, g); stitch_edges(a, g, ['o:hem', 'o:cuff'][:2 if sleeve else 1], .022); stitch_edges(a, g, ['o:hem', 'o:cuff'][:2 if sleeve else 1], .017)
    return Piece(g, 'jersey', dict(col=col, rough=.88, sheen=.35, bump=.08), P, lambda S, g, V: [(rib_collar(g, V, .017, lean=.75), 'rib')], rib=dict(where=lambda g: np.zeros(len(g.P), bool)))
def tank(F, col='#3A3E45'):
    g = top(F, sleeve=0, hem=F.hipz - .05, ease=-.03, nf=.13, nb=.05, neckw=.085, head=.52, drop=.045)
    def P(a, g): stitch_edges(a, g, ['o:hem'], .02); stitch_edges(a, g, ['o:arm', 'o:neck'], .012, col=(0, 0, 0, .3)); stitch_edges(a, g, ['o:arm', 'o:neck'], .015, col=(0, 0, 0, .3))
    return Piece(g, 'jersey', dict(col=col, rough=.85, sheen=.3, bump=.08, rib=0), P)
def bomber(F, col='#3F4428', gap=0):
    hem = F.hipz - .055; g = top(F, sleeve=1.02, hem=hem, cuff=.25, ease=.30, layer=1, gap=gap, open_=True, nf=.055, neckw=.082, wide=None, head=.05, hemw=F.girth(F.hipz) + .10)
    rib = dict(where=lambda g: near(g, 'o:hem', .06) | near(g, 'o:cuff', .06), mat=dict(col='#33371F', rough=.9, sheen=.4))
    def P(a, g):
        armhole(a, g); i = g.info
        for s in (1, -1): A = np.array([[.185, i['A'][1] - .13], [.115, i['A'][1] - .235]]) * [s, 1]; a.crease(-1, A, .006, .4); a.stitch(-1, offset(A, .008)); a.stitch(-1, offset(A, -.008))
        stitch_edges(a, g, ['o:front'], .03, sides=(-1,))
    def T(S, g, V):
        t = [(rib_collar(g, V, .042, .004, lean=.22, closed=False), 'rib')]; i = g.info
        for s in (1, -1):
            ln = np.array([[s * (.004 + gap * (1 - .55 * t)), i['hem'] + .004 + t * (i['NF'][1] + (.018 if gap else 0) - i['hem'] - .008)] for t in np.linspace(0, 1, 60)]); p, n = S.at(-1, ln); o = tube(p + n * .001, .0032, 'zip', 8); t.append((o, 'steel'))
            k = ln + [s * .004, 0]; p, n = S.at(-1, k); t.append((tube(p + n * .0012, .0045, 'tape', 6, flat=.25), 'dark'))
        return t
    return Piece(g, 'nylon', dict(col=col, rough=.50, sheen=.10, bump=.05, spec=.4, vary=.03, coat=.0), P, T, rib=rib, opts=dict(thick=.004, coat=.05, off=.012, shrink=[('o:hem', .055, .10), ('o:cuff', .055, .16)]))
def chinos(F, col='#B9A27A', leg=.40, rise=0):
    g = trousers(F, leg=leg, hem=.055, ease=.09, waist=.02, rise=rise)
    def P(a, g):
        i = g.info; wz = i['wz']; W_ = i['gw'] / 4
        for sd in (-1, 1): a.crease(sd, [[-W_ - .02, wz - .036], [W_ + .02, wz - .036]], .003, .2); a.stitch(sd, [[-W_ - .02, wz - .004], [W_ + .02, wz - .004]])
        a.crease(-1, [[0, wz - .036], [0, i['cz']]], .003); a.stitch(-1, curve([[.032, wz - .04], [.032, wz - .13], [.004, wz - .19]])); a.crease(1, [[0, wz], [0, i['cz']]], .003)
        for s in (1, -1): a.crease(-1, np.array([[W_ - .012 + .03, wz - .20], [W_ - .055, wz - .038]]) * [s, 1], .005, .35); a.stitch(-1, np.array([[W_ - .02 + .03, wz - .20], [W_ - .063, wz - .038]]) * [s, 1]); p = np.array([[.055, wz - .10], [.165, wz - .10]]) * [s, 1]; a.crease(1, p, .006, .4); a.stitch(1, p + [0, .006]); a.stitch(1, p - [0, .006])
        stitch_edges(a, g, ['o:hem'], .03)
    def T(S, g, V):
        i = g.info; t = [(button(S, -1, 0.001, i['wz'] - .018, .0075, MATS['horn']()), 'horn')]
        for sd, xs in ((-1, (.085, -.085)), (1, (.0, .13, -.13))):
            for x in xs: t.append((patch(S, sd, x - .006, x + .006, i['wz'] - .046, i['wz'] + .003, up=.003, name='loop'), 'cloth'))
        return t
    return Piece(g, 'cotton', dict(col=col, rough=.82, sheen=.2, twill=True, bump=.18, crumple=.34), P, T, hang='waist', opts=dict(grip=.07))
def embroider_neck(a, g, col=GOLD, w=.006, rows=3, depth=.0, slit=.15):
    i = g.info; NS, NF = i['NS'], i['NF']; base = np.concatenate([bez(NF, [NS[0] * .96, NF[1]], NS, 30)]); full = np.concatenate([flip(base)[:-1], base])
    for k, (d, ww) in enumerate([(.016, .0055), (.027, .0028), (.040, .0075)][:rows]):
        P = offset(full, -d); a.thread(-1, P, ww, col)
    P = offset(full, -.056); n = 34
    for q in resample(P, .0145): a.dot(-1, q[0], q[1], .0030, col)
def senator(F, col='#1B2A4A', short=False):
    g = top(F, sleeve=1.0, hem=F.knee[2] + .05, cuff=.27, ease=.15, nf=.045, neckw=.072, vent=.2, flare=.012)
    def P(a, g):
        i = g.info; armhole(a, g); z1 = i['NF'][1]; z0 = z1 - .36; hw = .021
        for s in (1, -1): a.crease(-1, [[s * hw, z1], [s * hw, z0]], .003)
        a.crease(-1, [[-hw, z0], [hw, z0]], .003); a.stitch(-1, [[-hw + .004, z0 + .02], [hw - .004, z0 + .02]])
        # the chest: a panel of satin-stitched lattice each side of the placket
        for s in (1, -1):
            for x, w in ((.036, .0045), (.047, .0022), (.108, .0022), (.119, .0045)): a.thread(-1, np.array([[x, z1 + (.0 if x < .06 else -.012)], [x, z0 + .02]]) * [s, 1], w, GOLD)
            a.thread(-1, np.array([[.034, z0 + .02], [.121, z0 + .02]]) * [s, 1], .0045, GOLD); zz = np.arange(z0 + .05, z1 - .035, .046)
            for z in zz:
                c = np.array([.0775, z]); th = np.linspace(0, 2 * np.pi, 5); D = c + np.stack([np.cos(th) * .024, np.sin(th) * .021], 1); a.thread(-1, D * [s, 1], .0034, GOLD); a.dot(-1, s * c[0], c[1], .0050, GOLD)
                for q in ((0, .023), (0, -.023)): a.dot(-1, s * (c[0] + q[0]), c[1] + q[1], .0022, GOLD)
        stitch_edges(a, g, ['o:hem', 'o:cuff'], .025, col=(1, 1, 1, .10))
    def T(S, g, V):
        i = g.info; z1 = i['NF'][1]; t = [(rib_collar(g, V, .036, .0025, lean=.18, name='stand'), 'cloth')]
        t.append((patch(S, -1, -.0205, .0205, z1 - (.13 if short else .362), z1 - .002, up=.0022, name='placket'), 'cloth')); gd = MATS['gold']()
        for z in (.03, .11, .19, .27)[:1 if short else 4]: t.append((button(S, -1, 0, z1 - z, .0062, gd, holes=False), 'gold'))
        return t
    return Piece(g, 'cotton', dict(col=col, rough=.66, sheen=.2, bump=.09), P, T, opts=dict(thick=.0016))
def sokoto(F, col='#1B2A4A'):
    p = chinos(F, col, leg=.36); p.trims = None; p.mat = dict(col=col, rough=.66, sheen=.2, bump=.09); return p
def agbada(F, col='#F1EAD6'):
    g = robe(F, half=.74, hem=F.knee[2] - .24, arm=.44, neckw=.115, nf=.19, vneck=False, flare=-.03, rise=.020)
    def P(a, g):
        i = g.info; NS, NF = i['NS'], i['NF']; base = bez(NF, [NS[0] * .95, NF[1]], NS, 40); full = np.concatenate([flip(base)[:-1], base]); g_ = GOLD
        for sd in (-1, 1):
            N = i['NF'] if sd < 0 else i['NB']; b = bez(N, [NS[0] * .95, N[1]], NS, 40); f = np.concatenate([flip(b)[:-1], b])
            for d, w in ((.010, .009), (.024, .004), (.036, .004), (.050, .010)): a.thread(sd, offset(f, -d), w, g_)
        # the great pocket: a tall panel on the chest with rosettes, scrolls and an eight-pointed star
        x0, x1, zt, zb = -.19, .19, NF[1] - .03, NF[1] - .47
        for m, w in ((0, .010), (.015, .0045), (.026, .0045)): a.thread(-1, np.array([[x0 + m, zt + .02 + m], [x0 + m, zb + m], [x1 - m, zb + m], [x1 - m, zt + .02 + m]]), w, g_)
        def spiral(cx, cz, r, t0, turns, sg, w=.0050):
            th = np.linspace(0, turns * 2 * np.pi, 60); rr = r * (1 - th / th[-1] * .86); a.thread(-1, np.stack([cx + sg * rr * np.cos(th + t0), cz + rr * np.sin(th + t0)], 1), lambda u: w * (1 - .45 * u), g_)
        for row, z in enumerate(np.linspace(zt - .055, zb + .065, 5)):
            for s in (1, -1): spiral(s * .118, z, .036, 0, 1.7, s); spiral(s * .062, z - .022, .024, np.pi, 1.5, s, .004); a.dot(-1, s * .158, z - .03, .0042, g_); a.dot(-1, s * .09, z + .034, .003, g_)
        c = np.array([0, (zt + zb) / 2 - .01])
        for k, R_ in enumerate((.050, .038)):
            for off in (0, np.pi / 4): th = np.linspace(0, 2 * np.pi, 5) + off; a.thread(-1, c + np.stack([np.cos(th), np.sin(th)], 1) * R_, .0045, g_)
        a.dot(-1, c[0], c[1], .012, g_); a.thread(-1, np.array([[0, zt], [0, c[1] + .06]]), .006, g_); a.thread(-1, np.array([[0, c[1] - .06], [0, zb + .03]]), .006, g_)
        for z in np.linspace(c[1] - .075, zb + .05, 4): a.dot(-1, 0.02, z, .003, g_); a.dot(-1, -0.02, z, .003, g_)
        for s in (1, -1): b = i['TC'] * [s, 1]; 
        for sd in (-1, 1):
            q = bez([-i['H'][0], i['hem']], [0, i['hem'] - .045], [i['H'][0], i['hem']], 60)
            for d, w in ((.030, .006), (.044, .003), (.066, .006)): a.thread(sd, offset(q, d), w, g_, dens=.0011)
    m = dict(col=col, rough=.60, sheen=.35, tile=HERE + 'tile-grand-agbada.png', tile_m=(.076, .065), rot90=True, bump=.32, weave=500, sheen_col='#FFE9B8', vary=.03)
    return Piece(g, 'brocade', m, P, None, opts=dict(thick=.0018, hands=True, coat=.02, off=.018))
def hoodie(F, col='#9A9EA6'):
    hem = F.hipz - .055; g = top(F, sleeve=1.02, hem=hem, cuff=.24, ease=.26, nf=.07, neckw=.085, head=.04, hemw=F.girth(F.hipz) + .08); rib = dict(where=lambda g: near(g, 'o:hem', .06) | near(g, 'o:cuff', .06))
    def P(a, g):
        armhole(a, g); i = g.info; a.stitch(-1, bez([-.2, hem + .07], [0, hem + .07], [.2, hem + .07]))
    def pk(a, b, p): return np.array([p[0] * (1 - .30 * max(0, b * .5 + .5) ** 1.2 * 1.), p[1]])
    def T(S, g, V):
        i = g.info; t = [(hood(g, V, S), 'cloth'), (patch(S, -1, -.165, .165, hem + .066, hem + .245, up=.0045, name='pouch', shape=pk), 'cloth')]
        for s in (1, -1):
            c = np.array([[s * .035, i['NF'][1] - .008], [s * .042, i['NF'][1] - .08], [s * .038, i['NF'][1] - .165], [s * .043, i['NF'][1] - .235]]); t.append((cord(S, -1, c, .0028, .0055), principled('cord', Base_Color=srgb('#E9E7E1'), Roughness=.8)[0])); p, n = S.at(-1, [c[-1]]); t.append((tube([p[0] + n[0] * .0055 + np.array([0, 0, .006]), p[0] + n[0] * .0055 - np.array([0, 0, .010])], .0032, 'tip'), 'steel'))
        return t
    return Piece(g, 'fleece', dict(col=col, rough=.92, sheen=.55, bump=.12, vary=.09), P, T, rib=rib, opts=dict(thick=.003, shrink=[('o:hem', .055, .10), ('o:cuff', .055, .16)]))
def joggers(F, col='#8A8F98'):
    g = trousers(F, leg=.29, hem=.075, ease=.13, waist=.05, thigh=.15); rib = dict(where=lambda g: near(g, 'o:hem', .055) | near(g, 'o:waist', .042))
    def P(a, g):
        i = g.info; wz = i['wz']; W_ = i['gw'] / 4
        for s in (1, -1): a.crease(-1, np.array([[W_ + .012, wz - .22], [W_ - .045, wz - .05]]) * [s, 1], .005, .35)
        a.crease(-1, [[0, wz - .04], [0, i['cz']]], .0025); a.crease(1, [[0, wz - .04], [0, i['cz']]], .0025)
    def T(S, g, V):
        i = g.info; t = []
        for s in (1, -1): t.append((cord(S, -1, [[s * .010, i['wz'] - .02], [s * .024, i['wz'] - .07], [s * .018, i['wz'] - .13], [s * .026, i['wz'] - .185]], .0028, .006), principled('cord', Base_Color=srgb('#E9E7E1'), Roughness=.8)[0]))
        return t
    return Piece(g, 'fleece', dict(col=col, rough=.92, sheen=.5, bump=.12, vary=.09), P, T, rib=rib, hang='waist', opts=dict(thick=.0025, grip=.10, shrink=[('o:hem', .05, .14)]))
# ───── hers
def shirt(F, col='#F5F5F1', ease=.17, hem=None):
    g = top(F, sleeve=1.0, hem=hem or F.hipz - .10, cuff=.23, ease=ease, nf=.06, neckw=.070, head=.02, drop=.045)
    def P(a, g):
        armhole(a, g); i = g.info; z1 = i['NF'][1]
        for x in (.016, -.016): a.crease(-1, [[x, z1], [x, i['hem'] - .01]], .0025, .22); a.stitch(-1, [[x * .7, z1], [x * .7, i['hem'] - .01]])
        yoke_back(a, g); 
        for x in (.012, -.012): a.crease(1, [[x, i['SH'][1] - .10], [x, i['SH'][1] - .32]], .003, .14)
        stitch_edges(a, g, ['o:hem'], .012); stitch_edges(a, g, ['o:cuff'], .004); 
        for sd in (-1, 1):
            for s in (1, -1): q = np.array([x for x in g.P[[k for k in g.where('o:cuff') if g.side[k] in (sd, 0)]] if x[0] * s > 0]); q = q[np.argsort(q[:, 1])]; c = g.P.mean(0); O = offset(q, .062); O = O if abs(O.mean(0)[0]) < abs(q.mean(0)[0]) else offset(q, -.062); a.crease(sd, O, .003, .3); a.stitch(sd, O)
    def T(S, g, V):
        i = g.info; z1 = i['NF'][1]; pr = MATS['pearl'](); t = [(shirt_collar(g, V, S), 'cloth')]
        for z in np.arange(z1 - .055, i['hem'] + .06, -.088): t.append((button(S, -1, 0, z, .0054, pr), 'pearl'))
        t.append((patch(S, -1, .062, .150, z1 - .235, z1 - .125, up=.0018, name='pocket', shape=lambda a, b, p: np.array([p[0], p[1] - (.012 * (1 - abs(a)) if b < -.9 else 0)])), 'cloth')); return t
    return Piece(g, 'poplin', dict(col=col, rough=.72, sheen=.12, bump=.05, vary=.02, crumple=.38), P, T, opts=dict(thick=.0010))
def iro(F, col='#6B1F3A'):
    g = skirt(F, hem=.12, hemw=1.22, ease=.05, waist=.0, rise=.0)
    def P(a, g):
        i = g.info; x = .10; e = curve([[x - .03, i['wz']], [x + .01, (i['wz'] + .5) / 2 + .1], [x + .035, i['hem'] - .02]]); a.crease(-1, e, .008, .45); a.thread(-1, offset(e, .012), .005, GOLD); a.thread(-1, offset(e, .022), .0025, GOLD)
        for sd in (-1, 1): q = np.array([[-.3, i['hem']], [.3, i['hem']]]); a.thread(sd, q + [0, .03], .006, GOLD); a.thread(sd, q + [0, .045], .003, GOLD)
    def T(S, g, V):
        i = g.info; return [(edge_band(S, -1, [[-i['gw'] / 4 + .002, i['wz'] - .001], [i['gw'] / 4 - .002, i['wz'] - .001]], w=-.05, up=.003), 'cloth'), (edge_band(S, 1, [[-i['gw'] / 4 + .002, i['wz'] - .001], [i['gw'] / 4 - .002, i['wz'] - .001]], w=-.05, up=.003), 'cloth')]
    return Piece(g, 'brocade', dict(col=col, rough=.74, sheen=.35, tile=HERE + 'tile-iro.png', tile_m=(.062, .053), bump=.32, weave=500, vary=.04, sheen_col='#FFB7A0'), P, T, hang='waist', opts=dict(thick=.0018, grip=.08))
def haori(F, col='#3A3E45', gap=0):
    g = robe(F, half=.60, hem=F.knee[2] + .14, arm=.40, neckw=.082, nf=.02 + .0, nb=.012, gap=gap, open_=True, taper=.0, flare=-.30, rise=.018)
    def P(a, g):
        i = g.info
        for sd in (-1, 1):
            for s in (1, -1): a.crease(sd, np.array([[F.S[0] + .075, F.S[2] + .03], [F.S[0] + .07, F.S[2] - .26]]) * [s, 1])
        a.crease(1, [[0, i['zn'] - .02], [0, i['hem'] - .03]], .003)
    def T(S, g, V):
        i = g.info; t = []
        for s in (1, -1): e = np.array([[s * (.003 + gap * (1 - .5 * t)), i['hem'] - .022 + t * (i['NF'][1] - i['hem'] + .022)] for t in np.linspace(0, 1, 70)]); t.append((edge_band(S, -1, e, w=(-.048 if s > 0 else .048), up=.0032), 'cloth'))
        t.append((rib_collar(g, V, .030, .0050, lean=-.05, closed=False, name='kcol', down=.02), 'cloth')); return t
    return Piece(g, 'linen', dict(col=col, rough=.86, sheen=.25, bump=.30, weave=420, vary=.10), P, T, opts=dict(thick=.0016, coat=.06, off=.010, hands=True))
def wideleg(F, col='#F1EAD6'):
    p = chinos(F, col, leg=.62, rise=.03); p.g = trousers(F, leg=.66, hem=.028, ease=.12, waist=.015, rise=.035, thigh=.18); base = p.paint
    def P(a, g):
        base(a, g); i = g.info
        for s in (1, -1): a.crease(-1, np.array([[.080, i['wz'] - .036], [.094, i['wz'] - .20]]) * [s, 1], .004, .3); a.crease(-1, np.array([[.11, i['wz'] - .036], [.12, i['wz'] - .15]]) * [s, 1], .004, .25); a.crease(-1, curve(np.array([[.094, i['wz'] - .20], [.13, .55], [.165, .03]]) * [s, 1]), .003, -.16)
    p.paint = P; p.fab = 'linen'; p.mat = dict(col=col, rough=.85, sheen=.2, bump=.26, weave=420, vary=.05, crumple=.4); return p
def boubou(F, col='#2f3e8f'):
    g = robe(F, half=.70, hem=.10, arm=.34, neckw=.098, nf=.14, flare=-.08, rise=.010)
    def P(a, g):
        i = g.info
        for sd in (-1, 1):
            N = i['NF'] if sd < 0 else i['NB']; b = bez(N, [i['NS'][0] * .95, N[1]], i['NS'], 40); f = np.concatenate([flip(b)[:-1], b])
            for d, w in ((.008, .008), (.022, .003), (.031, .003)): a.thread(sd, offset(f, -d), w, rgb('#E9ECF7'))
        z = i['NF'][1]; a.thread(-1, [[0, z - .035], [0, z - .20]], .005, rgb('#E9ECF7'))
        for q in np.linspace(.05, .19, 6): a.dot(-1, .014, z - q, .0032, rgb('#E9ECF7')); a.dot(-1, -.014, z - q, .0032, rgb('#E9ECF7'))
    return Piece(g, 'cotton', dict(col=col, rough=.74, sheen=.2, tile=HERE + 'tile-adire.png', tile_m=.125, bump=.10, vary=.10), P, None, opts=dict(thick=.0012, hands=True, coat=.03, off=.010))
def gown(F, col='#6E1423'):
    g = top(F, sleeve=0, hem=.05, ease=.012, nf=.20, nb=.26, neckw=.105, head=.30, drop=.05, side_curve=.052, hemw=1.55, vneck=True)
    def P(a, g):
        i = g.info
        for s in (1, -1):
            for sd in (-1, 1): a.crease(sd, curve(np.array([[.075, i['A'][1] - .02], [.055, F.hipz + .22], [.082, F.hipz - .02]]) * [s, 1]), .003, .16)
    return Piece(g, 'silk', dict(col='#4A0D1A', rough=.62, sheen=1.0, bump=.03, spec=.12, vary=.10, sheen_col='#E8607A', crumple=.12), P, None, opts=dict(thick=.0012))
PIECES = {'olive-bomber': ('male', bomber), 'classic-tee': ('male', tee), 'chinos': ('male', chinos), 'senator': ('male', senator), 'sokoto': ('male', sokoto), 'grand-agbada': ('male', agbada), 'grey-hoodie': ('male', hoodie), 'grey-joggers': ('male', joggers),
 'classic-shirt': ('female', shirt), 'iro-wrapper': ('female', iro), 'haori': ('female', haori), 'tank': ('female', tank), 'wide-leg': ('female', wideleg), 'adire-boubou': ('female', boubou), 'evening-gown': ('female', gown)}
LOOKS = {'weekend': ('male', ['chinos', 'classic-tee', 'olive-bomber']), 'studio': ('female', ['tank', 'wide-leg', 'haori']), 'owambe': ('male', ['sokoto', 'senator', 'grand-agbada']), 'market': ('female', ['iro-wrapper', 'classic-shirt']), 'off-duty': ('male', ['grey-joggers', 'grey-hoodie']), 'indigo': ('female', ['adire-boubou'])}
