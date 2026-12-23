#!/bin/bash
# everything the rail and the walk need; can be stopped and started again
cd "$(dirname "$0")"; export FINE=.85
LOOKS="weekend studio owambe market off-duty indigo"
PIECES="olive-bomber haori classic-tee grand-agbada chinos classic-shirt iro-wrapper senator adire-boubou grey-hoodie wide-leg evening-gown grey-joggers tank"
python3 make.py sim-look $LOOKS; python3 make.py sim-hang $PIECES
python3 bag.py 640 28
for k in $LOOKS; do python3 make.py look $k 20 900 28 0; done
for n in $PIECES; do python3 make.py hang $n 16 620 28 0,x; done
echo FRONTS DONE
for k in $LOOKS; do python3 make.py look $k 20 900 28; done
for k in $LOOKS; do python3 make.py walk $k 16 640 24; done
for n in $PIECES; do python3 make.py hang $n 16 620 28; done
echo ALL DONE
