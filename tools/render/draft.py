"""Blocks: tops, trousers and skirts drafted to the mannequin's own measurements."""
import numpy as np
from scipy.spatial import ConvexHull
from body import *
from cut import *
def align(a, b):
    a = a / np.linalg.norm(a); b = b / np.linalg.norm(b); v = np.cross(a, b); c = a @ b; K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]]); return np.eye(3) + K + K @ K / (1 + c)
class Fig:
    """a mannequin with its cutting pose: straight arms a little out, legs a little apart, standing on z=0"""
    def __init__(s, sex, raise_=9):
        s.b = b = Body(sex); s.sex = sex; H = b.head; P = {}
        for d, k in (('l', 1), ('r', -1)):
            P['upperarm_' + d] = [(Y, -k * raise_)]
            u = H['lowerarm_' + d] - H['upperarm_' + d]; f = H['hand_' + d] - H['lowerarm_' + d]; tgt = u * [1, .15, 1]; P['lowerarm_' + d] = [align(f, tgt)]
        s.P0 = P; s.lift = 0; v = s.at(P); s.lift = -v[:, 2].min(); s.V = s.at(P); G = b.G
        jt = lambda n, B=None: (G[B or n] @ np.r_[H[n], 1])[:3] + [0, 0, s.lift]
        s.S, s.E, s.W = jt('upperarm_l'), jt('lowerarm_l'), jt('hand_l'); s.hipz = jt('thigh_l')[2]; s.knee = jt('calf_l'); s.ankle = jt('foot_l'); s.neck = jt('neck_01'); s.hipx = jt('thigh_l')[0]
        w = b.W[b.used]; O = b.order; s.grp = lambda *n: w[:, [i for i, o in enumerate(O) if any(o.startswith(q) for q in n)]].sum(1)
        s.tor = s.grp('pelvis', 'spine', 'neck', 'thigh', 'clavicle', 'Root') > .5; s.arm = s.grp('upperarm_l', 'lowerarm_l') > .5; s.leg = s.grp('thigh_l', 'calf_l') > .5
        s.F = b.Fr
    def at(s, P): v = s.b.pose(P); v = v.copy(); v[:, 2] += s.lift; return v
    def band(s, m, z, d=.012): q = s.V[m & (abs(s.V[:, 2] - z) < d)]; return q
    def girth(s, z, m=None):
        q = s.band(s.tor if m is None else m, z); h = ConvexHull(q[:, :2]); return h.area          # perimeter in 2D
    def width(s, z, m=None): q = s.band(s.tor if m is None else m, z); return q[:, 0].max()
    def armgirth(s, t):
        a, b = s.S, s.W; d = (b - a) / np.linalg.norm(b - a); q = s.V[s.arm]; u = (q - a) @ d / np.linalg.norm(b - a); r = q[abs(u - t) < .03]; r = r - np.outer((r - a) @ d, d) - a
        e1 = np.cross(d, [0, 1, 0]); e1 /= np.linalg.norm(e1); e2 = np.cross(d, e1); return ConvexHull(np.stack([r @ e1, r @ e2], 1)).area
def top(F, h=.013, ease=.10, hem=.70, hemw=None, sleeve=1.0, cuff=.27, head=.0, neckw=.075, nf=.085, nb=.02, drop=.03, flare=0, open_=False, overlap=.02, vneck=False, wide=None, side_curve=.0, square=False, rise=.004, vent=0, neckpts=None, layer=0, gap=0, arc=False, via=None):
    """hem: height of the hem above the floor. sleeve: 0..1 of the arm (0 none). ease: added to the chest girth. open_: opens down the front."""
    rise = rise + .013 * layer; S2 = np.array([F.S[0], F.S[2]]); W2 = np.array([F.W[0], F.W[2]]); ax = W2 - S2; L = np.hypot(*ax); ax /= L; up = np.array([-ax[1], ax[0]]) * (1 if ax[0] > 0 else -1); up = up if up[1] > 0 else -up
    chz = F.S[2] - .13; gc = F.girth(chz); ch = (gc + ease) / 4; waz = F.hipz + .20; hz = F.hipz + .0
    # trapezius height at the side of the neck
    q = F.V[(abs(F.V[:, 0] - neckw) < .012) & F.tor]; zn = q[:, 2].max() + rise; NS = np.array([neckw, zn]); NF = np.array([0, zn - nf]); NB = np.array([0, zn - nb])
    q = F.V[(abs(F.V[:, 0] - (F.S[0] + .0)) < .012) & (F.V[:, 2] > F.S[2])]; zs = q[:, 2].max() + rise; SH = np.array([F.S[0] + .005, zs])
    A = np.array([ch, chz - drop]); hw = hemw / 4 if hemw else (max(F.girth(hz), gc) + ease) / 4 + flare; H = np.array([hw, hem])
    if arc: wl = waz - hem; H = np.array([hw, waz - np.sqrt(max(wl * wl - (hw - ch * .78) ** 2, (wl * .5) ** 2)) + .008])       # a flared hem is cut as an arc, so it hangs level
    if sleeve > 0:
        T = sleeve; ga = lambda t: F.armgirth(np.clip(t, .12, .95)); wt = lambda t: np.interp(t, [0, .2, T], [0, (ga(.2) + .09 + head) / 2, cuff / 2]) if wide is None else np.interp(t, [0, .2, T], [0, wide * .9, wide])
        rt = lambda t: ga(t) / 4 * .86 + .004 + .006 * layer                          # the top edge follows the top of the arm
        tp = [S2 + ax * L * t + up * rt(t) for t in np.linspace(.16, T, 7)]
        cu = tp[-1]; cl = cu - up * wt(T); un = [cl]
        for t in np.linspace(T, .34, 6)[1:]: un.append(S2 + ax * L * t + up * (rt(t) - wt(t)))
        topedge = curve([NS, (NS + SH) / 2 + [0, .003], SH] + tp, 80); under = np.concatenate([curve(un, 40), bez(un[-1], A * .55 + un[-1] * .45 + [-.01, .02], A)[1:]]) if wide is None else np.concatenate([curve(un[:4], 30), bez(un[3], [A[0], un[3][1]], A)[1:]])
        edges_r = [('s:sh', topedge), ('o:cuff', np.array([cu, cl])), ('s:un', under)]
    else:
        SP = NS + (SH - NS) * (.82 if head == 0 else head); edges_r = [('s:sh', np.array([NS, SP])), ('o:arm', bez(SP, [SP[0] - .012, A[1] + .02], A))]
    side = curve([A, [np.interp(waz, [min(hem, waz - .01), A[1]], [hw, ch]) - side_curve, waz], *(via or []), H], 60 if not via else 100) if hem < waz - .06 else np.array([A, H])
    if vent:                                                    # open down the side from this height: two hems hang apart
        k = int(np.argmin(np.abs(side[:, 1] - vent))); edges_r += [('s:si', side[:k + 1]), ('o:vent', side[k:])]
    else: edges_r.append(('s:si', side))
    def outline(front, op):
        N = NF if front else NB; lo = [0, hem - (.0 if square else .006)]
        if op and gap: N = NF + [gap * .45, .018]; lo = [gap, lo[1]]
        nk = np.array(neckpts(N, NS), float) if (front and neckpts) else np.array([N, NS]) if (front and vneck) else bez(N, [neckw * .96, N[1] + (0 if front else -.002)], NS)
        hm = (np.stack([np.linspace(H[0], lo[0], 40), waz - np.sqrt(np.maximum((waz - hem) ** 2 - np.linspace(H[0] - ch * .9, 0, 40).clip(0) ** 2, 0))], 1) if arc else bez(H, [hw * .5, lo[1] - (0 if square else .004)], lo)) if not square else np.array([H, lo])
        R = [('o:neck', nk)] + edges_r + [('o:hem', hm)]
        if not op: return R + [('o:hem' if t == 'o:hem' else t if t[0] == 'o' else t + 'R', flip(p)) for t, p in R[::-1]]
        return R + [('o:front', np.array([lo, N]))]
    mk = []
    if open_:
        R = outline(True, True); L_ = [(t + 'R' if t[0] == 's' else t, flip(p)) for t, p in R[::-1]]; mk = [(Panel(R, h), -1), (Panel(L_, h), -1)]
    else: mk = [(Panel(outline(True, False), h), -1)]
    mk.append((Panel(outline(False, False), h), 1)); g = Garment(mk, h, bulge=.022); g.info = dict(NS=NS, NF=NF, NB=NB, SH=SH, A=A, H=H, hem=hem, zn=zn, chz=chz, **(dict(ax=ax) if sleeve > 0 else {})); return g
def trousers(F, h=.013, ease=.07, waist=.02, rise=.0, leg=.44, hem=.06, pleat=0, thigh=.10):
    """leg: hem girth. waist: ease at the waistband. hem: height above the floor"""
    wz = F.hipz + .135 + rise; hz = F.hipz - .02; q = F.V[F.tor & (np.abs(F.V[:, 0]) < .012)]; cz = q[:, 2].min() - .066; gw = F.girth(wz) + waist; gh = F.girth(hz) + ease; kn = F.knee; an = F.ankle
    legm = F.leg & (F.V[:, 0] > 0); gt = F.girth(cz - .05, legm) + thigh; cx = lambda z: np.interp(z, [an[2], kn[2], F.hipz], [an[0], kn[0], F.hipx]); gz = lambda z: np.interp(z, [hem, kn[2], cz - .05], [leg, (leg + gt) / 2 if leg > gt * .8 else F.girth(kn[2], legm) + thigh * .8 if False else (leg * .55 + gt * .45), gt])
    zs = np.linspace(cz - .03, hem, 14); out = [[cx(z) + gz(z) / 4, z] for z in zs]; inn = [[max(.004, cx(z) - gz(z) / 4), z] for z in zs]
    side = curve([[gw / 4, wz], [gh / 4 * .97, (wz + hz) / 2 + .02], [gh / 4, hz]] + out, 90); inner = np.concatenate([bez([0, cz], [.006, cz - .03], inn[0], 8), np.array(inn)[1:]])
    R = [('o:waist', np.array([[0, wz], [gw / 4, wz]])), ('s:out', side), ('o:hem', np.array([out[-1], inn[-1]])), ('s:in', inner[::-1])]
    L_ = [(t if t[0] == 'o' else t + 'R', flip(p)) for t, p in R[::-1]]; p = lambda: Panel(R + L_, h); g = Garment([(p(), -1), (p(), 1)], h, bulge=.02); g.info = dict(wz=wz, cz=cz, gw=gw, hem=hem, waist=True); return g
def skirt(F, h=.013, ease=.05, waist=.01, rise=0, hem=.5, hemw=1.0):
    wz = F.hipz + .15 + rise; hz = F.hipz - .02; gw = F.girth(wz) + waist; gh = F.girth(hz) + ease
    side = curve([[gw / 4, wz], [gh / 4 * .96, (wz + hz) / 2 + .02], [gh / 4, hz], [np.interp(.5, [0, 1], [gh / 4, hemw / 4]), (hz + hem) / 2], [hemw / 4, hem]], 80)
    R = [('o:waist', np.array([[0, wz], [gw / 4, wz]])), ('s:out', side), ('o:hem', np.array([[hemw / 4, hem], [0, hem]]))]; L_ = [(t if t[0] == 'o' else t + 'R', flip(p)) for t, p in R[::-1]]
    g = Garment([(Panel(R + L_, h), -1), (Panel(R + L_, h), 1)], h, bulge=.02); g.info = dict(wz=wz, gw=gw, hem=hem, waist=True); return g
if __name__ == '__main__':
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    fig, axs = plt.subplots(1, 4, figsize=(20, 9))
    for a, (sx, mk) in zip(axs, (('male', lambda F: top(F, sleeve=.42, hem=.80, cuff=.40)), ('male', lambda F: top(F, sleeve=1, hem=.42, ease=.22, cuff=.32)), ('male', trousers), ('female', lambda F: skirt(F)))):
        F = Fig(sx); g = mk(F); m = g.uvf[:, 0, 2] < 0; a.scatter(F.V[:, 0], F.V[:, 2], s=.3, c='#ccc'); a.triplot(g.P[:, 0], g.P[:, 1], g.F[m], lw=.3); a.set_aspect('equal'); a.set_title(f"{sx} {len(g.P)} verts {len(g.F)} faces")
    plt.savefig('out/draft.png', dpi=70)
