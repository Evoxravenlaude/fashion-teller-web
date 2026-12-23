"""make.py sim-look <id> | sim-hang <id> | look <id> <frames> <h> <spp> | hang <id> <frames> <ppm> <spp>"""
import sys, os, time, pickle, numpy as np
from drape import *
from wardrobe import *
import solve, person
O = HERE + 'out/'; os.makedirs(O + 'sim', exist_ok=True)
import cut
cut.SCALE = float(os.environ.get('FINE', '1'))
def figs(sex): return Fig(sex)
CAST = {'weekend': 'kofi', 'studio': 'amara', 'owambe': 'tobi', 'market': 'zuri', 'off-duty': 'sami', 'indigo': 'ife'}
WORN = {('weekend', 'classic-tee'): dict(sleeve=0), ('weekend', 'olive-bomber'): dict(gap=.055), ('studio', 'haori'): dict(gap=.075), ('owambe', 'senator'): dict(short=True)}
def piece(k, n, F): return PIECES[n][1](F, **WORN.get((k, n), {}))
HIDE = {('weekend', 'chinos'): 'classic-tee', ('off-duty', 'grey-joggers'): 'grey-hoodie', ('market', 'iro-wrapper'): 'classic-shirt', ('owambe', 'sokoto'): 'senator'}
def under(k, n, p, F):
    """points of a layer that always have the next one over them, by where they are in the pattern"""
    x, z = np.abs(p.g.P[:, 0]), p.g.P[:, 1]; fr = p.g.side < 0
    if (k, n) == ('weekend', 'classic-tee'): h = piece(k, 'olive-bomber', F).g.info; return (z > h['hem'] + .004) & np.where(fr, (x > .115) & (z < h['NS'][1] - .03), z < h['NS'][1] - .035)
    if (k, n) == ('owambe', 'senator'): h = piece(k, 'grand-agbada', F).g.info; return (z > h['hem'] + .20) & (z < (h['NF'][1] - .035)) & (x < 9) | (~fr & (z < h['NB'][1] - .04) & (z > h['hem'] + .2))
    if (k, n) == ('studio', 'tank'): h = piece(k, 'haori', F).g.info; w = piece(k, 'wide-leg', F).g.info; return (z < w['wz'] - .055) | (~fr & (z < h['NB'][1] - .06) & (z > h['hem'] + .05))     # tucked in, and the back is under the haori
    return np.zeros(len(x), bool)
def sim_look(k):
    sex, ids = LOOKS[k]; F = figs(sex); G = []; t = time.time()
    for n in ids: p = piece(k, n, F); p.g.name = n; G.append((p.g, p.fab, {**p.opts}))
    V, b, mov, wk, cov, mc, bc, bw = solve.dress(F, G, WALK(sex), CYCLE(sex)); np.savez_compressed(O + f'sim/look-{k}.npz', body=b, bcov=bc, **{n: v for n, v in zip(ids, V)}, **{'c-' + n: v for n, v in zip(ids, cov)}); np.savez_compressed(O + f'sim/walk-{k}.npz', body=np.array(wk, np.float32), bcov=bw, **{n: np.array(v, np.float32) for n, v in zip(ids, mov)}, **{'c-' + n: v for n, v in zip(ids, mc)}); print('sim', k, round(time.time() - t), 's', flush=True)
def sim_hang(n): F = figs(PIECES[n][0]); p = hung(n, F); t = time.time(); V = solve.hang(p); np.savez(O + f'sim/hang-{n}.npz', V=V); print('hang', n, round(time.time() - t), 's', V.min(0).round(2), V.max(0).round(2), flush=True)
def spin(obs, a, piv=(0, 0, 0)):
    e = bpy.data.objects.new('spin', None); e.location = piv; bpy.context.scene.collection.objects.link(e)
    for o in obs: o.parent = e; o.matrix_parent_inverse = e.matrix_world.inverted() if False else __import__('mathutils').Matrix.Translation([-x for x in piv])
    return e
def look_scene(k, h, spp, step=None):
    sex, ids = LOOKS[k]; F = figs(sex); d = np.load(O + f'sim/look-{k}.npz'); d = {a: d[a] for a in d.files}
    if step is not None:                                    # one moment of the walking cycle
        w = np.load(O + f'sim/walk-{k}.npz'); d = {a: w[a][step].astype(float) if w[a].dtype != bool else w[a][step] for a in w.files}
        ps = [piece(k, n, F) for n in ids]; v, c, bc = solve.tidy(F, [(p.g, p.fab, p.opts) for p in ps], d['body'], [d[n] for n in ids]); d['bcov'] = bc | np.load(O + f'sim/look-{k}.npz')['bcov']
        for n, a, b in zip(ids, v, c): d[n], d['c-' + n] = a, b
    W_ = int(h * .62) // 2 * 2; S = reset(W_, h, spp); obs = []; b = d['body']; hid = foot_faces(F, sex)
    if k in ('owambe', 'indigo') and not os.environ.get('SIDE'): d['bcov'] = d['bcov'] | (F.grp('hand', 'index', 'middle', 'ring', 'pinky', 'thumb', 'lowerarm') > .3)
    S.cycles_curves.shape = 'RIBBONS'; pe, b = person.build(CAST[k], F, b, d['bcov'] | hid, hairn=1. if step is None else .6); obs += pe; obs += shoes(F, b, sex)
    for n in ids:
        p = piece(k, n, F); ov = HIDE.get((k, n))
        if ov: p.cover = piece(k, ov, F).g.info['hem'] + .18        # what is under a top is left out, so it can never show through
        p.cov = d['c-' + n] | under(k, n, p, F); obs += p.build(d[n], n)
    top_ = b[:, 2].max() + dict(amara=.05, kofi=.015).get(CAST[k], .008); e = spin(obs, 0); studio(world=.24, key=300, fill=34, rim=130, z=1.0); cam((0, -8.2, 1.02), (0, 0, top_ / 2 - .005), 36 * 8.2 / (max(top_ + .10, 2.0) / 1.0) * 1.0); bpy.context.scene.camera.data.sensor_fit = 'VERTICAL'; bpy.context.scene.camera.data.sensor_height = 36; return S, e
def render(S, f): S.render.filepath = f; bpy.ops.render.render(write_still=True)
def look(k, frames, h, spp, only=None):
    S, e = look_scene(k, h, spp)
    for i in range(frames):
        if only is not None and i not in only: continue
        f = O + f'look-{k}-{i:02d}.png'; t = time.time()
        if only is None and os.path.exists(f): continue
        e.rotation_euler = (0, 0, 2 * math.pi * i / frames); render(S, f); print(k, i, round(time.time() - t), 's', flush=True)
HUNG = {'haori': dict(gap=.045)}
def hung(n, F): return PIECES[n][1](F, **HUNG.get(n, {}))
def walk(k, frames, h, spp, only=None):
    for i in range(frames):
        f = O + f'walk-{k}-{i:02d}.png'
        if (only is not None and i not in only) or (only is None and os.path.exists(f)): continue
        t = time.time(); S, e = look_scene(k, h, spp, int(round((i + 1) * 28 / frames)) - 1); t1 = time.time(); render(S, f); print('walk', k, i, round(t1 - t), round(time.time() - t1), 's', flush=True)
def hang_scene(n, ppm, spp, what='both'):
    F = figs(PIECES[n][0]); p = hung(n, F); V = np.load(O + f'sim/hang-{n}.npz')['V']; r = np.abs(V[:, :2]).max(0); R_ = max(np.hypot(V[:, 0], V[:, 1]).max(), .24) + .03; z0 = V[:, 2].min() - .03; S = reset(16, 16, spp); obs = p.build(V, n); hs, tz = hanger_mesh('top' if p.hang == 'top' else 'waist', p.g.info); z1 = tz + .012; w0 = np.zeros(len(hs[0].data.vertices) * 3); hs[0].data.vertices.foreach_get('co', w0)
    if p.hang == 'top': g = p.g; inside_cloth(hs, V, g.F, dict(sh=np.concatenate([g.where('s:sh'), g.where('s:shR')]), ex=g.info['SH'][0] if g.info['SH'][0] > .13 and n not in ('tank', 'evening-gown') else None))
    S.render.resolution_x = int(2 * R_ * ppm) // 2 * 2; S.render.resolution_y = int((z1 - z0) * ppm) // 2 * 2; e = spin(obs + hs, 0); zc = (z0 + z1) / 2; cam((0, -9, zc), (0, 0, zc), ortho=max(2 * R_, z1 - z0)); studio(world=.22, key=300, fill=26, rim=60, z=zc); hs[0]['w0'] = w0.tolist(); return S, e, obs, hs, dict(w=2 * R_, h=z1 - z0, hook=z1 - tz + .002)
def hangs(n, frames, ppm, spp, only=None):
    import json; S, e, obs, hs, m = hang_scene(n, ppm, spp); json.dump(m, open(O + f'hang-{n}.json', 'w'))
    for i in range(frames):
        if only is not None and i not in only: continue
        if only is None and os.path.exists(O + f'hang-{n}-{i:02d}.png'): continue
        t = time.time(); e.rotation_euler = (0, 0, 2 * math.pi * i / frames); render(S, O + f'hang-{n}-{i:02d}.png'); print(n, i, round(time.time() - t), 's', flush=True)
    if ('x' in only) if only is not None else not os.path.exists(O + f'hang-{n}-hanger.png'):
        e.rotation_euler = (0, 0, 0)
        for o in hs: o.hide_render = True
        render(S, O + f'hang-{n}-bare.png')
        for o in hs: o.hide_render = False
        for o in obs: o.hide_render = True
        hs[0].data.vertices.foreach_set('co', np.array(hs[0]['w0'][:])); hs[0].data.update()
        render(S, O + f'hang-{n}-hanger.png')
if __name__ == '__main__':
    c, a = sys.argv[1], sys.argv[2:]
    if c == 'sim-look': [sim_look(k) for k in a]
    if c == 'sim-hang': [sim_hang(k) for k in a]
    if c == 'look': look(a[0], int(a[1]), int(a[2]), int(a[3]), [x if x == 'x' else int(x) for x in a[4].split(',')] if len(a) > 4 else None)
    if c == 'hang': hangs(a[0], int(a[1]), int(a[2]), int(a[3]), [x if x == 'x' else int(x) for x in a[4].split(',')] if len(a) > 4 else None)
    if c == 'walk': walk(a[0], int(a[1]), int(a[2]), int(a[3]), [x if x == 'x' else int(x) for x in a[4].split(',')] if len(a) > 4 else None)
