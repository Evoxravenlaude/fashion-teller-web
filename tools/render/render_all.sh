#!/bin/bash
# every picture of the site; can be stopped and started again (a picture that is there is not made twice)
cd "$(dirname "$0")"; export ARA="${ARA:-$PWD/community/}" MALLOC_ARENA_MAX=2; mkdir -p out/sim out/psim out/photo out/hero out/tiles
[ -f cloth.so ] || gcc -O3 -march=native -ffast-math -shared -fPIC cloth.c -o cloth.so -lm
LOOKS="weekend studio owambe market off-duty indigo"
PIECES="olive-bomber haori classic-tee grand-agbada chinos classic-shirt iro-wrapper senator adire-boubou grey-hoodie wide-leg evening-gown grey-joggers tank"
# 1 the rail and the walk
export FINE=.85
python3 make.py sim-look $LOOKS; python3 make.py sim-hang $PIECES; python3 bag.py 640 28
for k in $LOOKS; do python3 make.py look $k 20 900 16; python3 make.py walk $k 16 640 12; done
for n in $PIECES; do python3 make.py hang $n 16 620 28; done
# 2 the engraved walkers at the foot of the page: the same walk, seen from the side
for k in $LOOKS; do SIDE=1 python3 side.py $k 420 8 1,3,5,7,9,11,13,15; done
unset FINE
# 3 a photograph of every design
node specs.js; (cd out/tiles && python3 ../../tiles.py)
for i in $(python3 -c "import json; print(' '.join(json.load(open('out/specs.json'))))"); do [ -f out/photo/$i.png ] || { python3 photo.py sim $i; python3 photo.py shoot $i 900 16; }; done
# 4 the three close-ups on the home page
python3 hero.py grand-agbada 14 -.06 .13 1.2 1200 40 out/hero/grand-agbada.png
python3 hero.py ankara-jumpsuit -16 -.10 .20 1.0 1200 40 out/hero/ankara-jumpsuit.png
python3 hero.py isiagu 12 -.02 .13 1.0 1200 40 out/hero/isiagu.png
echo ALL DONE
