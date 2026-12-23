"""The photographs, made small enough for the web, and the list that ties each design to its own.   python3 pack_looks.py <site root>"""
import sys, os, json, subprocess, re, hashlib
from PIL import Image
ROOT = sys.argv[1]; H = os.path.dirname(os.path.abspath(__file__)) + '/'; OUT = ROOT + '/assets/media/looks/'; os.makedirs(OUT, exist_ok=True); SP = json.load(open(H + 'out/specs.json'))
js = """const fs=require('fs'),vm=require('vm');const w={};const ctx={window:w,console,Math,JSON,Set,Map,Number,String,isFinite,URLSearchParams,location:{search:''},document:{createElement:()=>({})},requestAnimationFrame(){},localStorage:{getItem(){return null}}};vm.createContext(ctx);for(const f of ['engine','catalog','looks']){vm.runInContext(fs.readFileSync(process.argv[2]+'/assets/js/'+f+'.js','utf8'),ctx);ctx.FTEngine=w.FTEngine}const S=JSON.parse(fs.readFileSync(process.argv[3]));const o={};for(const i in S)o[i]=w.FTLooks.key(S[i]);console.log(JSON.stringify(o));"""
open('/tmp/pk.js', 'w').write(js); K = json.loads(subprocess.run(['node', '/tmp/pk.js', ROOT, H + 'out/specs.json'], capture_output=True, text=True, check=True).stdout); by, out, total = {}, {}, 0
for i, k in K.items():
    if k not in by and os.path.exists(H + f'out/photo/{i}.png'): by[k] = i
for k, i in by.items():
    im = Image.open(H + f'out/photo/{i}.png').convert('RGBA')
    for w, tag, q in ((720, '', 80), (360, '-s', 78)): f = OUT + i + tag + '.webp'; im.resize((w, w * 3 // 2), Image.LANCZOS).save(f, quality=q, method=6, alpha_quality=80); total += os.path.getsize(f)
keep = {v + t for v in by.values() for t in ('.webp', '-s.webp')}
for f in os.listdir(OUT):
    if f not in keep: os.remove(OUT + f)
p = ROOT + '/assets/js/looks.js'; s = open(p).read(); s = re.sub(r'/\*looks\*/.*?/\*end\*/', lambda m: '/*looks*/' + json.dumps(by, separators=(',', ':')) + '/*end*/', s, flags=re.S)
s = re.sub(r"STAMP = '[^']*'", "STAMP = '" + hashlib.sha1(b''.join(open(OUT + f, 'rb').read() for f in sorted(os.listdir(OUT)))).hexdigest()[:8] + "'", s); open(p, 'w').write(s); print(len(by), 'photographs for', len(K), 'designs;', total // 1024, 'KB; without one:', [i for i, k in K.items() if k not in by])
