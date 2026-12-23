"""Pattern cutting: flat front and back panels in metres (x across, z up), sewn at the seams (shared points), open at neck, cuffs, hem and front."""
import numpy as np
from scipy.spatial import Delaunay, cKDTree
from scipy.interpolate import splprep, splev, PchipInterpolator
from shapely.geometry import Polygon, Point, LineString
from shapely import contains_xy, prepare
def curve(pts, n=40):
    p = np.array(pts, float)
    if len(p) == 2: return np.linspace(p[0], p[1], n)
    k = min(3, len(p) - 1); tck, _ = splprep(p.T, s=0, k=k); return np.array(splev(np.linspace(0, 1, n), tck)).T
def bez(a, b, c, n=24): t = np.linspace(0, 1, n)[:, None]; a, b, c = map(np.array, (a, b, c)); return (1-t)**2 * a + 2*t*(1-t) * b + t*t * c
def resample(p, h):
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; n = max(1, int(round(d[-1] / h))); s = np.linspace(0, d[-1], n + 1); return np.stack([np.interp(s, d, p[:, 0]), np.interp(s, d, p[:, 1])], 1)
def flip(p): return (p * [-1, 1])[::-1]
SCALE = 1.0
class Panel:
    """edges: list of (tag, polyline) going round; tag starts 's:' for a seam (shared with the other panel), 'o:' open"""
    def __init__(s, edges, h):
        h = h * SCALE
        pts, tags = [], []
        for tag, pl in edges:
            q = resample(np.asarray(pl, float), h)
            for i, a in enumerate(q[:-1]): pts.append(a); tags.append({tag} if i else {tag, '^' + tag})
            last = q[-1]
        # corners belong to both edges
        n = len(pts); k = 0; tl = []
        for tag, pl in edges: m = max(1, int(round(np.hypot(*np.diff(np.asarray(pl), axis=0).T).sum() / h))); tl.append((tag, k, k + m)); k += m
        for tag, a, b in tl: tags[b % n].add(tag)
        B = np.array(pts); poly = Polygon(B).buffer(0); prepare(poly); x0, z0, x1, z1 = poly.bounds
        gy = h * np.sqrt(3) / 2; P = []
        for j, z in enumerate(np.arange(z0, z1, gy)):
            xs = np.arange(x0 - h, x1 + h, h) + (h / 2 if j % 2 else 0); P.append(np.stack([xs, np.full_like(xs, z)], 1))
        P = np.concatenate(P); P = P[contains_xy(poly, P[:, 0], P[:, 1])]; d, _ = cKDTree(B).query(P); P = P[d > h * .62]
        s.P = np.concatenate([B, P]); s.nb = n; s.tags = tags; T = Delaunay(s.P).simplices; c = s.P[T].mean(1); T = T[contains_xy(poly, c[:, 0], c[:, 1])]
        a, b, c = s.P[T[:, 0]], s.P[T[:, 1]], s.P[T[:, 2]]; ar = (b[:, 0]-a[:, 0])*(c[:, 1]-a[:, 1]) - (b[:, 1]-a[:, 1])*(c[:, 0]-a[:, 0]); T = T[np.abs(ar) > h * h * .02]; ar = ar[np.abs(ar) > h * h * .02]; T[ar < 0] = T[ar < 0][:, ::-1]; s.T = T
class Garment:
    """panels sewn together. P: rest (flat) xz; side: -1 front (towards -Y), +1 back; F: faces; uv: metres"""
    def __init__(s, panels, h, bulge=.02, name='g', lift=None):
        h = h * SCALE
        s.name = name; s.h = h; V, side, pid, F, uv, tag = [], [], [], [], [], []; reg = {}
        for k, (pn, sd) in enumerate(panels):
            m = {}
            for i, p in enumerate(pn.P):
                seams = {t for t in pn.tags[i] if t.startswith('s:')} if i < pn.nb else set(); key = None
                if seams:
                    key = (round(p[0], 5), round(p[1], 5))
                    if key in reg and any(t in reg[key][1] for t in seams): m[i] = reg[key][0]; tag[m[i]] |= pn.tags[i]; continue
                m[i] = len(V); V.append(p); side.append(sd if not seams else 0); pid.append(k); tag.append(set(pn.tags[i]) if i < pn.nb else set())
                if key: reg[key] = (m[i], seams)
            for t in pn.T: f = [m[j] for j in t]; F.append(f if sd < 0 else f[::-1]); uv.append([(pn.P[j][0], pn.P[j][1], sd) for j in (t if sd < 0 else t[::-1])])
        s.P = np.array(V); s.side = np.array(side); s.pid = np.array(pid); s.F = np.array(F); s.uvf = np.array(uv); s.tag = tag
        S = s.P[s.side == 0]; d = cKDTree(S).query(s.P)[0] if len(S) else np.full(len(s.P), .1); r = bulge
        off = np.where(d < r, np.sqrt(np.maximum(0, r*r - (r - d)**2)), r); s.V0 = np.stack([s.P[:, 0], s.side * off, s.P[:, 1]], 1)
        if lift is not None: s.V0[:, 1] += lift(s)
    def rest(s): return np.stack([s.P[:, 0], np.zeros(len(s.P)), s.P[:, 1]], 1)
    def where(s, t): return np.array([i for i, g in enumerate(s.tag) if t in g], int)
