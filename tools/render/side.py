"""The walk seen from the side, small: the frames the engraved procession in the footer is drawn from."""
import os; HERE_ = os.path.dirname(os.path.abspath(__file__)) + '/'
import sys, os, math, time, bpy, make
O = HERE_ + 'out/side/'; os.makedirs(O, exist_ok=True)
k, h, spp = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]); only = [int(x) for x in sys.argv[4].split(',')] if len(sys.argv) > 4 else range(16)
for i in only:
    f = O + f'{k}-{i:02d}.png'
    if os.path.exists(f) and len(sys.argv) < 5: continue
    t = time.time(); S, e = make.look_scene(k, h, spp, int(round((i + 1) * 28 / 16)) - 1); e.rotation_euler = (0, 0, math.radians(82)); t1 = time.time(); make.render(S, f); print('side', k, i, round(t1 - t), round(time.time() - t1), 's', flush=True)
