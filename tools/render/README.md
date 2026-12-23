# How the pictures and the mannequins are made

Everything on the rail and the walk is rendered here, from patterns, with no photographs and no paid service. The site
does not need this folder to run (it is left out of the deploy); it is here so that a piece can be changed or added.

    pip install bpy numpy scipy pillow shapely cairocffi          # Blender as a Python module; needs the Python version bpy asks for
    git clone --depth 1 https://github.com/makehumancommunity/mpfb2          # the bodies (assets are CC0)
    MPFB_DATA=$PWD/mpfb2/src/mpfb/data ./render_all.sh          # two to four hours on two CPU cores; can be stopped and started again
    python3 pack.py ../..                                       # writes assets/media/rail/*.webp and assets/js/rail-meta.js
    python3 webbody.py ../..                                    # writes assets/models/ (the live 3D view's mannequins)

| File | What it does |
|---|---|
| `body.py` | The two bodies: shape, skeleton, skin weights, posing |
| `cut.py`, `draft.py`, `garments.py` | Pattern cutting: flat panels sewn at the seams, drafted to the body's measurements; collars, hoods, pockets, buttons, cloth materials |
| `wardrobe.py` | The pieces themselves (`PIECES`) and which are worn together (`LOOKS`) |
| `paint.py` | Stitching and embroidery, drawn as colour and height |
| `cloth.c`, `solve.py` | The cloth solver: dressing the body, 28 moments of a walk, and hanging on a hanger |
| `scene.py`, `make.py` | Light, camera, and the commands that simulate and render |
| `bag.py` | The paper bag, in a layer behind the garment and a layer in front |
| `webbody.py` | The live mannequins: the same bodies fitted to the studio's drawing frame, their shoes, and the distance field the live cloth rests on |

**To add a piece:** write a function for it in `wardrobe.py` and add it to `PIECES`; `python3 make.py sim-hang <id>` and
`python3 make.py hang <id> 16 620 18`; run `pack.py`; add a line for it in `assets/js/pieces.js`. Its id must be the id of
a studio template, because the price, the delivery time and the design the tailor receives come from the template.

`FINE` (the size of the cloth's mesh; smaller is finer) must be the same when a piece is simulated and when it is rendered.

Bodies: MakeHuman / MPFB base mesh and targets, released under CC0. Font on the bag: Jost, SIL Open Font License.
