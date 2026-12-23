/**
 * Fashion Teller looks: how a design is shown wherever it is not in 3D (cards, lists, orders, messages, the studio's choices).
 *
 *   1. a studio photograph: every template and sample design has been cut, sewn, put on a person and photographed (tools/render)
 *   2. for a design nobody has photographed (a new colour, another collar, somebody's own): a picture taken by the 3D viewer on
 *      this device, one at a time when the page is quiet, and kept in the browser so it is only ever taken once
 *   3. the flat drawing, until 2 is ready and on devices that cannot draw in 3D
 *
 *   FTLooks.html(spec, { crop, view, bg })   the markup for a design
 *   FTLooks.key(spec)                        the same for two designs that look the same
 */
(() => {
  const E = window.FTEngine, VER = 2, DIR = '/assets/media/looks/', STAMP = '6370b410', at = (id, tag = '') => `${DIR}${id}${tag}.webp?v=${STAMP}`; /* STAMP changes with the pictures, so a browser never keeps an old one */
  /* key of a design -> the name of its photograph. Written by tools/render/pack_looks.py */
  const MAP = /*looks*/{"1b9oj1axrjj":"senator","25d6ye00pjo":"royal-kaftan","21yd0ihs57z":"linen-kaftan","2d7brbf13c3":"dashiki","20ru423cifh":"jalabiya","1av10em4luj":"grand-agbada","1iy6y6tqp64":"wine-agbada","xrdqziwrnj":"flow-boubou","1ypnnl2te81":"adire-boubou","rgp7sv92ws":"ankara-flare","lrzypr1mle":"evening-gown","1k4a317c778":"lace-bride","b9kmnvzu5w":"kente-midi","20umf0kpehy":"shift-dress","248vwg2r7h8":"sharp-suit","21nohogzlm7":"shawl-tux","1bebtmmadyi":"classic-shirt","uy8qtiohcb":"ankara-shirt","1l8uae4so3v":"band-shirt","1la69i0uan2":"classic-tee","zlksmzezhv":"motif-tee","1p5t4knq6x2":"ankara-polo","1zh24j7r2tx":"tank","kjfidpjcml":"grey-hoodie","2dzyd9f1xpa":"adire-hoodie","nfd9fgg97v":"crew-sweat","75wadyztqo":"olive-bomber","22gby8wzdun":"kente-bomber","du8zjhc9g9":"denim-jacket","ke6favk6s4":"grey-joggers","1dvqfvbbc9p":"sweat-shorts","10b9dtqhxe4":"chinos","lwkk0v81z4":"jeans","28w1itvbdrp":"wide-leg","uvltt4mqy3":"ankara-shorts","1a1cli4ldjv":"pencil-skirt","1ezdy4d3dbb":"iro-wrapper","8ofdc0b1dt":"kurta","1w8fs15zk8v":"sherwani","qzacp95yn":"thobe","21f9l62y0ch":"abaya","1p8wzfm6467":"qipao","14s56guibel":"silk-kimono","10kmcuu8ru":"yukata","ltfjxu1z39":"haori","53t6mzdi77":"kilt","28yq770smjz":"sarong","13s1sron6et":"guayabera","15b8sqh2xqb":"isiagu","174dey4rkos":"iro-buba","1neyr45vqr3":"kaba-slit","1x4b2jt7i6g":"fugu","1ea1d0vwwhz":"buba-sokoto","1zkf657mjny":"corset-gown","1dfqdiu27p0":"ankara-jumpsuit","1yq3cxcnutz":"aso-oke-bomber","27jw419adc3":"djellaba","14mjnshzppb":"kanzu","2fbajowdh6r":"habesha-kemis","f3up878j2d":"ao-dai","28pe1tz2tyr":"anarkali","1rr9zhu73t3":"trench","1ztjwahxuiu":"overcoat","1zglavwd7wc":"tracksuit","1mwatw8nh02":"adire-coord","18d7ya8znem":"power-suit","uk9u2cs8y9":"slip-dress","21kcsnyzs0u":"shirt-dress","skcmxw89p5":"pleated-midi","266sqmtuxkf":"varsity","tmm9bg8jfd":"aloha-shirt","6ii0slcfny":"d_feed1","27ydqtslnd0":"d_feed3","2d95vc9ykel":"d_feed8","19hi74s0p72":"d_feed9","7h6ogpd56t":"d_feed11","1h2pubrpzp0":"d_feed17","ag7pzdlydo":"d_feed18","1kudwmtp8yr":"d_com1"}/*end*/;
  const hash = s => { let a = 0xdeadbeef, b = 0x41c6ce57; for (let i = 0; i < s.length; i++) { const c = s.charCodeAt(i); a = Math.imul(a ^ c, 2654435761); b = Math.imul(b ^ c, 1597334677); } a = Math.imul(a ^ (a >>> 16), 2246822507) ^ Math.imul(b ^ (b >>> 13), 3266489909); b = Math.imul(b ^ (b >>> 16), 2246822507) ^ Math.imul(a ^ (a >>> 13), 3266489909); return (4294967296 * (2097151 & b) + (a >>> 0)).toString(36); };
  const key = spec => { const s = E.normalize(spec), low = v => String(v).toLowerCase(); return hash([s.garment, s.fabric, s.length, s.sleeves, s.fit, s.embroidery, s.pattern, s.collar, low(E.colorHex(s.color)), low(E.accentHex(s.accent)), s.embroidery === 'none' ? 0 : s.density, +s.buttons, +s.pockets, +s.puff, +s.belt, (s.matching ? 'm' : '') + (s.contrast ? 'c' : '') + (s.corset ? 'b' : ''), E.formOf(s), s.sketch.length ? JSON.stringify(s.sketch) + s.sketchClip : ''].join('|')); };
  /* the part of the drawing frame a picture from the viewer covers: 1160 units tall, 2 by 3 */
  const FR = { x: E.FRAME.W / 2 - 1160 / 3, y: 28, w: 2320 / 3, h: 1160, up: 11.6, cy: 5.2 }, WHOLE = new Set([undefined, null, '', 'template', 'garment', 'card']);
  const boxOf = crop => { if (WHOLE.has(crop)) return null; const b = String(E.CROP[crop] || crop).split(/\s+/).map(Number); return b.length === 4 && b.every(isFinite) && (b[2] < 600 || b[3] < 720) ? b : null; };

  let n = 0; const wait = new Map();
  function html(spec, { crop = null, view = 'front', bg = true } = {}) {
    const k = key(spec), id = view === 'front' && !boxOf(crop) ? MAP[k] : null, cls = `lk${bg ? '' : ' clear'}`;
    if (id) return `<span class="${cls}"><img src="${at(id, '-s')}" srcset="${at(id, '-s')} 360w, ${at(id)} 720w" sizes="(max-width: 760px) 46vw, 300px" width="360" height="540" alt="" loading="lazy" decoding="async"></span>`;
    const t = 's' + n++; wait.set(t, { spec, crop, view, k }); soon();
    return `<span class="${cls} wait" data-shot="${t}">${E.render(spec, { id: 'lk' + n.toString(36), view, bg: false, sketch: true, ...(crop ? { viewBox: E.CROP[crop] || crop } : {}) })}</span>`;
  }

  /* ───── pictures taken on this device ───── */
  const qs = new URLSearchParams(location.search), R = () => window.FT_RENDER || {}; let can = null;
  /** taking pictures needs a real graphics chip: on a computer without one each would take seconds */
  function able() {
    if (can != null) return can; if (qs.get('shots') === '0' || R().quality === 'lite') return (can = false); if (qs.get('shots') === '1') return (can = true);
    try { const g = document.createElement('canvas').getContext('webgl2'); if (!g) return (can = false); const x = g.getExtension('WEBGL_debug_renderer_info'), r = String(g.getParameter(x ? x.UNMASKED_RENDERER_WEBGL : g.RENDERER)); can = !/swiftshader|llvmpipe|software|basic render/i.test(r); g.getExtension('WEBGL_lose_context')?.loseContext(); } catch { can = false; } return can;
  }
  let dbP = null; const db = () => dbP || (dbP = new Promise((ok, no) => { const q = indexedDB.open('ft.looks', 1); q.onupgradeneeded = () => q.result.createObjectStore('shots'); q.onsuccess = () => ok(q.result); q.onerror = () => no(q.error); }));
  const kept = async k => { try { const d = await db(); return await new Promise(ok => { const r = d.transaction('shots').objectStore('shots').get(k); r.onsuccess = () => ok(r.result || null); r.onerror = () => ok(null); }); } catch { return null; } };
  const keep = async (k, b) => { try { const d = await db(), s = d.transaction('shots', 'readwrite').objectStore('shots'); s.put(b, k); const c = s.count(); c.onsuccess = () => { if (c.result > 260) { let drop = 60; const q = s.openCursor(); q.onsuccess = () => { const u = q.result; if (u && drop-- > 0) { u.delete(); u.continue(); } }; } }; } catch {} };
  const seen = new Map(); let V = null, host = null, rest = 0, line = Promise.resolve();
  const load3d = () => (window.FT3D ? Promise.resolve(true) : window.FTApp?.load3d ? window.FTApp.load3d() : Promise.resolve(false));
  const quiet = () => new Promise(ok => { const go = () => (document.hidden ? setTimeout(go, 1500) : 'requestIdleCallback' in window ? requestIdleCallback(() => ok(), { timeout: 1200 }) : setTimeout(ok, 60)); go(); });
  /* by hand: fetching a data: address is not allowed by the site's own security policy */
  const blobOf = u => { const [h, b] = u.split(','), s = atob(b), a = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) a[i] = s.charCodeAt(i); return new Blob([a], { type: h.slice(5).split(';')[0] }); };
  async function take(spec, view, h) {
    if (!(await load3d()) || !window.FT3D?.supported()) return null; clearTimeout(rest);
    if (!V) { host = document.createElement('div'); host.className = 'lk-rig'; host.setAttribute('aria-hidden', 'true'); document.body.appendChild(host); host.style.cssText = `width:${Math.round(h / 1.5)}px;height:${h}px`; V = await window.FT3D.mount(host, { adapt: false, yaw: -0.16, meter: false, frame: { up: FR.up, cy: FR.cy }, dpr: 1 }); }
    host.style.cssText = `width:${Math.round(h / 1.5)}px;height:${h}px`; V.resize(); await V.setSpec(spec); const u = V.still(view === 'back' ? Math.PI - 0.16 : -0.16);
    rest = setTimeout(() => { V?.dispose(); host?.remove(); V = host = null; }, 6000); return u ? blobOf(u) : null;
  }
  /** a picture of this design from the viewer: an object URL, or null where that is not possible */
  function shot(spec, { view = 'front', big = false } = {}) {
    const h = big ? 1080 : 720, tone = (() => { try { return localStorage.getItem('ft.tone') || '0'; } catch { return '0'; } })(), k = [VER, key(spec), view, h, tone].join('.'); if (seen.has(k)) return seen.get(k); if (!able()) return Promise.resolve(null);
    const p = kept(k).then(b => b || (line = line.catch(() => {}).then(quiet).then(() => take(spec, view, h)).then(x => { if (x) keep(k, x); return x; }))).then(b => (b ? URL.createObjectURL(b) : null)).catch(e => { console.warn('Fashion Teller: no picture of this design.', e); return null; }); seen.set(k, p); return p;
  }
  /** the best single picture of a design there is, as a decoded image: its photograph, one from the viewer, or the drawing */
  async function picture(spec) {
    const get = async u => { const im = new Image(); im.src = u; await im.decode(); return im; }, id = MAP[key(spec)];
    if (id) try { return await get(at(id)); } catch {} const u = await shot(spec, { big: true }); if (u) try { return await get(u); } catch {}
    return get('data:image/svg+xml;charset=utf-8,' + encodeURIComponent(E.render(spec, { id: 'pic', bg: false }).replace('<svg ', `<svg width="${E.FRAME.W}" height="${E.FRAME.H}" `)));
  }
  /* put the picture where the drawing was, once it comes near the screen */
  let io = null, tick = 0; const soon = () => { if (!tick) tick = requestAnimationFrame(() => { tick = 0; scan(); }); };
  function scan(root = document) {
    const all = root.querySelectorAll('[data-shot]'); if (!all.length) return; if (wait.size > 400) for (const t of [...wait.keys()].slice(0, 200)) if (!document.querySelector(`[data-shot="${t}"]`)) wait.delete(t);
    io ||= 'IntersectionObserver' in window ? new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { io.unobserve(e.target); fill(e.target); } }), { rootMargin: '200px 0px' }) : null; all.forEach(el => (io ? io.observe(el) : fill(el)));
  }
  async function fill(el) {
    const t = el.dataset.shot, w = wait.get(t); if (!w || el._b) return; el._b = 1; const box = boxOf(w.crop); if (box && R().device === 'phone') return;          // on a phone the studio's small choices keep their drawings: the big model above them is what is being looked at
    const u = await shot(w.spec, { view: w.view, big: !!box }); wait.delete(t); if (!u || !el.isConnected) return; const im = new Image(); im.alt = ''; im.decoding = 'async'; im.src = u; try { await im.decode(); } catch { return; }
    if (box) { const r = el.getBoundingClientRect(), k = Math.min(r.width / box[2], r.height / box[3]) || 0.3; im.className = 'lk-part'; im.style.cssText = `width:${(FR.w * k).toFixed(1)}px;height:${(FR.h * k).toFixed(1)}px;left:${(r.width / 2 - (box[0] + box[2] / 2 - FR.x) * k).toFixed(1)}px;top:${(r.height / 2 - (box[1] + box[3] / 2 - FR.y) * k).toFixed(1)}px`; }
    el.classList.remove('wait'); el.removeAttribute('data-shot'); el.replaceChildren(im);
  }
  /* a photograph that cannot be fetched leaves the studio's background, not a broken picture */
  document.addEventListener('error', e => { if (e.target.tagName === 'IMG' && e.target.closest?.('.lk')) e.target.style.visibility = 'hidden'; }, true);
  window.FTLooks = { html, photo: spec => (MAP[key(spec)] ? at(MAP[key(spec)]) : null), key, shot, picture, scan, MAP, get able() { return able(); } };
})();
