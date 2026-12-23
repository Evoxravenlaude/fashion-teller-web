import sys
from PIL import Image
h = int(sys.argv[2]); ims = []
for f in sys.argv[3:]:
    i = Image.open(f'out/{f}.png').convert('RGBA'); b = Image.new('RGBA', i.size, (238, 236, 233, 255)); b.alpha_composite(i); i = b.convert('RGB'); ims.append(i.resize((int(i.width * h / i.height), h), Image.LANCZOS))
o = Image.new('RGB', (sum(i.width for i in ims) + 8 * len(ims), h), 'white'); x = 0
for i in ims: o.paste(i, (x, 0)); x += i.width + 8
o.save(sys.argv[1]); print(o.size)
