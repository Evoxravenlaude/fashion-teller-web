"""Scene helpers: a white fashion studio, the materials, the camera."""
import os; HERE_ = os.path.dirname(os.path.abspath(__file__)) + '/'
import bpy, numpy as np, math, os
from mathutils import Vector
os.makedirs(HERE_ + 'out', exist_ok=True)
def reset(w, h, spp=64, transparent=True):
    bpy.ops.wm.read_factory_settings(use_empty=True); S = bpy.context.scene; S.render.engine = 'CYCLES'; c = S.cycles; c.device = 'CPU'; c.samples = spp; c.use_adaptive_sampling = True; c.adaptive_threshold = .03; c.use_denoising = True; c.denoiser = 'OPENIMAGEDENOISE'
    c.max_bounces = 6; c.diffuse_bounces = 3; c.glossy_bounces = 2; c.transmission_bounces = 2; c.caustics_reflective = c.caustics_refractive = False
    S.render.resolution_x, S.render.resolution_y = w, h; S.render.film_transparent = transparent; S.render.image_settings.file_format = 'PNG'; S.render.image_settings.color_mode = 'RGBA'; S.render.threads_mode = 'AUTO'
    S.view_settings.view_transform = 'AgX'; S.view_settings.look = 'AgX - Medium High Contrast'; S.render.use_persistent_data = True
    return S
def mesh_obj(name, v, f, uv=None, smooth=True):
    m = bpy.data.meshes.new(name); m.from_pydata([tuple(p) for p in v], [], f); m.update()
    if smooth: m.polygons.foreach_set('use_smooth', [True] * len(m.polygons))
    if uv is not None:
        l = m.uv_layers.new(name='UVMap'); idx = np.zeros(len(m.loops), int); m.loops.foreach_get('vertex_index', idx); l.data.foreach_set('uv', np.asarray(uv)[idx].ravel())
    o = bpy.data.objects.new(name, m); bpy.context.scene.collection.objects.link(o); return o
def sub(o, n=1): m = o.modifiers.new('sub', 'SUBSURF'); m.levels = 0; m.render_levels = n; return m
def look(o, at): o.rotation_euler = (Vector(at) - o.location).to_track_quat('-Z', 'Y').to_euler()
def cam(loc, at, lens=85, ortho=None):
    c = bpy.data.cameras.new('cam'); c.lens = lens; c.sensor_width = 36
    if ortho: c.type = 'ORTHO'; c.ortho_scale = ortho
    o = bpy.data.objects.new('cam', c); o.location = loc; bpy.context.scene.collection.objects.link(o); look(o, at); bpy.context.scene.camera = o; return o
def area(loc, at, size, power, col=(1, 1, 1), size_y=None):
    l = bpy.data.lights.new('a', 'AREA'); l.energy = power; l.size = size; l.color = col
    if size_y: l.shape = 'RECTANGLE'; l.size_y = size_y
    o = bpy.data.objects.new('a', l); o.location = loc; bpy.context.scene.collection.objects.link(o); look(o, at); return o
def studio(world=.55, key=260, fill=70, rim=150, z=1.0):
    """a big soft key from the upper left, a weak fill, two rims, a pale room"""
    w = bpy.data.worlds.new('w'); bpy.context.scene.world = w; w.use_nodes = True; n = w.node_tree; bg = n.nodes['Background'] if 'Background' in n.nodes else n.nodes.new('ShaderNodeBackground')
    bg.inputs[0].default_value = (.93, .95, 1, 1); bg.inputs[1].default_value = world
    if 'World Output' in n.nodes: n.links.new(bg.outputs[0], n.nodes['World Output'].inputs[0])
    area((-2.6, -3.0, z + 2.0), (0, 0, z), 1.7, key, (1, .97, .93)); area((3.2, -2.6, z + .4), (0, 0, z), 2.4, fill, (.9, .95, 1)); area((2.4, 2.4, z + 1.4), (0, 0, z), 1.0, rim, size_y=2.2); area((-2.4, 2.6, z + .8), (0, 0, z), 1.0, rim * .7, size_y=2.2)
def floor():
    o = mesh_obj('floor', [(-6, -6, 0), (6, -6, 0), (6, 6, 0), (-6, 6, 0)], [[0, 1, 2, 3]]); o.is_shadow_catcher = True; return o
def principled(name, **k):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    for a, v in k.items(): b.inputs[a.replace('_', ' ')].default_value = v
    return m, b
def srgb(h): h = h.lstrip('#'); c = [int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]; return tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c) + (1,)
def mannequin(col='#C9BEB2'):
    """matte lacquer over fibreglass"""
    m, b = principled('mann', Base_Color=srgb(col), Roughness=.56, Coat_Weight=.10, Coat_Roughness=.38, Specular_IOR_Level=.36); b.inputs['Subsurface Weight'].default_value = .08; b.inputs['Subsurface Radius'].default_value = (.02, .012, .008); return m
from body import X, Y, Z
def WALK(sex):
    """mid stride, as on a runway: left leg forward, right arm forward"""
    f = sex == 'female'; a = 1
    P = {'pelvis': [(Z, -5), (Y, 2.5 if f else 1)], 'spine_01': [(Z, 3)], 'spine_02': [(Z, 4)], 'spine_03': [(Z, 3), (Y, -1.5 if f else -.6)], 'neck_01': [(Z, -3)], 'head': [(Z, -2), (X, 2)],
         'thigh_l': [(X, -17), (Y, 5 if f else 3)], 'calf_l': [(X, 5)], 'foot_l': [(X, 5)], 'thigh_r': [(X, 9), (Y, -5 if f else -3)], 'calf_r': [(X, 24)], 'foot_r': [(X, 16)], 'ball_r': [(X, -20)],
         'clavicle_l': [(Y, 4)], 'clavicle_r': [(Y, -4)], 'upperarm_l': [(Y, 34), (X, 13), (Z, 12)], 'lowerarm_l': [(Y, 5), (X, 14)], 'hand_l': [(X, 8), (Y, 3)], 'upperarm_r': [(Y, -34), (X, -5), (Z, -12)], 'lowerarm_r': [(Y, -4), (X, 8)], 'hand_r': [(X, 10), (Y, -3)]}
    for s, k in (('l', 1), ('r', -1)):
        for fi, q in (('index', 8), ('middle', 13), ('ring', 17), ('pinky', 21)):            # a hand at rest: each finger a little more curled than the one before
            for j, d in (('01', 1.), ('02', 1.5), ('03', .8)): P[f'{fi}_{j}_{s}'] = [(X, 0), (Y, k * q * d)]
    return P

def foot_faces(F, sex):
    w = F.grp('foot', 'ball'); z = F.V[:, 2]; return (w > .4) & (z < F.ankle[2] - (.030 if sex == 'male' else .045))
def shoes(F, body, sex):
    """loafers lofted round the foot: one hull per slice from heel to toe, on a flat sole, carried by the foot's own movement"""
    from scipy.spatial import ConvexHull
    w = F.grp('foot', 'ball') > .4; V = F.V; col = '#2B1A12' if sex == 'male' else '#1A1512'; mt, b = principled('leather', Base_Color=srgb(col), Roughness=.32, Coat_Weight=.35, Coat_Roughness=.22); so_, b2 = principled('sole', Base_Color=srgb('#0E0C0B'), Roughness=.6); obs = []
    for sd in (1, -1):
        ids = np.where(w & (V[:, 0] * sd > 0))[0]; P = V[ids]; y0, y1 = P[:, 1].max(), P[:, 1].min(); L = y0 - y1; K = 22; R = []; ny = 30; hc = F.ankle[2]
        for k in range(ny):
            t = k / (ny - 1); y = y0 + .006 - t * (L + .030); top_ = np.interp(t, [0, .10, .22, .34, .50, .72, .9, 1], [hc * .98, hc * .92, hc * .66, hc * .60, .070, .046, .034, .022]); q = P[(np.abs(P[:, 1] - np.clip(y, y1 + .012, y0 - .010)) < .011) & (P[:, 2] < max(top_, .03))]
            x0, x1 = q[:, 0].min(), q[:, 0].max(); cx = (x0 + x1) / 2; hw = (x1 - x0) / 2 + .006; rd = np.sqrt(np.clip(1 - max(0, (t - .80) / .20) ** 2.4, .03, 1)) * np.sqrt(np.clip(1 - max(0, (.10 - t) / .10) ** 2.2 * .8, .05, 1)); hw *= rd; h = min(top_, q[:, 2].max() + .006); h = h if t < .8 else h * (.55 + .45 * rd)
            if t > .72: cx += sd * -.004 * (t - .72) / .28
            ring = []
            for a_ in np.linspace(0, 2 * np.pi, K, endpoint=False): ca, sa = np.cos(a_), np.sin(a_); e = .62; x = cx + hw * np.sign(ca) * abs(ca) ** e; z = h / 2 + h / 2 * np.sign(sa) * abs(sa) ** (.8 if sa > 0 else .45); ring.append([x, y, z - .002])
            R.append(ring)
        S = np.array(R); from scipy.ndimage import gaussian_filter1d; S[1:-1] = gaussian_filter1d(S, 1.1, axis=0, mode='nearest')[1:-1]; n = len(S); X_ = S.reshape(-1, 3); Q = body[ids]; cp, cq = P.mean(0), Q.mean(0); U, _, Vt = np.linalg.svd((P - cp).T @ (Q - cq)); M = (Vt.T * [1, 1, np.sign(np.linalg.det(Vt.T @ U.T))]) @ U.T
        # the ball of the foot bends: use the toes' own movement past it
        W2 = F.grp('ball')[ids] > .6; Pb, Qb = P[W2], Q[W2]; cb, db = Pb.mean(0), Qb.mean(0); U, _, Vt = np.linalg.svd((Pb - cb).T @ (Qb - db)); M2 = (Vt.T * [1, 1, np.sign(np.linalg.det(Vt.T @ U.T))]) @ U.T; A = (X_ - cp) @ M.T + cq; B = (X_ - cb) @ M2.T + db; u = np.clip((y0 - X_[:, 1]) / L * 1., 0, 1); u = np.clip((u - .58) / .16, 0, 1); u = (u * u * (3 - 2 * u))[:, None]; X2 = A * (1 - u) + B * u
        open_ = lambda i, j: (i < ny * .36) and (K * .12 < j + .5 < K * .38)                  # the opening for the ankle
        f = [[i * K + j, i * K + (j + 1) % K, (i + 1) * K + (j + 1) % K, (i + 1) * K + j] for i in range(n - 1) for j in range(K) if not open_(i, j)] + [[j for j in range(K)][::-1], [(n - 1) * K + j for j in range(K)]]
        o = mesh_obj('shoe', X2, f); o.data.materials.append(mt); s = o.modifiers.new('so', 'SOLIDIFY'); s.thickness = .0035; s.offset = 0; sub(o, 2); obs.append(o)
    return obs

def PASS(sex):
    """the moment the back leg swings past the standing one"""
    f = sex == 'female'; P = {k: list(v) for k, v in WALK(sex).items()}
    P.update({'pelvis': [(Z, 0), (Y, 3 if f else 1.5)], 'spine_01': [(Z, 0)], 'spine_02': [(Z, 0)], 'spine_03': [(Z, 0), (Y, -2 if f else -.8)], 'neck_01': [(Z, 0)], 'head': [(Z, 0), (X, 2)], 'thigh_l': [(X, -1), (Y, 5 if f else 3)], 'calf_l': [(X, 4)], 'foot_l': [(X, -3)], 'thigh_r': [(X, -15), (Y, -5 if f else -3)], 'calf_r': [(X, 42)], 'foot_r': [(X, 6)], 'ball_r': [(X, -3)],
      'upperarm_l': [(Y, 34), (X, 4), (Z, 12)], 'lowerarm_l': [(Y, 5), (X, 10)], 'upperarm_r': [(Y, -34), (X, 4), (Z, -12)], 'lowerarm_r': [(Y, -4), (X, 10)]}); return P
def CYCLE(sex):
    from body import mirror
    from scipy.interpolate import CubicSpline
    K = [WALK(sex), PASS(sex), mirror(WALK(sex)), mirror(PASS(sex)), WALK(sex)]; keys = sorted(set().union(*K)); full = {}
    for b in keys:
        axes = []; [axes.append(a) for k in K for a, _ in k.get(b, []) if a not in axes]; vals = np.array([[dict((a, d) for a, d in k.get(b, [])).get(ax, 0) for ax in axes] for k in K], float); vals[-1] = vals[0]; full[b] = (axes, CubicSpline([0, .25, .5, .75, 1], vals, bc_type='periodic'))
    return lambda p: {b: [(a, float(d)) for a, d in zip(ax, cs(p % 1 if p < 1 else 0.))] for b, (ax, cs) in full.items()}
