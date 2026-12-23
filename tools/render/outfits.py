"""Any design from the studio, cut, sewn and put on a person: spec -> the clothes, what they are worn with, and who wears them."""
from wardrobe import *
import wardrobe as WR
import person, solve
PXM = .00195                                                 # one unit of the studio's prints, in metres
FABRIC = {
 'silk': ('silk', dict(rough=.50, sheen=.22, bump=.05, weave=900, spec=.34, crumple=.16, vary=.04)), 'velvet': ('silk', dict(rough=.70, sheen=1.0, bump=.03, spec=.12, vary=.10, crumple=.12)), 'chiffon': ('silk', dict(rough=.62, sheen=.35, bump=.04, spec=.3, vary=.04, crumple=.22)),
 'wool': ('wool', dict(rough=.84, sheen=.30, bump=.20, weave=640, twill=True, spec=.25, vary=.05, crumple=.10)), 'linen': ('linen', dict(rough=.86, sheen=.20, bump=.28, weave=420, vary=.07, crumple=.42)), 'cotton': ('cotton', dict(rough=.74, sheen=.18, bump=.09, vary=.04, crumple=.28)),
 'ankara': ('poplin', dict(rough=.58, sheen=.14, bump=.07, spec=.42, vary=.05, crumple=.30)), 'aso-oke': ('brocade', dict(rough=.62, sheen=.35, bump=.32, weave=500, vary=.04)), 'brocade': ('brocade', dict(rough=.48, sheen=.45, bump=.22, weave=520, spec=.45, vary=.04)),
 'lace': ('cotton', dict(rough=.72, sheen=.25, bump=.34, weave=300, vary=.03, crumple=.12)), 'jersey': ('jersey', dict(rough=.88, sheen=.32, bump=.08, vary=.03)), 'denim': ('denim', dict(rough=.82, sheen=.12, bump=.34, weave=520, twill=True, vary=.16, crumple=.40)), 'nylon': ('nylon', dict(rough=.46, sheen=.10, bump=.05, spec=.42, vary=.03, coat=.02)),
 'fleece': ('fleece', dict(rough=.92, sheen=.5, bump=.12, vary=.08))}
def lighter(h, k): c = rgb(h); return '#%02x%02x%02x' % tuple(int(255 * (x + (1 - x) * k)) for x in c)
def lum(h): r, g, b = rgb(h); return .3 * r + .59 * g + .11 * b
def mat_of(s, fabric=None):
    f = fabric or s['fabric']; f = 'fleece' if f == 'jersey' and s['garment'] in ('hoodie', 'joggers') else f; fab, m = FABRIC[f]; m = dict(m, col=s['hex'] if lum(s['hex']) < .80 else '#%02x%02x%02x' % tuple(int(255 * c * .885) for c in rgb(s['hex'])))
    if lum(s['hex']) < .40: m['sheen'] *= .55
    m['sheen_col'] = lighter(s['hex'], .45 if f == 'velvet' else .55)
    if s.get('tile'): m['tile'] = s['tile']['f']; m['tile_m'] = (s['tile']['w'] * PXM, s['tile']['h'] * PXM)
    return fab, m
Zs = lambda F: {'hip': F.hipz - .085, 'knee': F.knee[2] + .045, 'midi': F.knee[2] - .16, 'ankle': F.ankle[2] + .10, 'full': .045}
EASE = {'fitted': .055, 'regular': .15, 'relaxed': .25}
ARM = {'sleeveless': 0, 'short': .40, 'three-quarter': .70, 'long': 1.0}
# ───────── embroidery
def neck_line(g, sd=-1):
    ids = [i for i in g.where('o:neck') if g.side[i] in (sd, 0)]; P = g.P[ids]; P = P[np.argsort(P[:, 0])]; return resample(P, .006)
def emb_neck(a, g, col, d=1):
    P = neck_line(g); 
    for q, w in ((.012, .0055), (.022, .0026), (.034, .0060))[:1 + d]: a.thread(-1, offset(P, -q), w, col)
    for q in resample(offset(P, -.047 if d > 1 else -.033), .013): a.dot(-1, q[0], q[1], .0026, col)
    B = neck_line(g, 1); a.thread(1, offset(B, -.012), .0055, col); a.thread(1, offset(B, -.022), .0026, col); z = g.info['NF'][1]
    for x in (.012, -.012): a.thread(-1, [[x, z - .004], [x, z - .150]], .0038, col)
    a.thread(-1, [[-.012, z - .150], [0, z - .166], [.012, z - .150]], .0038, col)
    for q in np.linspace(.02, .14, 7): a.dot(-1, 0, z - q, .0024, col)
def emb_chest(a, g, col, d=2, wide=1.):
    """a worked panel down the chest: borders, scrolls and a chain of diamonds"""
    z1 = g.info['NF'][1] - .006; H_ = {1: .20, 2: .31, 3: .43}[d]; z0 = z1 - H_; hw = {1: .040, 2: .072, 3: .092}[d] * wide; P = neck_line(g)
    for q, w in ((.012, .0060), (.024, .0030), (.036, .0066))[:d + 1]: a.thread(-1, offset(P, -q), w, col)
    B = neck_line(g, 1); a.thread(1, offset(B, -.012), .006, col); a.thread(1, offset(B, -.024), .003, col)
    for m_, w in ((0, .0060), (.011, .0026), (.020, .0026))[:d + 1 if d < 3 else 3]:
        x = hw - m_; a.thread(-1, np.array([[-x, z1 - .012], [-x, z0 + .02 + m_], [0, z0 - .028 + m_ * 1.2], [x, z0 + .02 + m_], [x, z1 - .012]]), w, col)
    def spiral(cx, cz, r, t0, turns, sg, w=.0036): th = np.linspace(0, turns * 2 * np.pi, 46); rr = r * (1 - th / th[-1] * .86); a.thread(-1, np.stack([cx + sg * rr * np.cos(th + t0), cz + rr * np.sin(th + t0)], 1), lambda u: w * (1 - .45 * u), col)
    n = {1: 4, 2: 6, 3: 8}[d]
    for z in np.linspace(z1 - .045, z0 + .035, n):
        D = np.array([[0, z + .019], [.012, z], [0, z - .019], [-.012, z], [0, z + .019]]); a.thread(-1, D, .0030, col); a.dot(-1, 0, z, .0034, col)
        if d > 1:
            for s in (1, -1): spiral(s * hw * .50, z - .010, .0175 if d > 2 else .0145, 0, 1.6, s); a.dot(-1, s * hw * .76, z + .008, .0024, col)
def emb_band(a, g, tag, col, k=1.0, sides=(-1, 1)):
    for sd in sides:
        ids = [i for i in g.where(tag) if g.side[i] in (sd, 0)]
        if len(ids) < 3: continue
        P = g.P[ids]
        for sg in ((1, -1) if tag == 'o:cuff' else (0,)):
            Q = P[P[:, 0] * sg > 0] if sg else P
            if len(Q) < 3: continue
            ax = 0 if np.ptp(Q[:, 0]) > np.ptp(Q[:, 1]) else 1; Q = Q[np.argsort(Q[:, ax])]; c = g.P.mean(0)
            def inn(d): o = offset(resample(Q, .01), d); o2 = offset(resample(Q, .01), -d); return o if np.linalg.norm(o.mean(0) - c) < np.linalg.norm(o2.mean(0) - c) else o2
            for d, w in ((.020 * k, .0055), (.031 * k, .0026), (.062 * k, .0026), (.073 * k, .0055)): a.thread(sd, inn(d), w, col, dens=.0010)
            L = resample(inn(.0465 * k), .030)
            for q in L: a.thread(sd, q + np.array([[0, .011], [.010, 0], [0, -.011], [-.010, 0], [0, .011]]) * k, .0024, col); a.dot(sd, q[0], q[1], .0026, col)
def embroider(a, g, s):
    e, col, d = s['embroidery'], rgb(s['ax']), int(s.get('density', 2))
    if e == 'none': return
    if e == 'neck': emb_neck(a, g, col, d)
    else: emb_chest(a, g, col, d)
    if e in ('chest-hem', 'full'): emb_band(a, g, 'o:hem', col)
    if e == 'full': emb_band(a, g, 'o:cuff', col, .8)
# ───────── necklines and collars
def square_neck(N, NS): return [[N[0], N[1]], [NS[0] - .004, N[1] + .002], [NS[0] - .001, (N[1] + NS[1]) / 2], NS]
def heart_neck(N, NS): return np.concatenate([bez(N, [.018, N[1] + .044], [.066, N[1] + .046], 12), bez([.066, N[1] + .046], [.104, N[1] + .052], NS, 12)[1:]])
def collar(s, g, V, S, rib=False):
    c = s['collar']
    if c == 'mandarin': return [(rib_collar(g, V, .036, .0025, lean=.18, name='stand'), 'cloth')]
    if c == 'neat': return [(shirt_collar(g, V, S, .030, .038, .064, wide=.34), 'cloth')]
    if c in ('classic', 'polo'): return [(shirt_collar(g, V, S, *((.022, .038, .062) if c == 'polo' else ())), 'cloth')]
    if c == 'rib' or rib: return [(rib_collar(g, V, .020 if c != 'rib' else .042, .003, lean=.6 if c != 'rib' else .22), 'rib')]
    return []
def belt(g, V, z, h, mat, x=.24, up=.004, buckle=None, bow=False):
    """a belt or a sash: a band wrapped round the garment where it is drawn in"""
    m = (np.abs(V[:, 2] - z) < h * .7) & (np.abs(g.P[:, 0]) < (g.info['A'][0] + .010 if 'A' in g.info else x)) & (np.abs(g.P[:, 1] - z) < .12); q = V[m][:, :2]; H = q[ConvexHull(q).vertices]; H = H[np.argsort(np.arctan2(*(H - H.mean(0)).T))]; L = np.concatenate([H, H[:1]]); d = np.r_[0, np.cumsum(np.hypot(*np.diff(L, axis=0).T))]; n = 120; u = np.linspace(0, d[-1], n, endpoint=False); R_ = np.stack([np.interp(u, d, L[:, k]) for k in (0, 1)], 1); from scipy.ndimage import gaussian_filter1d; R_ = gaussian_filter1d(R_, 2, axis=0, mode='wrap'); c = R_.mean(0); o = (R_ - c) / np.linalg.norm(R_ - c, axis=1, keepdims=True); rows = []
    for t, k in ((-1, -.2), (-.92, 1), (-.3, 1.15), (.3, 1.15), (.92, 1), (1, -.2)): p = R_ + o * (up * k + .001); rows.append(np.c_[p, np.full(n, z + t * h / 2)])
    A = np.stack(rows, 1).reshape(-1, 3); UV = np.array([[u[i], j * h / 5] for i in range(n) for j in range(6)]); ob = mesh_obj('belt', A, grid_faces(n, 6, True), uv=UV); ob.data.uv_layers[0].name = 'UVm'; sub(ob, 1); ob.data.materials.append(mat); out = [ob]
    if buckle:
        i = np.argmin(R_[:, 1] + np.abs(R_[:, 0]) * .5); p = R_[i] + o[i] * (up + .003); w = h * .62; pts = [[p[0] + a * w, p[1], z + b * h * .60] for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; P = np.concatenate([np.linspace(pts[k], pts[(k + 1) % 4], 8, endpoint=False) for k in range(4)]); b_ = tube(P, .0028, 'buckle', 8, close=True); b_.data.materials.append(buckle); out.append(b_)
    return [(x_, None) for x_ in out]
def cinch(g, z, d=.022, x=.5):
    for i, (px, pz) in enumerate(g.P):
        if abs(pz - z) < d and abs(px) < x: g.tag[i].add('belt')
# ───────── the garments
def kaftan(F, s, inner=False):
    fab, m = mat_of(s); rel = s['fit']; hem = Zs(F)[s['length']]; long_ = s['length'] in ('ankle', 'full', 'midi'); c = s['collar']; nf = {'round': .085, 'v': .175, 'mandarin': .045, 'classic': .055, 'hood': .115}[c]; arm = ARM[s['sleeves']]; lion = s['pattern'] == 'lion'
    g = top(F, sleeve=arm, hem=hem, cuff={'fitted': .25, 'regular': .29, 'relaxed': .37}[rel] + (.04 if arm < .9 else 0), ease=EASE[rel] + .03, nf=nf, neckw=.074 if c in ('mandarin', 'classic') else .082, vneck=c == 'v', flare={'hip': .004, 'knee': .012, 'midi': .024, 'ankle': .036, 'full': .046}[s['length']] * (1.7 if rel == 'relaxed' else 1))
    def P(a, g):
        if s.get('contrast'): contrast(a, g, rgb(s['ax']))
        i = g.info; armhole(a, g); z1 = i['NF'][1]; full = s['buttons'] and not lion; z0 = z1 - (.36 if not full else z1 - hem - .22 if long_ and s['collar'] == 'classic' else .40)
        if c in ('mandarin', 'classic') or full:
            for x in (.019, -.019): a.crease(-1, [[x, z1], [x, z0]], .003)
            a.crease(-1, [[-.019, z0], [.019, z0]], .003)
        elif c == 'hood':
            col = rgb(s['ax']); zb = z1 - .40
            for x, w in ((.013, .0052), (.022, .0022)): [a.thread(-1, [[x * q, z1 - .01], [x * q, zb]], w, col) for q in (1, -1)]
            a.thread(-1, [[-.022, zb], [0, zb - .030], [.022, zb]], .0050, col)
            for z in np.arange(z1 - .02, zb, -.0145): a.dot(-1, 0, z, .0052, col, .5)
            for sd in (-1, 1): emb_band(a, g, 'o:cuff', col, .35, (sd,))
        elif c == 'round' and s['embroidery'] == 'none': a.crease(-1, [[0, z1], [0, z1 - .14]], .003)
        stitch_edges(a, g, ['o:hem', 'o:cuff'], .025); embroider(a, g, s)
        if s['pockets']: a.crease(-1, [[.075, z1 - .20], [.150, z1 - .20]], .003); a.stitch(-1, [[.075, z1 - .212], [.150, z1 - .212]])
        for sd in (-1, 1):
            for q in (1, -1): h = g.info['H']; a.crease(sd, np.array([[h[0] - .004, h[1] + .20], [h[0] - .004, h[1]]]) * [q, 1], .004, .3)
    def T(S, g, V):
        t = collar(s, g, V, S); i = g.info; z1 = i['NF'][1]; mt = MATS['gold']() if lion or lum(s['ax']) > .3 and s['ax'].lower() != '#c9cdd2' else MATS['steel']()
        if c in ('mandarin', 'classic') or s['buttons']:
            n = 4 if not s['buttons'] else 6
            if lion:                                             # gold buttons joined by a chain that hangs in loops
                Zb = [z1 - .034 - k * .088 for k in range(4)]; t += [(button(S, -1, 0, z, .0105, mt, holes=False), 'gold') for z in Zb]
                for a_, b_ in zip(Zb, Zb[1:]):
                    q = np.linspace(0, 1, 26); L = np.stack([.004 + .046 * np.sin(np.pi * q) * (.8 + .4 * q), a_ + (b_ - a_) * q - .016 * np.sin(np.pi * q)], 1); p, nn = S.at(-1, L); p = p + nn * .0035
                    for j in range(len(p) - 1):
                        d = p[j + 1] - p[j]; l_ = np.linalg.norm(d); d /= l_; sd_ = np.cross(d, nn[j]) if j % 2 else nn[j]; th = np.linspace(0, 2 * np.pi, 13); c_ = (p[j] + p[j + 1]) / 2; t.append((tube(c_ + np.outer(np.cos(th), d) * l_ * .78 + np.outer(np.sin(th), sd_) * .0022, .00075, 'link', 6), 'gold'))
            else:
                for k in range(n): t.append((button(S, -1, 0, z1 - .028 - k * (.082 if n == 4 else .064), .0062, mt, holes=False), 'gold'))
        if c == 'hood': t.append((hood(g, V, S, back=.30), 'cloth'))
        if c in ('round', 'v'): t.append((rib_collar(g, V, .005, .0022, lean=.3, name='facing'), 'cloth'))
        return t
    return Piece(g, fab, m, P, T, opts=dict(thick=.0016, hands=rel == 'relaxed'))
def robe_of(F, s):
    fab, m = mat_of(s); hem = {'knee': F.knee[2], 'midi': F.knee[2] - .14, 'ankle': F.knee[2] - .24, 'full': .10}.get(s['length'], F.knee[2] - .2)
    if s['garment'] == 'agbada':
        WR.GOLD = rgb(s['ax']); p = WR.agbada(F, s['hex'])
        if s['embroidery'] == 'chest' and s['pattern'] != 'stripe': pass
        p.mat = dict(m, sheen_col=lighter(s['hex'], .5)); p.fab = fab; return p
    g = robe(F, half=.70, hem=.10 if s['length'] != 'knee' else F.knee[2], arm=.34, neckw=.098, nf=.14 if s['collar'] != 'v' else .20, vneck=s['collar'] == 'v', flare=-.08, rise=.010); col = rgb(s['ax'])
    def P(a, g):
        for sd in (-1, 1):
            f = neck_line(g, sd)
            for d, w in ((.008, .008), (.022, .003), (.031, .003)): a.thread(sd, offset(f, -d), w, col)
        if s['embroidery'] != 'none': emb_chest(a, g, col, 2, 1.15) if s['embroidery'] != 'neck' else emb_neck(a, g, col, 2)
        else:
            z = g.info['NF'][1]; a.thread(-1, [[0, z - .035], [0, z - .20]], .005, col)
            for q in np.linspace(.05, .19, 6): a.dot(-1, .014, z - q, .0032, col); a.dot(-1, -.014, z - q, .0032, col)
    return Piece(g, fab, m, P, None, opts=dict(thick=.0012, hands=True, coat=.03, off=.010))
def dress(F, s):
    fab, m = mat_of(s); c = s['collar']; hem = Zs(F)[s['length']]; arm = ARM[s['sleeves']]; fit = s['fit']; waz = F.hipz + .20; L = s['length']; op = dict(thick=.0014); nf = {'round': .085, 'v': .17, 'square': .115, 'sweetheart': .165, 'off-shoulder': .13, 'mandarin': .045, 'classic': .055}[c]
    if L == 'full' and fit == 'fitted': hemw, sc, ease = 1.75, .055, .015              # a gown: close to the knee, then out
    elif fit == 'fitted': hemw, sc, ease = F.girth(F.hipz) + (.04 if L in ('knee', 'midi') else .16), .034, .035
    elif fit == 'regular': hemw, sc, ease = (2.0 if s['belt'] else 1.5), .044, .06
    else: hemw, sc, ease = (4.4 if L in ('ankle', 'full') else 2.15), .046, .05
    gh = (F.girth(F.hipz - .01) + (.045 if fit == 'fitted' else .10)) / 4; via = None
    if L == 'full' and fit == 'fitted': via = [(gh, F.hipz), (gh * .97, F.hipz - .14), (gh * .90, F.knee[2] + .08), (gh * .98, F.knee[2] - .10)]
    elif fit == 'fitted': via = [(gh, F.hipz), (gh * .985, F.hipz - .13)]; hemw = gh * 4 * .95
    kw = dict(neckpts=square_neck) if c == 'square' else dict(neckpts=heart_neck) if c == 'sweetheart' else dict(vneck=c == 'v')
    if s['puff'] and arm: kw['wide'] = .19; arm = .36
    if c == 'off-shoulder': return bardot(F, s, fab, m, hem, hemw, sc, ease)
    g = top(F, sleeve=arm, hem=hem, ease=ease, nf=nf, nb=.10 if c == 'sweetheart' else .03, neckw={'square': .098, 'sweetheart': .120, 'mandarin': .066, 'classic': .074}.get(c, .088), head=.30 if c == 'sweetheart' else .03 if arm else .62, drop=.035, side_curve=sc, hemw=hemw, arc=hemw > 1.3, cuff=.29 if arm < .5 else .24, via=via, **kw)
    if c == 'sweetheart': op['hold'] = ['o:neck']; op['off'] = .004
    if fit != 'fitted' or L == 'full': mermaid(F, g, hem, hemw, fit)
    if s['puff']: op['shrink'] = [('o:cuff', .03, .42)]
    if s['belt'] or fit in ('relaxed', 'regular'): cinch(g, waz); op.setdefault('shrink', []).append(('belt', .014, .20 if fit == 'regular' else .14))
    def P(a, g):
        i = g.info; 
        if s['pattern'] == 'tibeb': tibeb(a, g, s)
        if arm: armhole(a, g)
        if s.get('corset'): corset(a, g, waz - .145, i['A'][1] + .045, waz)
        else:
          for q in (1, -1):
            for sd in (-1, 1): a.crease(sd, curve(np.array([[.078, i['A'][1] - .02], [.060, waz], [.086, F.hipz - .02]]) * [q, 1]), .003, .16)
        if c == 'classic':
            for x in (.016, -.016): a.crease(-1, [[x, i['NF'][1]], [x, hem + .004]], .0026, .24); a.stitch(-1, [[x * .7, i['NF'][1]], [x * .7, hem + .01]])
            yoke_back(a, g)
        if fit != 'fitted': [a.crease(sd, [[-.26, waz], [.26, waz]], .0035, .24) for sd in (-1, 1)]
        stitch_edges(a, g, ['o:hem', 'o:cuff'], .018); embroider(a, g, s)
        if c == 'mandarin': k = curve([[0, i['NF'][1]], [.05, i['NF'][1] - .05], [.115, i['A'][1] + .035]]); a.crease(-1, k, .005, .3); a.thread(-1, offset(k, .004), .004, rgb(s['ax']))
        if c in ('round', 'square', 'v', 'sweetheart'): a.stitch(-1, offset(neck_line(g), -.010))
    def T(S, g, V):
        t = collar(s, g, V, S); i = g.info
        if c == 'mandarin':
            for x, z in ((.004, i['NF'][1] - .004), (.060, i['NF'][1] - .062), (.110, i['A'][1] + .038)): t.append((button(S, -1, x, z, .0062, principled('frog', Base_Color=srgb(s['ax']), Roughness=.4)[0], holes=False), 'gold'))
        if c in ('round', 'v', 'square'): t.append((rib_collar(g, V, .004, .002, lean=.3, name='facing'), 'cloth'))
        if c == 'classic':
            for z in np.arange(i['NF'][1] - .055, hem + .16, -.092):
                if not s['belt'] or abs(z - waz) > .036: t.append((button(S, -1, 0, z, .0066, MATS['horn']()), None))
        if s['belt']: t += belt(g, V, waz, .042, cloth('belt', **dict(FABRIC['cotton'][1], col=s['ax'])), buckle=principled('bk', Base_Color=srgb(s['ax']), Roughness=.35)[0])
        return t
    return Piece(g, fab if not (L == 'full' and s['fabric'] == 'velvet') else 'crepe', m, P, T, opts=op)
def mermaid(F, g, hem, hemw, fit): pass
def bardot(F, s, fab, m, hem, hemw, sc, ease):
    """off the shoulder: the top edge runs straight round the arms and the chest"""
    S2 = np.array([F.S[0], F.S[2]]); W2 = np.array([F.W[0], F.W[2]]); ax = (W2 - S2) / np.linalg.norm(W2 - S2); L = np.linalg.norm(W2 - S2); up = np.array([-ax[1], ax[0]]); up = up if up[1] > 0 else -up; h = .013; chz = F.S[2] - .13; gc = F.girth(chz); ch = (gc + ease) / 4; A = np.array([ch, chz - .045]); waz = F.hipz + .20; T0 = .14; rt = lambda t: F.armgirth(np.clip(t, .12, .95)) / 4 * .86 + .004; wt = lambda t: np.interp(t, [0, .2, 1], [0, (F.armgirth(.2) + .05) / 2, .115])
    NS = S2 + ax * L * T0 + up * rt(T0); tp = [S2 + ax * L * t + up * rt(t) for t in np.linspace(T0, 1, 8)]; cu = tp[-1]; cl = cu - up * wt(1); un = [cl] + [S2 + ax * L * t + up * (rt(t) - wt(t)) for t in np.linspace(1, .34, 6)[1:]]; under_ = np.concatenate([curve(un, 40), bez(un[-1], A * .55 + un[-1] * .45 + [-.01, .02], A)[1:]]); H = np.array([hemw / 4, hem]); kz = F.knee[2] + .06; gh = (F.girth(F.hipz) + .03) / 4
    side = curve([A, [ch - sc, waz], [gh, F.hipz], [gh * .92, (F.hipz + kz) / 2], [gh * .86, kz], [hemw / 4 * .62, (kz + hem) / 2], H], 90); zN = F.S[2] - .055
    def out(front): N = np.array([0, zN - (.0 if front else -.004)]); R = [('o:neck', bez(N, [NS[0] * .55, N[1] - .002], NS)), ('s:sh', curve(tp, 60)), ('o:cuff', np.array([cu, cl])), ('s:un', under_), ('s:si', side), ('o:hem', bez(H, [H[0] * .5, hem - .004], [0, hem - .006]))]; return R + [('o:hem' if t == 'o:hem' else t if t[0] == 'o' else t + 'R', flip(p)) for t, p in R[::-1]]
    g = Garment([(Panel(out(True), h), -1), (Panel(out(False), h), 1)], h, bulge=.022); g.info = dict(NS=NS, NF=np.array([0, zN]), NB=np.array([0, zN + .004]), SH=np.array([F.S[0], F.S[2]]), A=A, H=H, hem=hem, zn=NS[1], chz=chz)
    def P(a, g):
        for q in (1, -1):
            for sd in (-1, 1): a.crease(sd, curve(np.array([[.078, A[1] - .02], [.060, waz], [.086, F.hipz - .02]]) * [q, 1]), .003, .14)
        emb_band(a, g, 'o:hem', rgb(s['ax']), 1.2)
    def T(S, g, V): return [(rib_collar(g, V, .016, .003, lean=.1, name='edge', down=.02), 'cloth')]
    return Piece(g, fab, m, P, T, opts=dict(thick=.0014, hold=['o:neck'], off=.005))
def jacket(F, s):
    """a tailored jacket: it closes at one button, the lapels fold back from there"""
    fab, m = mat_of(s); hem = F.hipz - .115; bz = F.hipz + .155; zn0 = F.V[(abs(F.V[:, 0] - .072) < .012) & F.tor][:, 2].max() + .004 + .013 * 2; g = top(F, sleeve=1.0, hem=hem, cuff=.30, ease=.20, nf=zn0 - bz, neckw=.072, vneck=True, open_=True, layer=2, head=.035, drop=.035, side_curve=.022, hemw=F.girth(F.hipz) + .24, h=.013); satin = s['collar'] == 'shawl'
    def P(a, g):
        armhole(a, g); i = g.info
        for q in (1, -1):
            a.crease(-1, curve(np.array([[.108, i['A'][1] - .02], [.092, bz], [.104, hem + .11]]) * [q, 1]), .003, .18)
            if s['pockets']: a.crease(-1, np.array([[.082, hem + .165], [.170, hem + .172]]) * [q, 1], .0035, .3)
        a.crease(1, [[0, i['NB'][1]], [0, hem]], .003, .2); a.crease(-1, [[.085, bz + .185], [.150, bz + .195]], .004, .3); stitch_edges(a, g, ['o:cuff'], .03)
    def T(S, g, V):
        i = g.info; t = []; N, NS = np.array([0, bz]), i['NS']; bm = principled('btn', Base_Color=srgb(lighter(s['hex'], .08) if not satin else '#0c0d10'), Roughness=.35)[0]; lm = cloth('lap', **(dict(FABRIC['silk'][1], col=s['hex'], rough=.30, spec=.6) if satin else m)); K = 34
        for q in (1, -1):
            rows = []
            for a_ in np.linspace(0, 1, K):
                e = N + (NS - N) * a_; dn = np.array([(NS - N)[1], -(NS - N)[0]]); dn /= np.linalg.norm(dn)
                w = .078 * np.sin(np.pi * min(1, a_ * 1.05) * .55) ** .75 * (1 if satin else (1.10 if a_ < .74 else .42 + 0 * a_)) * (1 if a_ < .9 or not satin else 1 - (a_ - .9) * 4)
                rows.append([e + dn * w * b for b in np.linspace(0, 1, 7)])
            G = np.array(rows).reshape(-1, 2) * [q, 1]; p, n = S.at(-1, G); lift = np.tile(np.interp(np.linspace(0, 1, 7), [0, .25, .8, 1], [.0075, .0085, .0055, .0040]), K); o = mesh_obj('lapel', p + n * lift[:, None], grid_faces(K, 7), uv=G + 5); o.data.uv_layers[0].name = 'UVm'; so = o.modifiers.new('so', 'SOLIDIFY'); so.thickness = .0022; so.offset = 0; sub(o, 1); o.data.materials.append(lm); t.append((o, None))
            if s['pockets']: t.append((patch(S, -1, *(sorted((q * .080, q * .172))), hem + .120, hem + .168, up=.0024, name='flap'), 'cloth'))
        L, fl, sd = neckline(g, V, 100); u = np.linspace(0, 1, len(L)); e = np.minimum(u, 1 - u) * 2; O = frame_out(L); k = e > .50; Lk, Ok, ek = L[k], O[k], e[k]; f = np.clip((ek - .50) / .10, .35, 1); rw = []
        for up, ou in ((-.006, .002), (.014, .003), (.026, .004), (.029, .010), (.020, .020), (-.002, .030), (-.020, .036)): rw.append(Lk + np.array([0, 0, 1.]) * (up * f)[:, None] + Ok * (ou * f)[:, None])
        A = np.stack(rw, 1); o = mesh_obj('jcol', A.reshape(-1, 3), grid_faces(len(Lk), 7), uv=np.array([[i * .006, j * .012] for i in range(len(Lk)) for j in range(7)])); o.data.uv_layers[0].name = 'UVm'; so = o.modifiers.new('so', 'SOLIDIFY'); so.thickness = .002; sub(o, 1); o.data.materials.append(lm); t.append((o, None))
        for z in ((bz - .004, bz - .105) if not satin else (bz - .004,)): t.append((button(S, -1, .010, z, .0092, bm), None))
        for q in (1, -1): t.append((patch(S, -1, .088, .150, bz + .186, bz + .204, up=.002, name='welt'), 'cloth')) if q > 0 else None
        return t
    return Piece(g, fab if fab != 'silk' else 'wool', m, P, T, opts=dict(thick=.0026, coat=.05, off=.014))
def tie(col, bow=False, z0=None):
    def T(S, g, V):
        i = g.info; z1 = i['NF'][1]; m = cloth('tie', **dict(FABRIC['silk'][1], col=col, twill=True, bump=.15, weave=600))
        if bow:
            out = []
            for q in (1, -1): o, G, sd = patch(S, -1, -.055, .055, z1 - .030, z1 + .012, up=.010, name='bow', shape=lambda a, b, p, q=q: np.array([q * (.004 + .046 * (a * .5 + .5)), z1 - .010 + b * (.008 + .014 * (a * .5 + .5) ** .7)])); o.data.materials.append(m); out.append((o, None))
            o, G, sd = patch(S, -1, -.008, .008, z1 - .020, z1 + .001, up=.0135, name='knot'); o.data.materials.append(m); return out + [(o, None)]
        a, G, sd = patch(S, -1, -.030, .030, z0 or z1 - .46, z1 - .010, up=.0052, name='blade', n=40, shape=lambda a, b, p: np.array([a * np.interp(b, [-1, 1], [.027, .014]), p[1]])); a.data.materials.append(m); o, G, sd = patch(S, -1, -.018, .018, z1 - .036, z1 + .004, up=.0100, name='knot', shape=lambda a, b, p: np.array([a * np.interp(b, [-1, 1], [.0135, .0215]), p[1]])); o.data.materials.append(m); return [(a, None), (o, None)]
    return T
def shirt_(F, s, plain=False):
    fab, m = mat_of(s); short = s['sleeves'] == 'short'; rel = s['fit'] == 'relaxed'; c = s['collar']; arm = ARM[s['sleeves']] or .4
    g = top(F, sleeve=arm, hem=Zs(F)['hip'] - (.02 if short else .01), cuff=(.42 if rel else .37) if short else .25, ease=EASE[s['fit']] + .02, nf=.055 if c != 'v' else .15, neckw=.072, head=.02, drop=.045, vneck=c == 'v', flare=.004)
    def P(a, g):
        if s.get('contrast'): contrast(a, g, rgb(s['ax']))
        armhole(a, g); i = g.info; z1 = i['NF'][1]
        for x in (.017, -.017): a.crease(-1, [[x, z1], [x, i['hem'] - .01]], .0025, .22); a.stitch(-1, [[x * .7, z1], [x * .7, i['hem'] - .01]])
        yoke_back(a, g); stitch_edges(a, g, ['o:hem'], .014); stitch_edges(a, g, ['o:cuff'], .022 if short else .004); embroider(a, g, s)
        if s.get('template') == 'guayabera':
            for q in (.055, .070, .085, .100): [a.crease(-1, [[k * q, i['SH'][1] - .02], [k * q, i['hem'] + .02]], .0022, .26) for k in (1, -1)]
        if not short:
            for sd in (-1, 1):
                for q in (1, -1):
                    pts = g.P[[k for k in g.where('o:cuff') if g.side[k] in (sd, 0)]]; pts = pts[pts[:, 0] * q > 0]
                    if len(pts) > 3: pts = pts[np.argsort(pts[:, 1])]; O = offset(pts, .062); O = O if abs(O.mean(0)[0]) < abs(pts.mean(0)[0]) else offset(pts, -.062); a.crease(sd, O, .003, .3); a.stitch(sd, O)
    def T(S, g, V):
        i = g.info; z1 = i['NF'][1]; pr = MATS['pearl']() if lum(s['hex']) > .25 or s.get('tile') else MATS['dark'](); t = collar(s, g, V, S)
        for z in np.arange(z1 - .050, i['hem'] + .05, -.086): t.append((button(S, -1, 0, z, .0056, pr), 'pearl'))
        if s['pockets']: 
            for q in ((1, -1) if s.get('template') == 'guayabera' else (1,)): t.append((patch(S, -1, *(sorted((q * .060, q * .150))), z1 - .245, z1 - .130, up=.0020, name='pocket', shape=lambda a, b, p: np.array([p[0], p[1] - (.012 * (1 - abs(a)) if b < -.9 else 0)])), 'cloth'))
        return t
    return Piece(g, fab, m, P, T, opts=dict(thick=.0011))
def tee_(F, s):
    fab, m = mat_of(s); c = s['collar']; arm = ARM[s['sleeves']]
    if not arm:
        p = tank(F, s['hex']); p.mat = dict(m, rib=0); p.fab = 'jersey'; return p
    g = top(F, sleeve=arm, hem=Zs(F)['hip'] + .01, cuff=.38 if s['fit'] == 'relaxed' else .35, ease=EASE[s['fit']] - .03, nf=.075 if c != 'v' else .14, neckw=.076, vneck=c == 'v')
    def P(a, g):
        if s.get('contrast'): contrast(a, g, rgb(s['ax']))
        armhole(a, g); [stitch_edges(a, g, ['o:hem', 'o:cuff'], d) for d in (.022, .017)]; i = g.info
        if s['embroidery'] != 'none':
            col = rgb(s['ax']); cx = np.array([0, i['chz'] + .015])
            for R_, w in ((.074, .005), (.064, .0024)): th = np.linspace(0, 2 * np.pi, 90); a.thread(-1, cx + np.stack([np.cos(th), np.sin(th)], 1) * R_, w, col)
            for off in (0, np.pi / 4): th = np.linspace(0, 2 * np.pi, 5) + off; a.thread(-1, cx + np.stack([np.cos(th), np.sin(th)], 1) * .054, .004, col)
            for k in range(8): th = k * np.pi / 4 + np.pi / 8; a.dot(-1, *(cx + np.array([np.cos(th), np.sin(th)]) * .036), .0040, col)
            a.dot(-1, *cx, .012, col)
        if c == 'polo': z = i['NF'][1]; [a.crease(-1, [[x, z], [x, z - .15]], .0025, .25) for x in (.016, -.016)]; a.crease(-1, [[-.016, z - .15], [.016, z - .15]], .0025, .25)
    def T(S, g, V):
        if c == 'polo': z = g.info['NF'][1]; return collar(s, g, V, S) + [(button(S, -1, 0, z - q, .0054, MATS['pearl']()), 'pearl') for q in (.03, .075, .12)]
        return [(rib_collar(g, V, .017, lean=.75), 'rib')]
    return Piece(g, 'jersey' if s['fabric'] == 'jersey' else fab, m, P, T, rib=dict(where=lambda g: np.zeros(len(g.P), bool)))
def hoodie_(F, s):
    p = hoodie(F, s['hex']); _, m = mat_of(s, 'fleece'); p.mat = m
    if s['collar'] != 'hood' or not s['pockets']:
        g = p.g
        def P(a, g): armhole(a, g); embroider_tee(a, g, s)
        p.paint = P; p.trims = lambda S, g, V: ([(hood(g, V, S), 'cloth')] if s['collar'] == 'hood' else [(rib_collar(g, V, .022, .0035, lean=.6), 'rib')])
    return p
def embroider_tee(a, g, s):
    if s['embroidery'] == 'none': return
    col = rgb(s['ax']); cx = np.array([0, g.info['chz'] + .02])
    for R_, w in ((.060, .0045), (.051, .0024)): th = np.linspace(0, 2 * np.pi, 90); a.thread(-1, cx + np.stack([np.cos(th), np.sin(th)], 1) * R_, w, col)
    for off in (0, np.pi / 4): th = np.linspace(0, 2 * np.pi, 5) + off; a.thread(-1, cx + np.stack([np.cos(th), np.sin(th)], 1) * .043, .0036, col)
    a.dot(-1, *cx, .010, col)
def bomber_(F, s):
    fab, m = mat_of(s); den = s['fabric'] == 'denim'; p = bomber(F, s['hex'], gap=.050); p.mat = dict(m); p.fab = fab if fab != 'cotton' else 'nylon'
    if not den: dk = '#%02x%02x%02x' % tuple(int(c * 255 * .62) for c in rgb(s['hex'])); p.rib = dict(where=p.rib['where'], mat=dict(col=dk if not s.get('tile') else s['ax'], rough=.9, sheen=.4))
    if not den:
        if s.get('contrast'):
            b0 = p.paint
            def Pc(a, g): contrast(a, g, rgb(s['ax'])); b0(a, g)
            p.paint = Pc
        return p
    p.rib = None; tan = (.80, .56, .28, .95)
    def P(a, g):
        armhole(a, g); i = g.info; z = i['A'][1] + .035
        for q in (1, -1):
            a.crease(-1, np.array([[.02, z], [.21, z + .008]]) * [q, 1], .004, .3); a.stitch(-1, np.array([[.02, z - .006], [.21, z + .002]]) * [q, 1], tan, w=.0016)
            for x0, x1 in ((.055, .070), (.135, .118)): L = np.array([[x0, z], [x1, i['hem'] + .06]]) * [q, 1]; a.crease(-1, L, .0035, .28); a.stitch(-1, offset(L, .005), tan, w=.0016)
        for sd in (-1, 1): a.crease(sd, [[-.33, i['hem'] + .052], [.33, i['hem'] + .052]], .004, .3); a.stitch(sd, [[-.33, i['hem'] + .046], [.33, i['hem'] + .046]], tan, w=.0016); a.stitch(sd, [[-.33, i['hem'] + .008], [.33, i['hem'] + .008]], tan, w=.0016)
        yoke_back(a, g); stitch_edges(a, g, ['o:front'], .030, col=tan, sides=(-1,)); stitch_edges(a, g, ['o:cuff'], .05, col=tan)
    def T(S, g, V):
        i = g.info; z = i['A'][1] + .035; br = principled('copper', Base_Color=srgb('#B0733F'), Roughness=.3, Metallic=1.)[0]; t = [(shirt_collar(g, V, S, .024, .050, .070), 'cloth')]
        for q in (1, -1): t.append((patch(S, -1, *(sorted((q * .070, q * .165))), z - .055, z - .002, up=.003, name='flap', shape=lambda a, b, p: np.array([p[0], p[1] - (.014 * (1 - abs(a)) if b < -.9 else 0)])), 'cloth')); t.append((button(S, -1, q * .1175, z - .050, .0075, br, holes=False), None))
        for k in range(6): t.append((button(S, -1, .064, i['NF'][1] - .035 - k * .082, .0080, br, holes=False), None))
        return t
    p.paint, p.trims = P, T; p.opts = dict(thick=.0022, coat=.05, off=.012); return p
def kimono(F, s):
    fab, m = mat_of(s); hem = Zs(F)[s['length']] - (.03 if s['length'] == 'ankle' else 0); waz = F.hipz + .165; belted = s['belt']
    if not belted: p = haori(F, s['hex'], gap=.045); p.mat = dict(m); p.fab = fab; return p
    g = top(F, sleeve=.93, wide=.36, hem=hem, ease=.17, nf=.235, nb=.012, neckw=.078, vneck=True, flare=.0, drop=.05, hemw=F.girth(F.hipz) + .16, rise=.010); cinch(g, waz, .05, .40); ax_ = s['ax']
    def P(a, g):
        i = g.info; e = curve([[0, i['NF'][1]], [-.060, waz], [-.105, (waz + hem) / 2], [-.125, hem - .02]]); a.crease(-1, e, .007, .40); a.crease(-1, offset(e, -.045), .003, .2)
        for sd in (-1, 1):
            for q in (1, -1): a.crease(sd, np.array([[F.S[0] + .045, F.S[2] + .03], [F.S[0] + .02, F.S[2] - .20]]) * [q, 1])
        a.crease(1, [[0, i['zn'] - .02], [0, hem]], .003); stitch_edges(a, g, ['o:hem'], .02)
    def T(S, g, V):
        i = g.info; t = []; N, NS = i['NF'], i['NS']; lm = cloth('under', **dict(FABRIC['cotton'][1], col='#F4F1EA'))
        for q in (1, -1): e = np.array([N + (NS - N) * k for k in np.linspace(-.02, 1, 40)]) * [q, 1]; t.append((edge_band(S, -1, e, w=-.044 if q > 0 else .044, up=.0042 if q < 0 else .0058), 'cloth'))
        t.append((rib_collar(g, V, .026, .0050, lean=-.05, name='kcol', down=.02), 'cloth')); ob = cloth('obi', **dict(FABRIC['brocade'][1], col=ax_)); t += belt(g, V, waz, .150 if s['fabric'] == 'silk' else .095, ob, x=.21, up=.006); t += belt(g, V, waz, .012, cloth('cord', **dict(FABRIC['silk'][1], col=lighter(ax_, .35) if lum(ax_) < .7 else '#B3261E')), x=.24, up=.013); return t
    return Piece(g, fab if fab != 'silk' else 'crepe', m, P, T, opts=dict(thick=.0016, coat=.04, off=.010, hands=True, shrink=[('belt', .014, .20)]))
def legs(F, s, tucked=True):
    fab, m = mat_of(s); short = s['length'] in ('knee', 'hip'); den = s['fabric'] == 'denim'; tan = (.80, .56, .28, .95)
    if s['garment'] == 'joggers':
        p = joggers(F, s['hex']); p.mat = m
        if short: p.g = trousers(F, leg=.58, hem=F.knee[2] + .075, ease=.15, waist=.05, thigh=.16); p.rib = dict(where=lambda g: near(g, 'o:waist', .042)); p.opts = dict(thick=.0025, grip=.10); b = p.paint; p.paint = lambda a, g: (b(a, g), stitch_edges(a, g, ['o:hem'], .028))
        return p
    if s['collar'] == 'pleated' or s['fit'] == 'relaxed': p = wideleg(F, s['hex']); p.mat = dict(m)
    else: p = chinos(F, s['hex']); p.mat = dict(m); p.fab = fab
    if short: p.g = trousers(F, leg=.56, hem=F.knee[2] + .06, ease=.11, waist=.02, thigh=.13)
    if den:
        p.g = trousers(F, leg=.38, hem=.05, ease=.065, waist=.02, thigh=.075); b = p.paint
        def P(a, g):
            b(a, g); i = g.info; wz = i['wz']; w = i['gw'] / 4
            for sd in (-1, 1): a.stitch(sd, [[-w, wz - .040], [w, wz - .040]], tan, w=.0015)
            for q in (1, -1): a.crease(-1, curve(np.array([[w - .055, wz - .038], [w - .045, wz - .085], [w + .012, wz - .105]]) * [q, 1]), .005, .35); a.stitch(-1, offset(curve(np.array([[w - .055, wz - .038], [w - .045, wz - .085], [w + .012, wz - .105]]) * [q, 1]), .006 * q), tan, w=.0015)
            for r in (.036, .030): a.stitch(-1, curve([[r, wz - .04], [r, wz - .13], [.004, wz - .19]]), tan, w=.0015)
            stitch_edges(a, g, ['o:hem'], .018, col=tan)
        p.paint = P
    return p
def skirt_(F, s):
    fab, m = mat_of(s); L = Zs(F)[s['length']]; ax_ = rgb(s['ax'])
    if s['collar'] == 'tie': WR.GOLD = ax_; p = iro(F, s['hex']); p.mat = dict(m); p.fab = fab; return p
    kilt = s['pattern'] == 'check' or s['fit'] == 'relaxed' or s['collar'] == 'pleated'; plt = s['collar'] == 'pleated'; g = skirt(F, hem=L + (.03 if kilt else .0), hemw=(1.75 if kilt else F.girth(F.hipz) + .015), ease=.10 if kilt else .035, waist=.0, rise=.0)
    def P(a, g):
        i = g.info; wz = i['wz']; w = i['gw'] / 4; hw = np.abs(g.P[:, 0]).max()
        for sd in (-1, 1): a.crease(sd, [[-w - .02, wz - .036], [w + .02, wz - .036]], .003, .2)
        if plt:
            for sd in (-1, 1): a.pleats(sd, (w * 1.02, wz - .036), (hw * .995, L), np.linspace(-1, 1, 19))
        elif kilt:
            for sd in (-1, 1):
                for k in np.linspace(-1, 1, 25): 
                    if sd < 0 and abs(k) < .42: continue
                    a.crease(sd, [[k * w * 1.02, wz - .05], [k * hw * .98, L]], .006, .45)
            for q in (1, -1): a.crease(-1, [[q * .42 * w, wz - .04], [q * .42 * hw, L]], .008, .45)
        else: 
            for q in (1, -1): a.crease(-1, [[q * .062, wz - .04], [q * .070, wz - .14]], .003, .2)
            a.crease(1, [[0, wz], [0, L]], .004, .25)
        stitch_edges(a, g, ['o:hem'], .03)
    def T(S, g, V):
        i = g.info; t = []
        if s['belt']: t += belt(g, V, i['wz'] - .020, .036, principled('leather', Base_Color=srgb('#2A1A12'), Roughness=.35, Coat_Weight=.3)[0], buckle=MATS['steel']())
        if kilt: pn = i['wz'] - .20; hw = .13; t.append((tube([[p[0][0] + n[0][0] * .004, p[0][1] + n[0][1] * .004, p[0][2] + d] for d in (-.03, .03) for p, n in [S.at(-1, [[-.085, L + .16]])]], .0022, 'pin'), 'steel'))
        return t
    return Piece(g, fab, m, P, T, hang='waist', opts=dict(thick=.0022, grip=.06))
# ───────── borders woven in many colours (Ethiopia): laid flat in the cloth, not raised
TIB = ['#8E1F2B', '#1F6B4E', '#1B2A4A']
def chain_(a, sd, P, h, step, c1, c2, c0):
    P = resample(np.array(P, float), step); t = np.gradient(P, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9; n = np.stack([-t[:, 1], t[:, 0]], 1); k = h / 2
    for i, (p, u, v) in enumerate(zip(P[1:-1], t[1:-1], n[1:-1])):
        q = lambda x, y: p + u * x + v * y
        a.fill(sd, [q(-step * .46, 0), q(0, k), q(step * .46, 0), q(0, -k)], c1 if i % 2 else c2, .05); a.fill(sd, [q(-step * .2, 0), q(0, k * .44), q(step * .2, 0), q(0, -k * .44)], c0, .07)
def tibeb(a, g, s):
    c0, C = rgb(s['ax']), [rgb(x) for x in TIB]; i = g.info
    for sd in (-1, 1):
        E = np.array([p for p in g.P[[k for k in g.where('o:hem') if g.side[k] in (sd, 0)]]]); E = E[np.argsort(E[:, 0])]; up = lambda d: offset(resample(E, .01), d)
        sg = 1 if up(.02).mean(0)[1] > E.mean(0)[1] else -1
        for d, w, c in ((.014, .009, C[0]), (.027, .007, c0), (.088, .007, c0), (.101, .009, C[1]), (.115, .004, C[2])): a.band(sd, up(d * sg), w, c)
        chain_(a, sd, up(.0575 * sg), .050, .024, C[0], C[1], c0)
        L = neck_line(g, sd)
        for d, w, c in ((.010, .008, c0), (.021, .008, C[0]), (.031, .004, C[1])): a.band(sd, offset(L, -d), w, c)
        Q = g.P[[k for k in g.where('o:cuff') if g.side[k] in (sd, 0)]]
        for q in (1, -1):
            R = Q[Q[:, 0] * q > 0]
            if len(R) < 3: continue
            R = R[np.argsort(R[:, 1])]; inn = 1 if abs(offset(R, .02).mean(0)[0]) < abs(R.mean(0)[0]) else -1
            for d, w, c in ((.010, .007, C[0]), (.020, .005, c0), (.060, .005, c0), (.071, .008, C[1])): a.band(sd, offset(R, d * inn), w, c)
            chain_(a, sd, offset(R, .040 * inn), .030, .021, C[0], C[1], c0)
    z1, z0 = i['NF'][1] - .036, i['hem'] + .125
    for x, w, c in ((.030, .006, c0), (.040, .006, C[0]), (.049, .003, C[1])): [a.band(-1, [[x * q, z1 + .004], [x * q, z0]], w, c) for q in (1, -1)]
    chain_(a, -1, [[0, z1], [0, z0]], .044, .030, C[0], C[1], c0)
def corset(a, g, z0, z1, waz):
    """boned channels, and a waist that dips to a point"""
    for sd in (-1, 1):
        for q in (1, -1):
            for x0, xw, x1 in ((.026, .015, .010), (.074, .054, .054), (.120, .092, .100)):
                L = curve(np.array([[x0, z1 - x0 * .15], [xw, waz], [x1, z0 + x1 * .45]]) * [q, 1])
                for o in (-.0045, .0045): a.crease(sd, offset(L, o), .0028, .20)
                a.stitch(sd, offset(L, .0068)); a.stitch(sd, offset(L, -.0068))
        a.crease(sd, curve(np.array([[-.24, waz - .035], [-.10, z0 + .055], [0, z0], [.10, z0 + .055], [.24, waz - .035]])), .0045, .34)
    for k, z in enumerate(np.arange(waz - .03, z1 - .02, .024)): [a.thread(1, [[-.018 * q, z], [.018 * q, z + .022]], .0042, (.86, .84, .78)) for q in (1, -1)]
def contrast(a, g, col):
    i = g.info; SH, A = i['SH'], i['A']; far = SH + np.array(i['ax']) * 1.4
    for sd in (-1, 1):
        for q in (1, -1):
            P = bez([SH[0] + .012, SH[1] + .004], [SH[0] - .028, (SH[1] + A[1]) / 2 - .01], [A[0] - .001, A[1] - .004], 30); a.fill(sd, np.concatenate([P, [[far[0] + .3, far[1] - .6], [far[0] + .3, SH[1] + .4], [SH[0] + .012, SH[1] + .4]]]) * [q, 1], col)
# ───────── new garments
def twopiece(F, s):
    """a blouse and the skirt under it: loose buba and wrapped iro, or a fitted kaba and a slit skirt"""
    fab, m = mat_of(s); loose = s['fit'] == 'relaxed'; c = s['collar']; arm = ARM[s['sleeves']]; waz = F.hipz + .20; L = s['length']; hem = {'knee': F.knee[2], 'midi': F.knee[2] - .18, 'full': .05}.get(L, .13); sp = dict(vneck=c == 'v') if c != 'square' else dict(neckpts=square_neck)
    if loose:
        g = top(F, sleeve=max(arm, .4) * .95, wide=.205, hem=F.hipz - .055, ease=.24, nf=.115 if c != 'v' else .19, neckw=.098, drop=.05, flare=.014, layer=1, **sp); sk = iro(F, s['hex']); sk.g = skirt(F, hem=hem, hemw=1.24, ease=.05, waist=.0, rise=.0); op = dict(thick=.0014, coat=.03, off=.010, hands=True)
    else:
        w = .19 if s['puff'] else None; g = top(F, sleeve=.36 if s['puff'] else arm, hem=F.hipz - .045, ease=.045, nf={'v': .16, 'square': .11}.get(c, .085), neckw=.096 if c == 'square' else .086, side_curve=.050, hemw=1.72, arc=False, cuff=.29 if arm < .5 else .24, layer=1, drop=.035, **({'wide': w} if w else {}), **sp); cinch(g, waz, .02); op = dict(thick=.0015, coat=.02, off=.008, shrink=[('belt', .014, .16)] + ([('o:cuff', .03, .42)] if s['puff'] else []))
        sk = Piece(skirt(F, hem=hem, hemw=F.girth(F.hipz) * .93, ease=.03, waist=.0, rise=.0), fab, m, None, None, hang='waist', opts=dict(thick=.0016, grip=.06))
    sk.fab = fab; sk.mat = dict(m); gold = rgb(s['ax'])
    def Ps(a, g):
        i = g.info
        if loose: e = curve([[.07, i['wz']], [.11, (i['wz'] + .5) / 2 + .1], [.135, i['hem'] - .02]]); a.crease(-1, e, .009, .5); a.stitch(-1, offset(e, .010))
        else:
            a.crease(1, [[0, i['wz']], [0, i['hem'] + .30]], .004, .25)
            for w_, v in ((.022, .10), (.012, .18)): a.fill(1, [[-w_ * .1, i['hem'] + .30], [w_ * .5, i['hem']], [-w_ * .5, i['hem']]], (.02, .02, .02), -.3)
            for q in (1, -1): a.crease(-1, [[q * .070, i['wz'] - .16], [q * .076, i['wz'] - .30]], .0028, .15)
        stitch_edges(a, g, ['o:hem'], .022)
    sk.paint = Ps; sk.trims = None
    def P(a, g):
        i = g.info; armhole(a, g)
        if loose: a.stitch(-1, offset(neck_line(g), -.012)); a.stitch(1, offset(neck_line(g, 1), -.012))
        else:
            for sd in (-1, 1):
                a.crease(sd, [[-.26, waz], [.26, waz]], .004, .30)
                for q in (1, -1): a.crease(sd, curve(np.array([[.078, i['A'][1] - .02], [.060, waz]]) * [q, 1]), .003, .18); [a.crease(sd, np.array([[k * .10, waz - .012], [k * .20, i['hem'] + .01]]) * [q, 1], .003, -.16) for k in (.25, .7, 1.15)]
        stitch_edges(a, g, ['o:hem', 'o:cuff'], .016); embroider(a, g, s)
    def T(S, g, V): return [(rib_collar(g, V, .006, .0022, lean=.3, name='facing'), 'cloth')]
    return Piece(g, fab, m, P, T, opts=op), sk
def smock_(F, s):
    """fugu: heavy hand-woven strips, flared from the chest by gores, wide short sleeves"""
    fab, m = mat_of(s); long_ = s['sleeves'] == 'long'; arm = {'short': .44, 'three-quarter': .66, 'long': .96}[s['sleeves']]; hem = F.hipz - .165 if s['length'] == 'hip' else F.knee[2] + .01; z_ = F.S[2] - .20
    g = top(F, sleeve=arm, wide=.225 if not long_ else .17, hem=hem, hemw=3.5, arc=True, ease=.24, nf=.085 if s['collar'] != 'v' else .16, neckw=.086, drop=.055, vneck=s['collar'] == 'v'); col = rgb(s['ax'])
    def P(a, g):
        i = g.info; armhole(a, g); hw = np.abs(g.P[:, 0]).max(); hb = i['H'][0]; z1 = i['NF'][1]
        for sd in (-1, 1):
            for q in (1, -1):
                for k in (.14, .40, .66, .92): a.crease(sd, curve(np.array([[k * i['A'][0], min(i['SH'][1] - .03, z1 - .10 if k < .3 and sd < 0 else 9)], [k * i['A'][0] * 1.02, i['A'][1] - .02], [k * hb, hem + .02]]) * [q, 1]), .0045, .30)
        if s['collar'] != 'v': a.crease(-1, [[0, z1], [0, z1 - .135]], .006, .5)
        if s['embroidery'] != 'none':
            for sd in (-1, 1):
                L = neck_line(g, sd)
                for d, w in ((.010, .0075), (.026, .0035), (.040, .0035), (.056, .0070)): a.thread(sd, offset(L, -d), w, col)
                R = resample(offset(L, -.074), .026)
                for p, n_ in zip(R[1:-1], np.gradient(R, axis=0)[1:-1]): t = n_ / np.linalg.norm(n_); o = np.array([t[1], -t[0]]) * (1 if sd else 1); a.thread(sd, [p - t * .010, p + o * .026, p + t * .010], .0036, col)
            if s['collar'] != 'v':
                for q in (.011, -.011): a.thread(-1, [[q, z1 - .01], [q, z1 - .140]], .0052, col)
                a.thread(-1, [[-.011, z1 - .140], [0, z1 - .165], [.011, z1 - .140]], .0052, col)
        stitch_edges(a, g, ['o:hem', 'o:cuff'], .018)
    def T(S, g, V): return [(rib_collar(g, V, .008, .003, lean=.25, name='facing'), 'cloth')]
    return Piece(g, fab, m, P, T, opts=dict(thick=.0024, hands=True, off=.010))
def jumpsuit_(F, s):
    """a bodice and wide trousers in one, joined under a belt"""
    fab, m = mat_of(s); short = s['length'] in ('knee', 'hip'); hem = {'knee': F.knee[2] + .05, 'hip': F.knee[2] + .14, 'midi': F.knee[2] - .18, 'ankle': .10}.get(s['length'], .025); b = dress(F, dict(s, garment='dress', length='hip', fit='fitted', belt=False, embroidery='none', buttons=s['collar'] == 'classic')); waz = F.hipz + .20
    t = Piece(trousers(F, leg=.72 if not short else .70, hem=hem, ease=.10, waist=-.005, rise=.055, thigh=.20), fab, m, None, None, hang='waist', opts=dict(thick=.0014, grip=.07)); wz = t.g.info['wz']
    def P(a, g):
        i = g.info; w = i['gw'] / 4
        for sd in (-1, 1): a.crease(sd, [[-w, wz - .004], [w, wz - .004]], .004, .3); a.crease(sd, [[0, wz], [0, i['cz'] + .01]], .003, .22)
        for q in (1, -1): a.crease(-1, np.array([[w - .040, wz - .030], [w + .014, wz - .20]]) * [q, 1], .0045, .36); [a.crease(-1, np.array([[x, wz - .006], [x + .012, wz - .17]]) * [q, 1], .0036, .26) for x in (.060, .092)]
        stitch_edges(a, g, ['o:hem'], .028)
    def T(S, g, V):
        if not s['belt']: return []
        return belt(g, V, wz - .022, .044, cloth('belt', **dict(FABRIC['cotton'][1], col=s['ax'])), buckle=principled('bk', Base_Color=srgb(lighter(s['ax'], .25)), Roughness=.3, Metallic=.8)[0])
    t.paint, t.trims = P, T; return b, t
def coat_(F, s):
    """double-breasted: the right front laps over the left, two columns of buttons, wide lapels, a belt in its own cloth"""
    fab, m = mat_of(s); hem = {'hip': F.hipz - .20, 'midi': F.knee[2] - .20, 'ankle': .24, 'full': .24}.get(s['length'], F.knee[2] - .015); bz = F.hipz + .285; zn0 = F.V[(abs(F.V[:, 0] - .076) < .012) & F.tor][:, 2].max() + .004 + .013 * 3; belted = s['belt']; waz = F.hipz + .205
    g = top(F, sleeve=1.02, hem=hem, cuff=.33, ease=.27, nf=zn0 - bz, neckw=.076, vneck=True, open_=True, layer=3, head=.05, drop=.045, side_curve=.030 if belted else .014, hemw=F.girth(F.hipz) + (.44 if belted else .36), h=.013); lap_ = -.088
    if belted: cinch(g, waz, .025)
    def P(a, g):
        armhole(a, g); i = g.info
        for q in (1, -1): a.crease(-1, curve(np.array([[.112, i['A'][1] - .02], [.098, waz], [.125, hem + .05]]) * [q, 1]), .003, .18)
        a.crease(1, [[0, i['NB'][1]], [0, hem + .32]], .003, .22); a.crease(1, [[0, hem + .32], [.006, hem]], .007, .5); stitch_edges(a, g, ['o:hem'], .034); stitch_edges(a, g, ['o:cuff'], .045)
        if s['fabric'] == 'cotton': a.crease(1, curve(np.array([[-i['A'][0], i['A'][1] + .035], [0, i['A'][1] + .010], [i['A'][0], i['A'][1] + .035]])), .005, .4)
    def T(S, g, V):
        i = g.info; t = []; N, NS = np.array([0, bz]), i['NS']; horn = MATS['horn'](); lm = cloth('lap', **m); K = 36; shawl = s['collar'] == 'shawl'
        # the overlapping front, from the break of the lapel to the hem
        zz = np.linspace(bz + .004, hem + .004, 90); pts = np.array([[x, z] for z in zz for x in np.linspace(.004, lap_ * np.interp(z, [hem, bz - .05, bz + .004], [1, 1, .62]), 9)]); p, n = S.at(-1, pts); up = np.tile(np.interp(np.linspace(0, 1, 9), [0, .15, 1], [.0010, .0048, .0040]), 90); o = mesh_obj('overlap', p + n * up[:, None], grid_faces(90, 9), uv=pts); o.data.uv_layers[0].name = 'UVm'; so = o.modifiers.new('so', 'SOLIDIFY'); so.thickness = .0030; so.offset = 0; sub(o, 1); o.data.materials.append(lm); t.append((o, None))
        for q in (1, -1):
            rows = []
            for a_ in np.linspace(0, 1, K):
                e = N + (NS - N) * a_; dn = np.array([(NS - N)[1], -(NS - N)[0]]); dn /= np.linalg.norm(dn); w = .104 * np.sin(np.pi * min(1, a_ * 1.05) * .55) ** .70 * (.92 if shawl else (1.10 if a_ < .72 else .50)) * (1 if a_ < .9 or not shawl else 1 - (a_ - .9) * 4); rows.append([e + dn * w * b for b in np.linspace(0, 1, 7)])
            G = np.array(rows).reshape(-1, 2) * [q, 1]; p, n = S.at(-1, G); lift = np.tile(np.interp(np.linspace(0, 1, 7), [0, .25, .8, 1], [.0095, .0110, .0080, .0062]), K); o = mesh_obj('lapel', p + n * lift[:, None], grid_faces(K, 7), uv=G + 5); o.data.uv_layers[0].name = 'UVm'; so = o.modifiers.new('so', 'SOLIDIFY'); so.thickness = .0030; so.offset = 0; sub(o, 1); o.data.materials.append(lm); t.append((o, None))
        L, fl, sd = neckline(g, V, 100); u = np.linspace(0, 1, len(L)); e = np.minimum(u, 1 - u) * 2; O = frame_out(L); k = e > .56; Lk, Ok, ek = L[k], O[k], e[k]; f = np.clip((ek - .56) / .10, .35, 1); rw = []
        for up, ou in ((-.006, .002), (.018, .003), (.034, .005), (.038, .013), (.026, .026), (.000, .040), (-.026, .050)): rw.append(Lk + np.array([0, 0, 1.]) * (up * f)[:, None] + Ok * (ou * f)[:, None])
        A = np.stack(rw, 1); o = mesh_obj('jcol', A.reshape(-1, 3), grid_faces(len(Lk), 7), uv=np.array([[i_ * .006, j * .012] for i_ in range(len(Lk)) for j in range(7)])); o.data.uv_layers[0].name = 'UVm'; so = o.modifiers.new('so', 'SOLIDIFY'); so.thickness = .0026; sub(o, 1); o.data.materials.append(lm); t.append((o, None))
        for z in (bz - .055, waz - .095, waz - .215): 
            for x in (-.058, .058):
                bt = button(S, -1, x, z, .0125, horn); o_ = bt[0] if isinstance(bt, tuple) else bt; p_, n_ = S.at(-1, [[x, z]]); o_.location = tuple(np.array(o_.location) + (n_[0] * .0062 if x < 0 else 0)); t.append((bt, None))
        if s['pockets']:
            for q in (1, -1): t.append((patch(S, -1, *sorted((q * .118, q * .160)), waz - .30, waz - .135, up=.0040, name='welt', shape=lambda a_, b_, p_, q=q: np.array([p_[0] + q * (-.022 * b_), p_[1]])), 'cloth'))
        if belted:
            t += belt(g, V, waz, .046, lm, x=.30, up=.007, buckle=horn)
        return t
    return Piece(g, fab if fab != 'silk' else 'wool', dict(m, crumple=m.get('crumple', .2) * .7), P, T, opts=dict(thick=.0032, coat=.06, off=.018, **(dict(shrink=[('belt', .018, .14)]) if belted else {})))
def aodai_(F, s):
    """a close tunic with raglan sleeves and a stand collar, open down both sides from the waist, over wide silk trousers"""
    fab, m = mat_of(s); hem = {'midi': F.knee[2] - .16, 'full': .06}.get(s['length'], .15); waz = F.hipz + .20; vent = waz - .045; c = s['collar']; gh = (F.girth(F.hipz) + .05) / 4
    g = top(F, sleeve=ARM[s['sleeves']], hem=hem, hemw=gh * 4 * 1.03, ease=.045, nf=.045 if c == 'mandarin' else .075, neckw=.064 if c == 'mandarin' else .080, side_curve=.036, cuff=.215, vent=vent, via=[(gh, F.hipz), (gh * 1.0, F.hipz - .20)], layer=1); col = rgb(s['ax'])
    def P(a, g):
        i = g.info; NS, A = i['NS'], i['A']
        for sd in (-1, 1):
            for q in (1, -1): L = curve(np.array([[NS[0] - .012, (i['NF'] if sd < 0 else i['NB'])[1] + (.022 if sd < 0 else .004)], [(NS[0] + A[0]) / 2 + .004, (NS[1] + A[1]) / 2 - .012], A]) * [q, 1]); a.crease(sd, L, .0036, .30); a.stitch(sd, offset(L, .004))
        for sd in (-1, 1):
            for q in (1, -1): a.crease(sd, curve(np.array([[.078, A[1] - .02], [.060, waz], [.084, F.hipz - .02]]) * [q, 1]), .0028, .14)
        stitch_edges(a, g, ['o:hem', 'o:cuff'], .012); embroider(a, g, s)
        for q in (1, -1):
            for sd in (-1, 1): a.stitch(sd, np.array([[gh - .012, vent - .06], [gh - .010, F.hipz - .20], [gh * 1.03 - .012, hem + .01]]) * [q, 1])
    def T(S, g, V):
        t = collar(s, g, V, S) if c == 'mandarin' else [(rib_collar(g, V, .004, .002, lean=.3, name='facing'), 'cloth')]; i = g.info; L = curve(np.array([[-(i['NS'][0] - .012), i['NF'][1] + .022], [-((i['NS'][0] + i['A'][0]) / 2 + .004), (i['NS'][1] + i['A'][1]) / 2 - .012], [-i['A'][0], i['A'][1]]]))
        for k in (.10, .38, .66, .92): p = L[int(k * (len(L) - 1))]; t.append((button(S, -1, p[0], p[1], .0046, MATS['pearl'](), holes=False), 'pearl'))
        return t
    w = wideleg(F, s['ax']); w.g = trousers(F, leg=.62, hem=.022, ease=.10, waist=.01, rise=.03, thigh=.15); w.mat = dict(FABRIC['silk'][1], col=s['ax'] if lum(s['ax']) < .8 else '#E9E3D6'); w.fab = 'silk'
    return Piece(g, fab if fab != 'silk' else 'crepe', m, P, T, opts=dict(thick=.0013, off=.006)), w
def coord(F, s, short=False):
    """the trousers of a matching set, in the cloth of the top"""
    fab, m = mat_of(s)
    if s['garment'] in ('hoodie', 'tee') and s['fabric'] == 'jersey': p = legs(F, plain(garment='joggers', hex=s['hex'], ax=s['ax'], length='ankle', collar='drawstring', pockets=True)); return p
    p = legs(F, plain(garment='trousers', fabric=s['fabric'], hex=s['hex'], ax=s['ax'], length='ankle', collar='waistband', pockets=True, fit='relaxed' if s['fit'] == 'relaxed' else 'regular')); p.mat = dict(m); p.fab = fab; return p
# ───────── what goes with what, and who wears it
B = dict(garment='tee', fabric='jersey', color='white', hex='#F4F3EF', accent='gold', ax='#D4AF37', length='hip', sleeves='short', collar='round', fit='regular', embroidery='none', density=2, buttons=False, pockets=False, puff=False, belt=False, pattern='plain')
def plain(**k): return {**B, **k}
def wear(s):
    """-> sex, [(name, Piece)] from the inside out, crop"""
    sex = 'female' if s['form'] == 'woman' else 'male'; F = Fig(sex); G = s['garment']; h = s['hex']
    dark = lum(h) < .30; full = 'full'
    mt = bool(s.get('matching'))
    if G == 'twopiece': m_, k_ = twopiece(F, s); return sex, F, [('legs', k_), ('main', m_)], full
    if G == 'smock': return sex, F, [('legs', trousers_for(F, '#1E2126' if not dark else '#D8CBB0')), ('main', smock_(F, s))], full
    if G == 'jumpsuit': b_, t_ = jumpsuit_(F, s); return sex, F, [('tuck', b_), ('main', t_)], full
    if G == 'aodai': m_, w_ = aodai_(F, s); return sex, F, [('legs', w_), ('main', m_)], full
    if G == 'coat':
        kn = tee_(F, plain(hex='#E7E1D5', sleeves='long', collar='round')); ks = kn.trims; kn.trims = lambda S, g, V: [(rib_collar(g, V, .055, .004, lean=.12, name='roll'), 'rib')]; kn.rib = dict(where=kn.rib['where'], mat=dict(col='#E0D9CB', rough=.92, sheen=.4)); return sex, F, [('legs', trousers_for(F, '#1E2126' if not dark else '#5A5C60', 'wool')), ('shirt', kn), ('main', coat_(F, s))], full
    if G == 'kaftan' and s['pattern'] == 'lion': return sex, F, [('legs', trousers_for(F, '#17181C', 'wool')), ('main', kaftan(F, s))], full
    if G == 'kaftan' and s['length'] == 'hip' and s['pattern'] in ('adire',): return sex, F, [('legs', coord(F, dict(s, fit='relaxed'))), ('main', kaftan(F, s))], full
    if mt and G in ('shirt', 'tee', 'hoodie', 'bomber'): p_ = {'shirt': shirt_, 'tee': tee_, 'hoodie': hoodie_, 'bomber': bomber_}[G](F, s); return sex, F, [('legs', coord(F, s))] + ([('shirt', tee_(F, plain()))] if G == 'bomber' else []) + [('main', p_)], full
    if G == 'kaftan':
        t = trousers_for(F, h if s['length'] in ('hip', 'knee', 'midi') and s['pattern'] == 'plain' else ('#23262B' if s['length'] == 'hip' and not dark else '#EFEADF' if not dark else h)); return sex, F, [('legs', t), ('main', kaftan(F, s))], full
    if G == 'agbada': k = kaftan(F, plain(garment='kaftan', fabric='cotton', hex=h, ax=s['ax'], length='knee', sleeves='long', collar='mandarin', embroidery='neck', density=1)); return sex, F, [('legs', trousers_for(F, h)), ('shirt', k), ('main', robe_of(F, s))], full
    if G == 'boubou': return sex, F, [('main', robe_of(F, s))], full
    if G == 'dress': return sex, F, [('main', dress(F, s))], full
    if G == 'suit':
        sh = shirt_(F, plain(garment='shirt', fabric='cotton', hex='#F5F5F2', sleeves='long', collar='neat')); b = sh.trims; tt = tie(s['ax'] if s['collar'] != 'shawl' else '#0B0B0D', s['collar'] == 'shawl', F.hipz + .175); sh.trims = lambda S, g, V: b(S, g, V) + tt(S, g, V); t = legs(F, dict(s, garment='trousers', length='ankle', collar='waistband', pockets=True, fit='regular')); return sex, F, [('legs', t), ('shirt', sh), ('main', jacket(F, s))], full
    if G == 'shirt': return sex, F, [('legs', trousers_for(F, '#C9B48A' if dark or s['pattern'] != 'plain' else '#2B3040', 'cotton')), ('main', shirt_(F, s))], 'top'
    if G == 'tee': return sex, F, [('legs', legs(F, plain(garment='trousers', fabric='denim' if not s['pattern'] == 'ankara' else 'cotton', hex='#2C3A55' if s['pattern'] == 'plain' else '#E9E3D3', length='ankle', collar='waistband', pockets=True))), ('main', tee_(F, s))], 'top'
    if G == 'hoodie': return sex, F, [('legs', legs(F, plain(garment='joggers', hex='#23262B' if not s['pattern'] == 'plain' or not dark else '#8A8F98', length='ankle', collar='drawstring', pockets=True))), ('main', hoodie_(F, s))], 'top'
    if G == 'bomber': return sex, F, [('legs', trousers_for(F, '#23262B' if s['fabric'] != 'denim' else '#C9B48A')), ('shirt', tee_(F, plain())), ('main', bomber_(F, s))], 'top'
    if G == 'kimono':
        if s['belt']: return sex, F, [('main', kimono(F, s))], full
        return sex, F, [('tuck', tank(F, '#F1EFE9')), ('legs', wideleg(F, '#2B2E35')), ('main', kimono(F, s))], full
    top_ = tank(F, '#F1EFE9' if dark or s['pattern'] != 'plain' else '#23262B') if sex == 'female' else tee_(F, plain(hex='#F4F3EF' if dark or s['pattern'] != 'plain' else '#2A2D33'))
    if G in ('joggers', 'trousers'): return sex, F, [('tuck', top_), ('main', legs(F, s))], 'bottom'
    if G == 'skirt': return sex, F, [('tuck', top_), ('main', skirt_(F, s))], 'bottom'
    raise ValueError(G)
def trousers_for(F, col, fabric='cotton'): p = chinos(F, col, leg=.37); p.trims = None; p.mat = dict(FABRIC[fabric][1], col=col); p.fab = FABRIC[fabric][0]; return p
CAST = {'male': ['tobi', 'kofi', 'sami'], 'female': ['amara', 'zuri', 'ife', 'mei']}
