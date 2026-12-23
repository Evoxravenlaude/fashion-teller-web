"""the shopping bag, in two layers: what is behind the garment (back wall, inside) and what is in front of it (front wall)"""
import os; HERE_ = os.path.dirname(os.path.abspath(__file__)) + '/'
import sys
from scene import *
from PIL import Image, ImageDraw, ImageFont
W, H, D = .40, .47, .15; O = HERE_ + 'out/'
def logo():
    im = Image.new('L', (1600, int(1600 * H / W)), 0); d = ImageDraw.Draw(im); g = Image.new('L', im.size, 0); dg = ImageDraw.Draw(g); f = ImageFont.truetype(HERE_ + 'jost-600.ttf', 92); tr = 30
    def line(dr, t, y):
        w = sum(f.getlength(c) + tr for c in t) - tr; x = (1600 - w) / 2
        for c in t: dr.text((x, y), c, fill=255, font=f); x += f.getlength(c) + tr
    line(d, 'FASHION', 880); line(dg, 'TELLER', 1010); m = Image.open(HERE_ + '../../assets/media/mark.png').convert('RGBA'); k = 330 / m.height; m = m.resize((int(m.width * k), 330), Image.LANCZOS)
    out = Image.new('RGBA', im.size, (0, 0, 0, 0)); out.paste((34, 37, 42, 255), (0, 0), im); out.paste((184, 148, 43, 255), (0, 0), g); out.alpha_composite(m, ((1600 - m.width) // 2, 470)); out.save(O + 'baglogo.png')
def paper(tex=None, dark=1.):
    m = bpy.data.materials.new('paper'); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']; b.inputs['Roughness'].default_value = .62; b.inputs['Base Color'].default_value = (.86 * dark, .85 * dark, .83 * dark, 1)
    tc = nt.nodes.new('ShaderNodeTexCoord'); n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 900; n2 = nt.nodes.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 9; n2.inputs['Detail'].default_value = 2; b1 = nt.nodes.new('ShaderNodeBump'); b1.inputs['Strength'].default_value = .06; b1.inputs['Distance'].default_value = .001; b2 = nt.nodes.new('ShaderNodeBump'); b2.inputs['Strength'].default_value = .35; b2.inputs['Distance'].default_value = .006
    for a in (n, n2): nt.links.new(tc.outputs['Object'], a.inputs['Vector'])
    nt.links.new(n.outputs[0], b1.inputs['Height']); nt.links.new(n2.outputs[0], b2.inputs['Height']); nt.links.new(b1.outputs[0], b2.inputs['Normal']); nt.links.new(b2.outputs[0], b.inputs['Normal'])
    if tex:
        uv = nt.nodes.new('ShaderNodeUVMap'); t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(tex); t.extension = 'CLIP'; nt.links.new(uv.outputs[0], t.inputs[0]); mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.inputs[6].default_value = b.inputs['Base Color'].default_value; nt.links.new(t.outputs[0], mx.inputs[7]); nt.links.new(t.outputs[1], mx.inputs[0]); nt.links.new(mx.outputs[2], b.inputs['Base Color'])
    return m
def wall(name, P, n=(60, 70), uv=None):
    """P(u, v) -> xyz, u, v in 0..1"""
    U = np.linspace(0, 1, n[0]); V_ = np.linspace(0, 1, n[1]); G = [(u, v) for u in U for v in V_]; V = [P(u, v) for u, v in G]; f = [[i * n[1] + j, (i + 1) * n[1] + j, (i + 1) * n[1] + j + 1, i * n[1] + j + 1] for i in range(n[0] - 1) for j in range(n[1] - 1)]
    o = mesh_obj(name, V, f); l = o.data.uv_layers.new(name='UVMap'); idx = np.zeros(len(o.data.loops), int); o.data.loops.foreach_get('vertex_index', idx); l.data.foreach_set('uv', np.array(G)[idx].ravel()); s = o.modifiers.new('s', 'SOLIDIFY'); s.thickness = .0011; s.offset = 0
    for p in o.data.polygons: p.use_smooth = True
    return o
def bag(w=900, spp=96):
    r = np.random.RandomState(4); S = reset(w, int(w * 1.34), spp)
    def sag(u, v): return .004 * np.sin(u * np.pi) * np.sin(v * np.pi) + .0022 * np.sin(5 * u + 3 * v) * np.sin(v * np.pi)
    lip = lambda u: .0035 * np.sin(u * np.pi)
    front = wall('front', lambda u, v: ((u - .5) * W, -D / 2 - sag(u, v) - lip(u) * v ** 6, v * H), uv=1); back = wall('back', lambda u, v: ((u - .5) * W, D / 2 + sag(1 - u, v), v * H))
    def side(s):  # a gusset: folded in towards the middle at the top
        return lambda u, v: (s * (W / 2 - (.036 * v ** 1.4 + .004) * (1 - abs(2 * u - 1))), (u - .5) * D * .998, v * H)
    L, R = wall('l', side(-1), (31, 60)), wall('r', side(1), (31, 60)); bot = wall('b', lambda u, v: ((u - .5) * W, (v - .5) * D, .001), (8, 8)); p, q = paper(O + 'baglogo.png'), paper(dark=.93)
    for o, m in ((front, p), (back, q), (L, q), (R, q), (bot, q)): o.data.materials.append(m)
    # the turned-over lip and the eyelets
    met, mb = principled('eyelet', Metallic=1., Roughness=.25, Base_Color=srgb('#C9A53A')); E = []
    for x in (-.075, .075):
        for y, s in ((-D / 2 - .005, 0), (D / 2 - .001, 1)):
            bpy.ops.mesh.primitive_torus_add(location=(x, y - .001, H - .032), rotation=(math.pi / 2, 0, 0), major_radius=.0062, minor_radius=.0016, major_segments=40, minor_segments=14); e = bpy.context.object; e.data.materials.append(met); E.append((e, s)); bpy.ops.object.shade_smooth()
    z = H / 2; studio(world=.62, key=300, fill=60, rim=70, z=z); cam((0, -2.6, z + .62), (0, 0, z - .004), 100); c = bpy.context.scene.camera; c.data.sensor_fit = 'VERTICAL'; c.data.sensor_height = 36; c.data.lens = 36 * 2.66 / (H * 1.25)
    bpy.context.view_layer.update()
    from bpy_extras.object_utils import world_to_camera_view as wc; from mathutils import Vector; import json
    pt = lambda *a: [round(float(k), 4) for k in (lambda t: (t.x, 1 - t.y))(wc(S, c, Vector(a)))]
    json.dump(dict(mouthF=[pt(-W / 2, -D / 2, H), pt(0, -D / 2 - .0035, H), pt(W / 2, -D / 2, H)], mouthB=[pt(-W / 2, D / 2, H), pt(W / 2, D / 2, H)], eyeF=[pt(-.075, -D / 2 - .006, H - .032), pt(.075, -D / 2 - .006, H - .032)], eyeB=[pt(-.075, D / 2, H - .032), pt(.075, D / 2, H - .032)], foot=pt(0, -D / 2, 0), w=w, h=int(w * 1.34)), open(O + 'bag.json', 'w'))
    fr = [front] + [e for e, s in E if not s]; bk = [back, L, R, bot] + [e for e, s in E if s]
    for nm, on, off in (('front', fr, bk), ('back', bk, fr)):
        for o in on: o.visible_camera = True
        for o in off: o.visible_camera = False
        S.render.filepath = O + f'bag-{nm}.png'; bpy.ops.render.render(write_still=True)
if __name__ == '__main__': logo(); bag(*(int(a) for a in sys.argv[1:]))
