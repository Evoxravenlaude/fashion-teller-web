"""The atlas: what is stitched, printed or embroidered on a garment, painted in the flat pattern's own coordinates (metres)."""
import cairocffi as cairo, numpy as np, math
from PIL import Image, ImageFilter
PX = 1100; X0, X1, Z0, Z1 = -1.05, 1.05, 0.0, 1.95; W, H = int((X1 - X0) * PX), int((Z1 - Z0) * PX)
rnd = np.random.RandomState(7)
class Atlas:
    """two sides, each with colour (rgba over the cloth) and height (0.5 = the cloth)"""
    def __init__(s): s.c = {}; s.h = {}; s.sc = {}; s.sh = {}
    def on(s, side):
        if side not in s.c:
            for d, sf, fill in ((s.c, s.sc, None), (s.h, s.sh, (.5, .5, .5))):
                S = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); C = cairo.Context(S); 
                if fill: C.set_source_rgb(*fill); C.paint()
                C.translate(0, H); C.scale(PX, -PX); C.translate(-X0, -Z0); C.set_line_cap(cairo.LINE_CAP_ROUND); C.set_line_join(cairo.LINE_JOIN_ROUND); d[side] = C; sf[side] = S
        return s.c[side], s.h[side]
    def path(s, C, P, close=False):
        C.move_to(*P[0]); [C.line_to(*p) for p in P[1:]]
        if close: C.close_path()
    def crease(s, side, P, w=.0035, d=.22, soft=True):
        """a seam: a valley with a slight ridge beside it"""
        _, h = s.on(side)
        for ww, v, a in ((w * 3.2, .56, .5), (w * 1.6, .5 - d * .5, .7), (w * .7, .5 - d, 1)): h.set_line_width(ww); h.set_source_rgba(v, v, v, a); s.path(h, P); h.stroke()
        c, _ = s.on(side); c.set_line_width(w * .7); c.set_source_rgba(0, 0, 0, .16); s.path(c, P); c.stroke()
    def stitch(s, side, P, col=(0, 0, 0, .28), w=.0011, L=.0032, gap=.0016, d=.16):
        c, h = s.on(side); c.set_dash([L, gap]); c.set_line_width(w); c.set_source_rgba(*col); s.path(c, P); c.stroke(); c.set_dash([])
        h.set_dash([gap, L]); h.set_line_width(w * 2.4); h.set_source_rgba(.5 - d, .5 - d, .5 - d, .8); s.path(h, P); h.stroke(); h.set_dash([])
    def ribs(s, side, poly, step=.0042, axis=0, d=.3):
        _, h = s.on(side); h.save(); s.path(h, poly, True); h.clip(); q = np.array(poly); a0, a1 = q[:, axis].min(), q[:, axis].max(); b0, b1 = q[:, 1 - axis].min(), q[:, 1 - axis].max()
        for v in np.arange(a0, a1, step):
            h.set_line_width(step * .42); h.set_source_rgba(.5 - d, .5 - d, .5 - d, 1); p = [(v, b0), (v, b1)] if axis == 0 else [(b0, v), (b1, v)]; s.path(h, p); h.stroke()
        h.restore()
    def thread(s, side, P, w, col, hi=.34, dens=.0007, slant=.35):
        """satin stitch along a path: many short threads laid across it"""
        c, h = s.on(side); P = np.array(P, float); d = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; n = max(2, int(d[-1] / dens)); u = np.linspace(0, d[-1], n); x = np.interp(u, d, P[:, 0]); z = np.interp(u, d, P[:, 1]); tx, tz = np.gradient(x), np.gradient(z); L = np.hypot(tx, tz) + 1e-9; tx, tz = tx / L, tz / L
        wd = w(u / d[-1]) if callable(w) else np.full(n, w)
        for i in range(n):
            a = wd[i] / 2; nx, nz = -tz[i] + slant * tx[i], tx[i] + slant * tz[i]; k = .82 + .3 * rnd.rand(); c.set_line_width(dens * 1.5); c.set_source_rgba(min(1, col[0] * k), min(1, col[1] * k), min(1, col[2] * k), 1); c.move_to(x[i] - nx * a, z[i] - nz * a); c.line_to(x[i] + nx * a, z[i] + nz * a); c.stroke()
        for q, v in ((1.15, .5 + hi * .35), (.85, .5 + hi * .7), (.5, .5 + hi)):
            h.set_line_width(max(.0012, float(np.mean(wd)) * q)); h.set_source_rgba(v, v, v, 1); s.path(h, np.stack([x, z], 1)); h.stroke()
        for i in range(0, n, 2):
            a = wd[i] / 2; nx, nz = -tz[i] + slant * tx[i], tx[i] + slant * tz[i]; h.set_line_width(dens * .8); h.set_source_rgba(.5, .5, .5, .35); h.move_to(x[i] - nx * a, z[i] - nz * a); h.line_to(x[i] + nx * a, z[i] + nz * a); h.stroke()
    def fill(s, side, poly, col, hi=0):
        c, h = s.on(side); c.set_source_rgba(*col[:3], 1); s.path(c, poly, True); c.fill()
        if hi: h.set_source_rgba(.5 + hi, .5 + hi, .5 + hi, 1); s.path(h, poly, True); h.fill()
    def band(s, side, P, w, col, hi=.05):
        c, h = s.on(side); c.set_line_width(w); c.set_source_rgba(*col[:3], 1); s.path(c, P); c.stroke(); h.set_line_width(w); h.set_source_rgba(.5 + hi, .5 + hi, .5 + hi, 1); s.path(h, P); h.stroke()
    def pleats(s, side, top, bot, xs, d=.46):
        """knife pleats: every fold rises to its edge and drops under the next one"""
        c, h = s.on(side); (x0, z0), (x1, z1) = top, bot
        for a, b in zip(xs[:-1], xs[1:]):
            q = [(a * x0, z0), (b * x0, z0), (b * x1, z1), (a * x1, z1)]; zm = (z0 + z1) / 2; xm = (x0 + x1) / 2
            for ctx, st in ((h, ((0, .5 + d, 1), (.80, .5 - d * .55, 1), (1, .5 - d, 1))), (c, ((0, 1, .07), (.10, 1, .0), (.62, 0, .0), (1, 0, .34)))):
                g = cairo.LinearGradient(a * xm, zm, b * xm, zm); [g.add_color_stop_rgba(p, v, v, v, al) for p, v, al in st]; ctx.set_source(g); s.path(ctx, q, True); ctx.fill()
    def dot(s, side, x, z, r, col, hi=.34):
        c, h = s.on(side)
        for a in np.linspace(0, np.pi * 2, max(10, int(r * 9000)), endpoint=False):
            k = .8 + .35 * rnd.rand(); c.set_line_width(r * .3); c.set_source_rgba(min(1, col[0] * k), min(1, col[1] * k), min(1, col[2] * k), 1); c.move_to(x, z); c.line_to(x + r * math.cos(a), z + r * math.sin(a)); c.stroke()
        for q, v in ((1, .5 + hi * .5), (.6, .5 + hi)): h.arc(x, z, r * q, 0, 7); h.set_source_rgb(v, v, v); h.fill()
    def save(s, base):
        out = {}
        for sd in s.c:
            for k, sf in (('c', s.sc), ('h', s.sh)):
                S = sf[sd]; S.flush(); a = np.frombuffer(S.get_data(), np.uint8).reshape(H, S.get_stride() // 4, 4)[:, :W].copy()
                if k == 'c':
                    al = a[..., 3:4].astype(float); rgb = np.where(al > 0, a[..., :3] * 255. / np.maximum(al, 1), 0)[..., ::-1]; im = Image.fromarray(np.concatenate([np.clip(rgb, 0, 255), al], 2).astype(np.uint8))
                else: im = Image.fromarray(a[..., 0]).filter(ImageFilter.GaussianBlur(.8))
                f = f'{base}-{"f" if sd < 0 else "b"}-{k}.png'; im.save(f, compress_level=1); out[(sd, k)] = f
        return out
def uv(x, z): return (x - X0) / (X1 - X0), (z - Z0) / (Z1 - Z0)
def offset(P, d):
    P = np.array(P, float); t = np.gradient(P, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9; return P + np.stack([-t[:, 1], t[:, 0]], 1) * d
def rgb(h): h = h.lstrip('#'); return tuple(int(h[i:i+2], 16) / 255 for i in (0, 2, 4))
