"""photo.py sim <id>... | shoot <id> <h> <spp> [turn]     one picture of a design, worn"""
import os, sys, json, time, zlib
os.environ.setdefault('FINE', '1'); import cut; cut.SCALE = float(os.environ['FINE'])
from outfits import *
from scene import *
SP = json.load(open(HERE + 'out/specs.json')); OUT = HERE + 'out/photo/'; PS = HERE + 'out/psim/'
def STAND(sex, v=0):
    """at ease: the weight on one leg, the hip out over it, arms hanging a little away, fingers soft"""
    f = sex == 'female'; h = 1 if v % 2 == 0 else -1
    P = {'pelvis': [(Y, 3.0 if f else 1.6), (Z, -4)], 'spine_01': [(Y, -1.5 if f else -.8), (Z, 2)], 'spine_02': [(Y, -1.5 if f else -.8), (Z, 2)], 'spine_03': [(Y, -1.0), (Z, 1)], 'neck_01': [(Z, 1), (Y, 1)], 'head': [(Z, 1), (Y, 1.5 if f else .5), (X, 1)],
         'thigh_l': [(X, -1), (Y, 5.5 if f else 4)], 'calf_l': [(X, 2)], 'foot_l': [(X, 0), (Z, 3)], 'thigh_r': [(X, -9), (Y, -3.5 if f else -2.5), (Z, -5)], 'calf_r': [(X, 13)], 'foot_r': [(X, -4), (Z, -5)],
         'clavicle_l': [(Y, 4)], 'clavicle_r': [(Y, -4)], 'upperarm_l': [(Y, 35 if f else 34), (X, 5), (Z, 16)], 'lowerarm_l': [(Y, 6), (X, 13)], 'hand_l': [(X, 6), (Y, 3)], 'upperarm_r': [(Y, -34 if f else -33), (X, 1), (Z, -16)], 'lowerarm_r': [(Y, -6), (X, 9)], 'hand_r': [(X, 7), (Y, -3)]}
    for s, k in (('l', 1), ('r', -1)):
        for fi, a in (('index', 8), ('middle', 13), ('ring', 17), ('pinky', 21)):
            for j, d in (('01', 1.), ('02', 1.5), ('03', .8)): P[f'{fi}_{j}_{s}'] = [(Y, k * a * d)]
    from body import mirror
    return P if h > 0 else mirror(P)
def sandals(F, body, sex):
    """a flat leather sole and one broad strap: made round the foot at rest, carried by its own movement"""
    w = F.grp('foot', 'ball') > .4; V = F.V; lt = principled('strap', Base_Color=srgb('#4A2A18' if sex == 'male' else '#8A5A36'), Roughness=.46, Coat_Weight=.08)[0]; so_ = principled('sole', Base_Color=srgb('#2B1B12'), Roughness=.6)[0]; obs = []
    for sd in (1, -1):
        ids = np.where(w & (V[:, 0] * sd > 0))[0]; P, Q = V[ids], body[ids]; cp, cq = P.mean(0), Q.mean(0); U, _, Vt = np.linalg.svd((P - cp).T @ (Q - cq)); M = (Vt.T * [1, 1, np.sign(np.linalg.det(Vt.T @ U.T))]) @ U.T; go = lambda X: (X - cp) @ M.T + cq; low = P[P[:, 2] < .030]; y0, y1 = P[:, 1].max(), P[:, 1].min(); K = 40; ys = np.linspace(y0 + .004, y1 - .007, K); L, R_ = [], []
        for y in ys: q = low[np.abs(low[:, 1] - np.clip(y, y1 + .014, y0 - .012)) < .012]; L.append(q[:, 0].min() - .005); R_.append(q[:, 0].max() + .005)
        from scipy.ndimage import gaussian_filter1d; L, R_ = gaussian_filter1d(L, 2.2), gaussian_filter1d(R_, 2.2); t = np.linspace(0, 1, K); rd = np.sqrt(np.clip(1 - np.clip((t - .84) / .16, 0, 1) ** 2.2, .02, 1)) * np.sqrt(np.clip(1 - np.clip((.10 - t) / .10, 0, 1) ** 2.2, .05, 1)); c, hw = (L + R_) / 2, (R_ - L) / 2 * rd; out = np.r_[np.c_[c + hw, ys], np.c_[c - hw, ys][::-1]]; n = len(out)
        Vv = np.concatenate([np.c_[out, np.full(n, z)] for z in (.0015, -.011)]); f = [list(range(n)), list(range(2 * n - 1, n - 1, -1))] + [[i, i + n, (i + 1) % n + n, (i + 1) % n] for i in range(n)]; o = mesh_obj('sole', go(Vv), f, smooth=False); bv = o.modifiers.new('b', 'BEVEL'); bv.width = .0025; bv.segments = 2; bv.limit_method = 'ANGLE'; o.data.materials.append(so_); obs.append(o)
        rows = []; J = 26
        for y in np.linspace(y0 - .56 * (y0 - y1), y0 - .74 * (y0 - y1), 9):
            q = P[np.abs(P[:, 1] - y) < .012]; h = q[ConvexHull(q[:, [0, 2]]).vertices][:, [0, 2]]; ce = np.array([(h[:, 0].min() + h[:, 0].max()) / 2, .012]); a = np.linspace(-.18, np.pi + .18, J); d = np.stack([np.cos(a), np.sin(a)], 1); r = np.array([max(((h - ce) @ u).max(), .002) for u in d]); r = gaussian_filter1d(r, 1.2) + .0025; X2 = ce + d * r[:, None]; rows.append(np.c_[X2[:, 0], np.full(J, y), np.maximum(X2[:, 1], -.002)])
        A = np.array(rows).reshape(-1, 3); o = mesh_obj('strap', go(A), grid_faces(9, J)); q = o.modifiers.new('so', 'SOLIDIFY'); q.thickness = .0030; q.offset = 1; sub(o, 2); o.data.materials.append(lt); obs.append(o)
    return obs
def seed(i): return zlib.crc32(i.encode())
WHO = {'qipao': 'mei', 'silk-kimono': 'mei', 'yukata': 'zuri', 'haori': 'amara', 'guayabera': 'sami', 'thobe': 'sami', 'aloha-shirt': 'sami', 'kilt': 'mei', 'grand-agbada': 'kofi', 'senator': 'tobi', 'royal-kaftan': 'kofi', 'wine-agbada': 'tobi', 'evening-gown': 'amara', 'lace-bride': 'ife', 'kente-midi': 'zuri', 'adire-boubou': 'amara', 'flow-boubou': 'ife', 'ankara-flare': 'amara', 'shift-dress': 'zuri', 'd_feed8': 'ife', 'd_feed9': 'mei', 'd_feed11': 'zuri', 'sharp-suit': 'tobi', 'shawl-tux': 'kofi', 'd_feed18': 'sami', 'classic-shirt': 'kofi', 'band-shirt': 'sami', 'dashiki': 'kofi', 'pencil-skirt': 'ife', 'iro-wrapper': 'zuri', 'sarong': 'amara', 'isiagu': 'kofi', 'iro-buba': 'amara', 'kaba-slit': 'zuri', 'fugu': 'tobi', 'buba-sokoto': 'tobi', 'corset-gown': 'ife', 'ankara-jumpsuit': 'amara', 'aso-oke-bomber': 'kofi', 'djellaba': 'sami', 'kanzu': 'tobi', 'habesha-kemis': 'zuri', 'ao-dai': 'mei', 'anarkali': 'ife', 'trench': 'mei', 'overcoat': 'kofi', 'tracksuit': 'tobi', 'adire-coord': 'sami', 'power-suit': 'amara', 'slip-dress': 'zuri', 'shirt-dress': 'mei', 'pleated-midi': 'ife', 'varsity': 'tobi'}
def who(i, sex): return WHO.get(i) or CAST[sex][seed(i) % len(CAST[sex])]
def sim(i):
    t = time.time(); sex, F, ls, crop_ = wear(SP[i]); G = []
    for n, p in ls: p.g.name = n; G.append((p.g, p.fab, {**p.opts}))
    V, b, _, _, cov, _, bc, _ = solve.dress(F, G, STAND(sex, seed(i) >> 3)); np.savez_compressed(PS + i + '.npz', body=b, bcov=bc, **{n: v for (n, _), v in zip(ls, V)}, **{'c-' + n: c for (n, _), c in zip(ls, cov)}); print('sim', i, round(time.time() - t), 's', flush=True)
def hidden(ls, k, F):
    """what can be told from the pattern alone: the part of a layer that always has the next one over it"""
    n, p = ls[k]; x, z = np.abs(p.g.P[:, 0]), p.g.P[:, 1]; fr = p.g.side < 0; out = np.zeros(len(x), bool); up = dict(ls)
    if n == 'tuck': out |= z < up.get('legs', up['main']).g.info['wz'] - .055
    if n == 'shirt':
        m = up['main'].g.info
        if 'A' in m and 'TC' not in m:
            sh = (m['NS'][1] - m['NF'][1]) > .25                         # a jacket that shows the shirt in a V, or one worn open
            out |= (z > m['hem'] + .004) & np.where(fr, (z < m['NF'][1] - .012) | (x > (z - m['NF'][1]) * .20 + .030) & (z < m['NS'][1] - .05) if sh else (x > .088) & (z < m['NS'][1] - .03), z < m['NS'][1] - .035)
        else: out |= (z > m['hem'] + .20) & (z < m['NF'][1] - .035) | (~fr & (z < m['NB'][1] - .04) & (z > m['hem'] + .2))
    return out
def scene_(i, h, spp, turn=0, k=None):
    sex, F, ls, crop_ = wear(SP[i]); d = np.load(PS + i + '.npz'); w = who(i, sex); W_ = int(h * 2 / 3) // 2 * 2; S = reset(W_, h, spp, True); S.cycles_curves.shape = 'RIBBONS'; S.view_settings.view_transform = 'Khronos PBR Neutral'; S.view_settings.look = 'None'; S.view_settings.exposure = -.28; b = d['body']; fa = np.zeros(len(b), bool); san = SP[i]['garment'] in ('kaftan', 'agbada', 'boubou', 'kimono', 'dress', 'skirt', 'twopiece', 'smock', 'jumpsuit', 'aodai') or (SP[i]['length'] == 'knee' and SP[i]['garment'] != 'coat'); fa[foot_faces(F, sex)] = not san; bcov = d['bcov'] | fa
    if any(n == 'legs' for n, _ in ls): bcov = bcov | (F.tor & (b[:, 2] < F.hipz + .06) & (b[:, 2] > F.hipz - .20))
    if SP[i]['garment'] in ('agbada',): bcov = bcov | (F.grp('hand', 'index', 'middle', 'ring', 'pinky', 'thumb', 'lowerarm') > .3) & False
    obs, b2 = person.build(w, F, b, bcov); obs += (sandals if san else shoes)(F, b, sex); tops = [p.g.info['hem'] for n, p in ls if n in ('main', 'shirt') and not p.g.info.get('waist')]
    for q, (n, p) in enumerate(ls):
        if n == 'legs' and tops and ls[0][0] == 'legs': p.cover = min(min(tops) + .10, 9); p.cover = max(p.cover, .12)
        p.cov = d['c-' + n] | hidden(ls, q, F); obs += p.build(d[n], f'{i}-{n}')
    top_ = b[:, 2].max(); hair = {'amara': .07, 'kofi': .02}.get(w, .012); e = bpy.data.objects.new('spin', None); bpy.context.scene.collection.objects.link(e)
    for o in obs: o.parent = e
    e.rotation_euler = (0, 0, turn); studio(world=.30, key=0, fill=52, rim=80, z=1.0); area((-2.2, -3.0, 4.6), (0, 0, .9), 2.8, 560, (1, .975, .945)); fl = floor(); fl.location = (0, 0, -.013 if san else 0); cx = float(b[:, 0].min() + b[:, 0].max()) / 2
    lo, hi = {'full': (-.10, top_ + hair + .07), 'top': (F.hipz - .32, top_ + hair + .06), 'bottom': (-.10, top_ + hair + .07)}[crop_]; mid = (lo + hi) / 2; D = 7.4; cam((cx * .3, -D, mid + .16), (cx * .3, 0, mid), 36 * D / (hi - lo)); c = bpy.context.scene.camera.data; c.sensor_fit = 'VERTICAL'; c.sensor_height = 36; return S
def shoot(i, h, spp, turn=0, out=None):
    t = time.time(); S = scene_(i, h, spp, turn); S.render.filepath = out or OUT + i + ('-back' if turn else '') + '.png'; t1 = time.time(); bpy.ops.render.render(write_still=True); print('shot', i, round(t1 - t), round(time.time() - t1), 's', flush=True)
if __name__ == '__main__':
    c, a = sys.argv[1], sys.argv[2:]
    if c == 'sim':
        for i in a: sim(i)
    if c == 'shoot': shoot(a[0], int(a[1]), int(a[2]), math.pi if len(a) > 3 and a[3] == 'back' else 0, a[4] if len(a) > 4 else None)
