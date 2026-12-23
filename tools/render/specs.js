/* Every design that gets a photograph, with its colours and print, for photo.py.   node specs.js */
const fs=require('fs');const vm=require('vm');const ctx={console,document:{createElement:()=>({getContext:()=>null})},setTimeout,localStorage:{getItem(){return null},setItem(){}}};ctx.window=ctx;vm.createContext(ctx);
for(const f of ['engine','catalog'])try{vm.runInContext(fs.readFileSync(__dirname+'/../../assets/js/'+f+'.js','utf8'),ctx)}catch(e){console.log(f,e.message)}
const E=ctx.FTEngine;const src=fs.readFileSync(__dirname+'/../../assets/js/store.js','utf8');const m=src.match(/const SAMPLE_FEED = (\[[\s\S]*?\n  \]);/);const feed=vm.runInContext('('+m[1]+')',ctx);
const out={templates:E.TEMPLATES.map(t=>({id:t.id,name:t.name,spec:E.normalize(t.spec||t),hex:E.colorHex((t.spec||t).color),form:E.formOf(E.normalize(t.spec||t))})),feed:feed.map((f,i)=>({id:'d_feed'+(i+1),tpl:f[1],patch:f[2],spec:E.normalize({...E.template(f[1]).spec,...f[2]})}))};
for(const x of [...out.templates,...out.feed]){x.hex=E.colorHex(x.spec.color);x.ax=E.accentHex(x.spec.accent);x.form=E.formOf(x.spec)}
const all=[...out.templates,...out.feed];const extra=[['d_com1',{...E.template('royal-kaftan').spec,color:'burgundy',accent:'gold',embroidery:'chest-hem',collar:'mandarin'}]];
for(const [id,sp] of extra){const s=E.normalize(sp);all.push({id,spec:s,hex:E.colorHex(s.color),ax:E.accentHex(s.accent),form:E.formOf(s)})}
const specs={};for(const t of all){const ti=E.tile(t.spec);const s={...t.spec,hex:t.hex.startsWith('#')?t.hex:'#'+t.hex,ax:t.ax,form:t.form,template:t.spec.template||t.tpl};if(!ti.plain&&!ti.fine){fs.writeFileSync(__dirname+'/out/tiles/'+t.id+'.svg',ti.svg);s.tile={f:__dirname+'/out/tiles/'+t.id+'.png',w:ti.w,h:ti.h}}specs[t.id]=s}
fs.writeFileSync(__dirname+'/out/specs.json',JSON.stringify(specs));console.log('SPECS',Object.keys(specs).length);
