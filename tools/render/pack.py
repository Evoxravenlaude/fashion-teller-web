"""Turn the rendered frames into what the site loads: assets/media/rail/*.webp and assets/js/rail-meta.js.   python3 pack.py <site root>"""
import sys, os, glob, json, hashlib
import numpy as np
from PIL import Image
O = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'out/'); ROOT = sys.argv[1]; D = ROOT + '/assets/media/rail/'; os.makedirs(D, exist_ok=True); PPM = 620; N, NT, NW = 16, 20, 16
Q = dict(quality=84, method=6, alpha_quality=92)
def box(ims, pad=4):
    b = None
    for im in ims:
        a = np.asarray(im.split()[3]) > 8; y, x = np.where(a.any(1))[0], np.where(a.any(0))[0]; q = (x[0], y[0], x[-1] + 1, y[-1] + 1); b = q if b is None else (min(b[0], q[0]), min(b[1], q[1]), max(b[2], q[2]), max(b[3], q[3]))
    w, h = ims[0].size; return max(0, b[0] - pad), max(0, b[1] - pad), min(w, b[2] + pad), min(h, b[3] + pad)
def sheet(ims, cols):
    w, h = ims[0].size; s = Image.new('RGBA', (w * cols, h * -(-len(ims) // cols)))
    for i, im in enumerate(ims): s.paste(im, (i % cols * w, i // cols * h))
    return s
def save(im, name): im.save(D + name + '.webp', **Q)
def frames(pat, n): return [Image.open(O + pat % i).convert('RGBA') for i in range(n) if os.path.exists(O + pat % i)]
P, L = {}, {}
for j in sorted(glob.glob(O + 'hang-*.json')):
    n = os.path.basename(j)[5:-5]; m = json.load(open(j)); f = frames(f'hang-{n}-%02d.png', N)
    if not f: continue
    bare, hg = (Image.open(O + f'hang-{n}-{k}.png').convert('RGBA') if os.path.exists(O + f'hang-{n}-{k}.png') else f[0] for k in ('bare', 'hanger')); W, H = f[0].size; b = box(f + [hg]); c = [im.crop(b) for im in f]; fb = box([bare.crop(b)], 0); save(c[0], n); save(bare.crop(b), n + '-bare'); save(hg.crop(b), n + '-hanger')
    P[n] = dict(w=b[2] - b[0], h=b[3] - b[1], hx=round(W / 2 - b[0], 1), hy=round(m['hook'] * PPM - b[1] + 3, 1), box=[int(v) for v in fb], n=len(f) if len(f) == N else 1)
    if len(f) == N: save(sheet(c, 4), n + '-turn')
for k in ('weekend', 'studio', 'owambe', 'market', 'off-duty', 'indigo'):
    f = frames(f'look-{k}-%02d.png', NT); g = frames(f'walk-{k}-%02d.png', NW)
    if not f: continue
    W, H = f[0].size; b = box(f)
    if len(g) == NW: s = H / g[0].size[1]; q = box(g); b = (min(b[0], int(q[0] * s)), min(b[1], int(q[1] * s)), max(b[2], int(q[2] * s) + 1), min(H, max(b[3], int(q[3] * s) + 1)))
    c = [im.crop(b) for im in f]; fb = box([c[0]], 0); save(c[0], 'look-' + k); L[k] = dict(w=b[2] - b[0], h=b[3] - b[1], cx=round(W / 2 - b[0], 1), box=[int(v) for v in fb], n=len(f) if len(f) == NT else 1, walk=NW if len(g) == NW else 0)
    if len(f) == NT: save(sheet(c, 5), 'look-' + k + '-turn')
    if len(g) == NW: save(sheet([im.resize((W, H), Image.LANCZOS).crop(b).resize((int((b[2] - b[0]) * .7), int((b[3] - b[1]) * .7)), Image.LANCZOS) for im in g], 4), 'look-' + k + '-walk')
B = json.load(open(O + 'bag.json')) if os.path.exists(O + 'bag.json') else None
for s in ('front', 'back'):
    if os.path.exists(O + f'bag-{s}.png'): a = np.asarray(Image.open(O + f'bag-{s}.png').convert('RGBA')).astype(np.float32); c = a[..., :3] / 255; c = np.clip(c * 1.10, 0, 1) if s == 'front' else np.clip(c * 1.06, 0, 1); a[..., :3] = c * 255; save(Image.fromarray(a.astype(np.uint8)), 'bag-' + s)
open(ROOT + '/assets/js/rail-meta.js', 'w').write('/* Written by tools/render/pack.py: sizes and anchor points of the pictures in assets/media/rail. Lengths in pixels of the pictures; ppm = pixels per metre. */\nwindow.FT_RAIL = ' + json.dumps(dict(v=hashlib.sha1(b''.join(open(f, 'rb').read() for f in sorted(glob.glob(D + '*.webp')))).hexdigest()[:8], ppm=PPM, pieces=P, looks=L, bag=B), separators=(',', ':'), default=int) + ';\n')
print(len(P), 'pieces,', len(L), 'looks,', round(sum(os.path.getsize(x) for x in glob.glob(D + '*')) / 1e6, 1), 'MB')
