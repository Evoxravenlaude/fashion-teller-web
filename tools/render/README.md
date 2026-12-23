# How the pictures and the people are made

Everybody and every garment in the pictures is rendered here, from patterns, with no photographs and no paid service.
The site does not need this folder to run (it is left out of the deploy); it is here so that a design can be changed or
added.

    pip install bpy numpy scipy pillow shapely cairocffi opencv-python-headless playwright      # bpy is Blender as a Python module; it needs the Python version it asks for
    git clone --depth 1 https://github.com/makehumancommunity/mpfb2          # the bodies (assets are CC0)
    # put the community skins, hair, eyebrows and eyelashes named under "Sources" in ./community (or point ARA at them)
    MPFB_DATA=$PWD/mpfb2/src/mpfb/data ./render_all.sh          # six to nine hours on two CPU cores; can be stopped and started again
    python3 pack.py ../..                                       # assets/media/rail/*.webp and assets/js/rail-meta.js
    python3 pack_looks.py ../..                                 # assets/media/looks/*.webp and the list in assets/js/looks.js
    python3 foot_pack.py ../..                                  # assets/media/foot/*.webp and the list in assets/js/craft.js
    python3 webbody.py ../..                                    # assets/people/ (the live 3D view's people)

| File | What it does |
|---|---|
| `body.py` | The two bodies: shape, skeleton, skin weights, posing |
| `person.py` | The people: seven faces and builds, skin, eyes, brows, lashes, hair |
| `cut.py`, `draft.py`, `garments.py` | Pattern cutting: flat panels sewn at the seams, drafted to the body's measurements; collars, hoods, pockets, buttons, cloth materials |
| `wardrobe.py` | The pieces on the rail (`PIECES`) and which are worn together (`LOOKS`) |
| `outfits.py` | A pattern for every design the studio can make: it reads the design (garment, collar, sleeves, length, print, embroidery…) and cuts it |
| `paint.py` | Stitching, embroidery, pleats and seams, drawn as colour and height |
| `cloth.c`, `solve.py` | The cloth solver: dressing the body, 28 moments of a walk, and hanging on a hanger |
| `scene.py`, `make.py` | Light, camera, and the commands that simulate and render the rail and the walk |
| `specs.js`, `tiles.py`, `photo.py` | The photographs of the designs: the designs and their prints come from the site's own code, so a picture always shows what the studio draws |
| `hero.py` | The three close-ups on the home page |
| `side.py`, `engrave.py`, `foot_pack.py` | The walk from the side, cut as an engraving |
| `bag.py` | The paper bag, in a layer behind the garment and a layer in front |
| `webbody.py` | The live 3D view's people: the same bodies fitted to the studio's drawing frame, their shoes, and the distance field the live cloth rests on |

**To add a design:** add a template in `assets/js/catalog.js`; if its garment type is new, give it a pattern in
`outfits.py`. Then `node specs.js`, `tiles.py`, `photo.py sim <id>`, `photo.py shoot <id> 900 16`, and `pack_looks.py`.
Until a design has a photograph its card shows the drawing (and, on a fast device, a picture taken from the live 3D
view), so nothing is ever missing.

**To add a piece to the rail:** write a function for it in `wardrobe.py` and add it to `PIECES`; `python3 make.py sim-hang <id>` and
`python3 make.py hang <id> 16 620 18`; run `pack.py`; add a line for it in `assets/js/pieces.js`. Its id must be the id of
a studio template, because the price, the delivery time and the design the tailor receives come from the template.

`FINE` (the size of the cloth's mesh; smaller is finer) must be the same when a piece is simulated and when it is rendered.

## Sources

All CC0 (public domain): the MakeHuman / MPFB base mesh and targets (Data Collection AB, Joel Palmius, Jonas Hauquier);
community skins, hair and brows by Margaret Toigo, Elvaerwyn, culturalibre and RehmanPolanski. The skins as published
include the whole body; the pictures shipped in `assets/people/` have everything that clothing always covers painted out.
Font on the bag: Jost, SIL Open Font License.
