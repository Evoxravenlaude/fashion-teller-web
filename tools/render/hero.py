"""hero.py <id> <turn deg> <lo> <hi> <aspect> <h> <spp> <out>   a close picture of somebody wearing a design, cut out"""
import sys, math
from photo import *
i, turn, lo_, hi_, asp, h, spp, out = sys.argv[1], *map(float, sys.argv[2:6]), int(sys.argv[6]), int(sys.argv[7]), sys.argv[8]
S = scene_(i, h, spp, math.radians(turn)); S.render.resolution_x = int(h * asp) // 2 * 2; F = Fig('female' if SP[i]['form'] == 'woman' else 'male')
top_ = F.V[:, 2].max(); lo, hi = F.hipz + lo_, top_ + hi_; mid = (lo + hi) / 2; D = 5.6; b = np.load(PS + i + '.npz')['body']; cx = float(b[:, 0].min() + b[:, 0].max()) / 2; hx = float(b[b[:, 2] > b[:, 2].max() - .1][:, 0].mean())
cam((hx * .6, -D, mid + .02), (hx * .6, 0, mid), 36 * D / (hi - lo)); c = bpy.context.scene.camera.data; c.sensor_fit = 'VERTICAL'; c.sensor_height = 36
area((2.6, -1.6, 2.6), (0, 0, 1.4), 1.0, 170, (1, .86, .62)); area((-1.6, 2.4, 2.6), (0, 0, 1.5), .8, 260, (1, .93, .82))
S.render.filepath = out; t = time.time(); bpy.ops.render.render(write_still=True); print('hero', i, round(time.time() - t), 's', flush=True)
