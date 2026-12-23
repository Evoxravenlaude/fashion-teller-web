"""Engraves the side walk and writes assets/media/foot/<look>.webp (8 steps side by side) and the WALK list in craft.js.  python3 foot_pack.py <site>"""
import sys, os, re, numpy as np, cv2, engrave
site = sys.argv[1]; D = site + '/assets/media/foot/'; os.makedirs(D, exist_ok=True); L = []
for k in ('owambe', 'market', 'indigo', 'studio', 'weekend', 'off-duty'):
    fs = [f'out/side/{k}-{i:02d}.png' for i in (1, 3, 5, 7, 9, 11, 13, 15)]
    if not all(os.path.exists(f) for f in fs): continue
    F = [engrave.one(f, 280) for f in fs]; al = np.max([f[..., 3] for f in F], 0); xs = np.where(al.max(0) > 8)[0]; ys = np.where(al.max(1) > 8)[0]; x0, x1 = max(0, xs[0] - 2), min(al.shape[1], xs[-1] + 3); y1 = min(al.shape[0], ys[-1] + 2); y0 = max(0, ys[0] - 2); F = [f[y0:y1, x0:x1] for f in F]; S = np.concatenate(F, 1); cv2.imwrite(D + k + '.webp', S, [cv2.IMWRITE_WEBP_QUALITY, 62]); L.append([k, int(x1 - x0), int(y1 - y0)]); print(k, S.shape, os.path.getsize(D + k + '.webp'))
p = site + '/assets/js/craft.js'; s = open(p).read(); s = re.sub(r'/\*walk\*/.*?/\*walk\*/', '/*walk*/' + str(L) + '/*walk*/', s, count=1); open(p, 'w').write(s)
