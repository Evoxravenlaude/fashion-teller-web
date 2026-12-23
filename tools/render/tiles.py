from playwright.sync_api import sync_playwright
import glob, re
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1024, 'height': 1024})
    for f in glob.glob('*.svg'):
        s = open(f).read(); m = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', s) or re.search(r'width="([\d.]+)" height="([\d.]+)"', s); w, h = float(m[1]), float(m[2]); k = 1000 / max(w, h)
        s = re.sub(r'<svg ', f'<svg style="width:{int(w*k)}px;height:{int(h*k)}px;display:block" ', s, count=1); pg.set_viewport_size({'width': int(w * k), 'height': int(h * k)}); pg.set_content('<body style="margin:0">' + s); pg.screenshot(path=f.replace('.svg', '.png')); print(f, w, h)
    b.close()
