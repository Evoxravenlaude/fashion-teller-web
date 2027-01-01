/**
 * Fashion Teller scenes: the opening picture, the film on a bent sheet, and the long exposure at the foot of the home page.
 *
 *   FTScene.hero(stage, looks)   a lit wall, a word on it, a ring of thread, a person in front of it all, and a pane of fluted
 *                                glass at one side. Everything sits at its own depth and shifts with the pointer or the phone.
 *   FTScene.film(canvas, video)  the concept film on a sheet that bends as it passes through the page
 *   FTScene.exposure(root)       light trails circling somebody who is standing still
 *
 * One plain WebGL shader and two small 2D canvases, no libraries. They draw only while they are on screen, at half the
 * frame rate on Balanced, and not at all with reduced motion, on Lite, or without WebGL: the picture underneath stays.
 */
(() => {
  const FT = window.FT, { reduced } = FT, S = (window.FTScene = {});
  const lite = () => reduced || (FT.render || {}).quality === 'lite', clamp = (v, a, b) => Math.max(a, Math.min(b, v)), full = () => (FT.render || {}).quality === 'full';
  const image = src => new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = no; i.src = src; });
  /** calls draw(now, dt) while el is on screen and the tab is open; fps caps it */
  function loop(el, draw, fps = 60) {
    let on = false, raf = 0, last = 0, dead = false; const tick = now => { raf = 0; if (!on || dead) return; raf = requestAnimationFrame(tick); if (now - last < 1000 / fps - 3) return; const dt = Math.min(0.1, (now - last) / 1000); last = now; draw(now, dt); };
    const set = v => { on = v && !document.hidden; if (on && !raf) { last = performance.now() - 17; raf = requestAnimationFrame(tick); } }; let seen = false;
    const io = new IntersectionObserver(es => { seen = es[es.length - 1].isIntersecting; set(seen); }, { rootMargin: '60px' }); io.observe(el); const vis = () => set(seen); document.addEventListener('visibilitychange', vis);
    return { stop() { dead = true; io.disconnect(); document.removeEventListener('visibilitychange', vis); } };
  }

  /* ═════════ the opening picture ═════════ */
  const FRAG = `precision highp float; varying vec2 vU; uniform vec2 size, off, stage; uniform float time, k, ring, ready; uniform vec2 ptr; uniform sampler2D mA, mB, wA, wB; uniform vec4 bA, bB; uniform vec3 a0, a1, a2, b0, b1, b2; uniform float pane;
    float h1(vec2 p){ vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
    float ns(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(h1(i), h1(i + vec2(1, 0)), f.x), mix(h1(i + vec2(0, 1)), h1(i + vec2(1, 1)), f.x), f.y); }
    float fb(vec2 p){ float a = .5, s = 0.; for (int i = 0; i < 4; i++) { s += a * ns(p); p = p * 2.03 + 17.1; a *= .5; } return s; }
    /* the wall: a slow, grainy gradient over plaster, with light falling across it from the upper left */
    vec3 wall(vec2 u, float as, vec3 c0, vec3 c1, vec3 c2){
      vec2 p = vec2(u.x * as, u.y); float n = fb(p * 1.25 + vec2(time * .025, -time * .018)), m = fb(p * 1.6 + n * 1.5 - time * .02);
      vec3 c = mix(c0, c1, smoothstep(.12, .62, n + .34 - u.y * .34)); c = mix(c, c2, smoothstep(.42, .92, m + .30 - u.y * .42 - abs(u.x - .38) * .22));
      float r1 = fb(p * vec2(17., 23.)), r2 = fb(p * vec2(17., 23.) + vec2(-.07, -.09)); c *= 1. + (r1 - r2) * 1.7;
      vec2 q = p - vec2(-.18, -.30); float an = atan(q.y, q.x), ln = length(q), ry = ns(vec2(an * 15., time * .11)) * ns(vec2(an * 34. + 7., -time * .07)) + .35 * ns(vec2(an * 71., time * .05)); c += c2 * smoothstep(.10, .85, ry) * exp(-ln * .95) * .62;
      return c * (1. - .42 * smoothstep(.55, 1.25, length((u - vec2(.42, .42)) * vec2(.9, 1.))));
    }
    vec4 pic(sampler2D t, vec4 b, vec2 u, float lod){ vec2 q = (u - b.xy) / b.zw; if (q.x < 0. || q.x > 1. || q.y < 0. || q.y > 1.) return vec4(0.); return texture2D(t, vec2(q.x, q.y), lod); }
    void main(){
      vec2 px = vec2(vU.x, 1. - vU.y) * size - off, u = px / stage; float as = stage.x / stage.y, inS = step(0., u.x) * step(u.x, 1.) * step(0., u.y) * step(u.y, 1.);
      /* the pane: seven flutes, each a small lens; colours part a little at their edges */
      float pn = pane * step(1. - pane, u.x), fl = 0., ca = 0.; vec2 v = u; if (pn > 0.) { float w = pane / 7., f = fract((u.x - (1. - pane)) / w); fl = f; v.x += (.5 - f) * w * 2.1 - pane * .32; v.y += (f - .5) * .012; ca = .0075 * (f - .5) * 2.; }
      /* threads of the cloth decide where one picture gives way to the next */
      float wv = .5 * ns(vec2(v.x * stage.x / 5., v.y * 9.)) + .5 * ns(vec2(v.x * 7., v.y * stage.y / 5.)), sw = smoothstep(wv * .7, wv * .7 + .3, k);
      vec3 c = mix(wall(v + ptr * .010, as, a0, a1, a2), wall(v + ptr * .010, as, b0, b1, b2), sw);
      vec2 mu = v - ptr * vec2(.026, .014), wu = v + ptr * vec2(.012, .006);
      /* the word on the wall, the ring of thread, the shadow that falls on both */
      float wd = mix(texture2D(wA, wu).a, texture2D(wB, wu).a, sw); c = mix(c, mix(a0, b0, sw) * .62, wd * .88);
      { vec2 q = (v + ptr * .004 - vec2(.50, .40)) * vec2(as, 1.); float R = min(.40, .44 * as), l = length(q), an = atan(q.x, q.y) / 6.2832 + .5, d = (l - R - .012 * sin(an * 19.)) / .026, on = smoothstep(an, an + .02, ring) , br = ns(vec2(an * 520. + d * 26., d * 4.)) * .5 + ns(vec2(an * 60., d * 15. + 9.)) * .65, taper = smoothstep(0., .05, an) * (1. - .55 * smoothstep(.75, 1., an));
        float s = (1. - smoothstep(.55, 1., abs(d) / max(taper, .05))) * on * smoothstep(.34, .60, br + (1. - an) * .22); vec3 gold = mix(vec3(.62, .43, .10), vec3(1., .87, .50), smoothstep(.30, .85, ns(vec2(an * 900. + d * 40., d * 3.)))); c = mix(c, gold, s * .92); }
      float sh = mix(pic(mA, bA, mu - vec2(.055, .030), 5.).a, pic(mB, bB, mu - vec2(.055, .030), 5.).a, sw); c *= 1. - .58 * smoothstep(.04, .95, sh) * ready;
      vec4 m = mix(pic(mA, bA, mu, 0.), pic(mB, bB, mu, 0.), sw); if (ca != 0.) { m.r = mix(pic(mA, bA, mu + vec2(ca, 0.), 0.).r, pic(mB, bB, mu + vec2(ca, 0.), 0.).r, sw); m.b = mix(pic(mA, bA, mu - vec2(ca, 0.), 0.).b, pic(mB, bB, mu - vec2(ca, 0.), 0.).b, sw); m.a = max(m.a, max(m.r, m.b)); } m *= ready;
      if (pn > 0.) { c *= .92 + .20 * fl; c += vec3(1., .96, .88) * (smoothstep(.90, 1., fl) * .22 + smoothstep(.12, 0., fl) * .10); m.rgb *= .90 + .24 * fl; }
      float g = (h1(floor(px) + fract(time) * 91.7) + h1(floor(px * .5) + fract(time * .7) * 53.1) - 1.) * .085;
      vec3 o = c * (1. - m.a) + m.rgb; o += g * (.35 + .65 * (1. - m.a)); float al = max(inS, m.a * step(u.x, .5) * step(0., u.y) * step(u.y, 1.)); gl_FragColor = vec4(mix(m.rgb / max(m.a, .001) * m.a, o, inS), al); }`;
  const hex = h => [1, 3, 5].map(i => Math.pow(parseInt(h.slice(i, i + 2), 16) / 255, 1));
  S.hero = async (stage, looks, { onlook } = {}) => {
    const cv = stage.querySelector('.hs-gl'), still = stage.querySelector('.hs-model'); let at = 0, auto = 0, hold = false, paused = false; const N = looks.length;
    const api = { go(i) { show((i + N) % N, true); }, get at() { return at; }, pause(v) { paused = v; if (!v) auto = performance.now() + 2400; }, live: false }; let show = i => { at = i; still.src = looks[i].img; still.alt = looks[i].alt; stage.style.setProperty('--w0', looks[i].wall[0]); stage.style.setProperty('--w1', looks[i].wall[1]); stage.style.setProperty('--w2', looks[i].wall[2]); onlook?.(looks[i], i); };
    if (lite()) return api; let gl; try { gl = cv.getContext('webgl', { alpha: true, premultipliedAlpha: true, antialias: false, powerPreference: 'low-power' }); } catch {} if (!gl || !gl.getExtension('OES_standard_derivatives')) return api;
    const sh = (t, s) => { const o = gl.createShader(t); gl.shaderSource(o, s); gl.compileShader(o); if (!gl.getShaderParameter(o, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(o)); return o; }, P = gl.createProgram();
    try { gl.attachShader(P, sh(gl.VERTEX_SHADER, 'attribute vec2 p; varying vec2 vU; void main(){ vU = p * .5 + .5; gl_Position = vec4(p, 0., 1.); }')); gl.attachShader(P, sh(gl.FRAGMENT_SHADER, FRAG)); gl.linkProgram(P); if (!gl.getProgramParameter(P, gl.LINK_STATUS)) throw new Error('link'); } catch (e) { console.warn('Fashion Teller: the opening scene is not available here.', e.message); return api; }
    gl.useProgram(P); const buf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, buf); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW); const loc = gl.getAttribLocation(P, 'p'); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
    const U = {}; for (const n of ['size', 'off', 'stage', 'time', 'k', 'ring', 'ready', 'ptr', 'mA', 'mB', 'wA', 'wB', 'bA', 'bB', 'a0', 'a1', 'a2', 'b0', 'b1', 'b2', 'pane']) U[n] = gl.getUniformLocation(P, n);
    const tex = (src, old) => { const t = old || gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, t); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, src); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE); gl.generateMipmap(gl.TEXTURE_2D); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR); return t; };
    const square = im => { const c = document.createElement('canvas'); c.width = c.height = 1024; c.getContext('2d').drawImage(im, 0, 0, 1024, 1024); return c; };          // a power of two, so WebGL 1 can blur it for the shadow
    let W = 0, H = 0, sw = 0, shh = 0, ox = 0, oy = 0, dpr = 1; const T = new Map();
    const word = l => { const c = document.createElement('canvas'); c.width = c.height = 1024; const x = c.getContext('2d'); x.setTransform(1024 / sw, 0, 0, 1024 / shh, 0, 0); let f = 400; x.font = `600 ${f}px Jost, sans-serif`; try { x.letterSpacing = '-0.05em'; } catch {} f = f * (sw * 0.86) / x.measureText(l.word).width; f = Math.min(f, shh * 0.42); x.font = `600 ${f}px Jost, sans-serif`; x.textAlign = 'center'; x.fillStyle = '#000'; x.fillText(l.word, sw * 0.45, shh * 0.15 + f * 0.62); return c; };
    const load = async l => { const key = l.img + '|' + l.word; let e = T.get(key); if (!e) { const im = await image(l.img); e = { im, ar: im.naturalWidth / im.naturalHeight, m: tex(square(im)) }; T.set(key, e); } if (e.w !== sw + 'x' + shh) { try { await document.fonts.load('600 80px Jost'); } catch {} e.t = tex(word(l), e.t); e.w = sw + 'x' + shh; } return e; };
    const size = () => { const r = stage.getBoundingClientRect(); sw = Math.max(1, r.width); shh = Math.max(1, r.height); ox = innerWidth > 900 ? Math.min(r.left, sw * 0.24) : 0; oy = 0; dpr = Math.min(devicePixelRatio || 1, full() ? 1.5 : 1.1); W = sw + ox; H = shh; cv.style.cssText = `left:${-ox}px;top:0;width:${W}px;height:${H}px`; cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); gl.viewport(0, 0, cv.width, cv.height); };
    const boxOf = (e, l) => { const h = (l.h || 0.94), w = h * e.ar * shh / sw; return [0.5 + (l.x || 0) - w / 2, 1.022 - h, w, h]; };
    size(); let A, B, kk = 1, target = [0, 0], cur = [0, 0], ring = 0, born = 0, busy = false; try { A = B = await load(looks[0]); } catch { return api; }
    let queued = -1; show = async (i, by) => { if (busy) { queued = by ? i : queued; return; } if (i === at) return; busy = true; try { const e = await load(looks[i]); A = B; Object.assign(A, { l: B.l }); B = e; B.l = looks[i]; at = i; kk = 0; ring = 0.02; onlook?.(looks[i], i); still.alt = looks[i].alt; if (by) auto = performance.now() + 9000; } catch {} busy = false; if (queued >= 0) { const q = queued; queued = -1; show(q, true); } }; A.l = looks[0];
    const u3 = (n, h) => gl.uniform3fv(U[n], hex(h)), bind = (n, t, u) => { gl.activeTexture(gl.TEXTURE0 + n); gl.bindTexture(gl.TEXTURE_2D, t); gl.uniform1i(u, n); };
    const draw = (now, dt) => {
      if (!born) { born = now; auto = now + 7600; stage.classList.add('live'); } if (kk < 1) kk = Math.min(1, kk + dt / 1.15); ring = Math.min(1.03, ring + dt / 1.9);
      cur[0] += (target[0] - cur[0]) * Math.min(1, dt * 5); cur[1] += (target[1] - cur[1]) * Math.min(1, dt * 5); const ez = kk * kk * (3 - 2 * kk);
      gl.uniform2f(U.size, W, H); gl.uniform2f(U.off, ox, oy); gl.uniform2f(U.stage, sw, shh); gl.uniform1f(U.time, (now - born) / 1000); gl.uniform1f(U.k, A === B ? 1 : ez); gl.uniform1f(U.ring, ring); gl.uniform1f(U.ready, 1); gl.uniform2f(U.ptr, cur[0], cur[1]); gl.uniform1f(U.pane, innerWidth > 900 ? 0.2 : 0.16);
      bind(0, A.m, U.mA); bind(1, B.m, U.mB); bind(2, A.t, U.wA); bind(3, B.t, U.wB); gl.uniform4fv(U.bA, boxOf(A, A.l)); gl.uniform4fv(U.bB, boxOf(B, B.l)); ['a0', 'a1', 'a2'].forEach((n, i) => u3(n, A.l.wall[i])); ['b0', 'b1', 'b2'].forEach((n, i) => u3(n, B.l.wall[i])); gl.drawArrays(gl.TRIANGLES, 0, 3);
      stage.style.setProperty('--px', cur[0].toFixed(3)); stage.style.setProperty('--py', cur[1].toFixed(3)); if (!hold && !paused && N > 1 && now > auto && kk >= 1) { auto = now + 7600; show((at + 1) % N); }
    };
    const host = stage.closest('.hero') || stage; host.addEventListener('pointermove', e => { if (e.pointerType === 'touch') return; const r = host.getBoundingClientRect(); target = [clamp((e.clientX - r.left) / r.width * 2 - 1, -1, 1), clamp((e.clientY - r.top) / r.height * 2 - 1, -1, 1)]; }, { passive: true }); host.addEventListener('pointerleave', () => (target = [0, 0]));
    addEventListener('deviceorientation', e => { if (e.gamma == null || Math.abs(e.gamma) > 60) return; target = [clamp(e.gamma / 22, -1, 1), clamp((e.beta - 45) / 26, -1, 1)]; });
    stage.addEventListener('pointerenter', () => (hold = true)); stage.addEventListener('pointerleave', () => (hold = false)); stage.addEventListener('focusin', () => (hold = true)); stage.addEventListener('focusout', () => (hold = false));
    let rt = 0; new ResizeObserver(() => { clearTimeout(rt); rt = setTimeout(async () => { size(); try { await load(A.l); await load(B.l); } catch {} }, 120); }).observe(stage);
    cv.addEventListener('webglcontextlost', e => { e.preventDefault(); still.src = looks[at].img; stage.classList.remove('live'); lp.stop(); }); const lp = loop(stage, draw, full() ? 60 : 30); setTimeout(() => looks.slice(1).forEach(l => load(l).catch(() => {})), 2500); api.live = true; return api;
  };

  /* ═════════ the film, on a sheet that bends ═════════ */
  S.film = (cv, video) => {
    if (!cv || lite()) return; const x = cv.getContext('2d'), box = cv.parentNode; let W = 0, H = 0, tilt = 0, want = 0, d = 1, N = 64;
    const size = () => { d = Math.min(1.5, devicePixelRatio || 1); W = box.clientWidth; H = box.clientHeight; N = Math.round(W / 4); cv.width = Math.round(W * d); cv.height = Math.round(H * d); x.setTransform(d, 0, 0, d, 0, 0); }; size(); new ResizeObserver(size).observe(box);
    box.addEventListener('pointermove', e => { const r = box.getBoundingClientRect(); want = ((e.clientX - r.left) / r.width - 0.5) * 0.5; }, { passive: true }); box.addEventListener('pointerleave', () => (want = 0));
    loop(box, (now, dt) => {
      if (video.readyState < 2) return; box.classList.add('live'); const r = box.getBoundingClientRect(), v = clamp((r.top + r.height / 2 - innerHeight / 2) / innerHeight, -1, 1), arc = 1.15 + Math.abs(v) * 1.1; tilt += (want + v * 0.25 - tilt) * Math.min(1, dt * 4);
      const vw = video.videoWidth, vh = video.videoHeight, ar = W * 0.94 / (H * 0.86), sw = vw, shh = Math.min(vh, vw / ar), sy = (vh - shh) * 0.42; x.clearRect(0, 0, W, H);
      const D = 2.4, R = 1 / arc, pts = []; for (let i = 0; i <= N; i++) { const a = (i / N - 0.5) * arc + tilt * 0.35, z = R * (1 - Math.cos(a)), X = R * Math.sin(a), p = D / (D - z * 1.5); pts.push([W / 2 + X * W * 0.94 * p, p, a]); } const c0 = pts[N >> 1][0] - W / 2; for (const q of pts) q[0] = Math.round((q[0] - c0) * d) / d;
      for (let i = 0; i < N; i++) { const [x0, p0, a0] = pts[i], [x1, p1] = pts[i + 1], h = H * 0.80 * (p0 + p1) / 2; if (x1 <= x0) continue; x.drawImage(video, sw * i / N, sy, sw / N, shh, x0, (H - h) / 2, x1 - x0, h); const sd = Math.sin(a0 - 0.35); x.fillStyle = sd > 0 ? `rgba(4,8,22,${(sd * 0.62).toFixed(3)})` : `rgba(255,236,196,${(-sd * 0.13).toFixed(3)})`; x.fillRect(x0, (H - h) / 2, x1 - x0, h); }
    }, full() ? 60 : 30);
  };

  /* ═════════ the long exposure ═════════ */
  S.exposure = root => {
    if (!root) return; const back = root.querySelector('.lx-back'), front = root.querySelector('.lx-front'); if (!back || !front) return;
    const b = back.getContext('2d'), f = front.getContext('2d'); let W = 0, H = 0, cx = 0, cy = 0, q = 11; const rnd = () => (q = (q * 16807) % 2147483647) / 2147483647, COL = ['255,196,92', '255,226,160', '255,142,58', '240,236,226', '212,175,55'];
    const T = Array.from({ length: 26 }, (_, i) => ({ r: 0.34 + 0.66 * Math.pow(rnd(), 0.8), y: (rnd() - 0.5) * 0.10, s: (0.16 + rnd() * 0.42) * (rnd() < 0.18 ? -1 : 1), a: rnd() * 6.28, l: 0.8 + rnd() * 3.4, w: 0.6 + rnd() * 1.9, c: COL[(rnd() * COL.length) | 0], o: 0.25 + rnd() * 0.75, n: rnd() * 6 }));
    let base = null; const size = () => { const d = Math.min(1.5, devicePixelRatio || 1); W = root.clientWidth; H = root.clientHeight; for (const c of [back, front]) { c.width = Math.round(W * d); c.height = Math.round(H * d); c.getContext('2d').setTransform(d, 0, 0, d, 0, 0); } cx = W / 2; cy = H * 0.77; base = null; };
    const RX = () => Math.min(W * 0.47, 760), K = 0.155, at = (t, a) => { const w = 1 + 0.012 * Math.sin(a * 3 + t.n); return [cx + Math.cos(a) * RX() * t.r * w, cy + t.y * 60 + Math.sin(a) * RX() * K * t.r * w]; };
    const arc = (g, t, a0, a1, w, al) => { g.beginPath(); const n = Math.max(3, Math.ceil((a1 - a0) * 18)); for (let i = 0; i <= n; i++) { const [x, y] = at(t, a0 + (a1 - a0) * i / n); if (i) g.lineTo(x, y); else g.moveTo(x, y); } g.lineWidth = w; g.strokeStyle = `rgba(${t.c},${al})`; g.stroke(); };
    const halves = (t, a0, a1, w, al) => { let a = a0; while (a < a1 - 1e-4) { const m = ((a % 6.28318) + 6.28318) % 6.28318, isF = m < 3.14159, e = Math.min(a1, a + (isF ? 3.14159 - m : 6.28318 - m) + 1e-4); arc(isF ? f : b, t, a, e, w * (isF ? 1.25 : 0.8), al); a = e; } };
    const rings = () => { base = [back, front].map(() => { const c = document.createElement('canvas'); c.width = back.width; c.height = back.height; const g = c.getContext('2d'); g.setTransform(back.width / W, 0, 0, back.width / W, 0, 0); g.globalCompositeOperation = 'lighter'; g.lineCap = 'butt'; return g; }); const [gb, gf] = base; const fl = gb.createRadialGradient(cx, cy, 0, cx, cy, RX()); fl.addColorStop(0, 'rgba(255,170,70,.34)'); fl.addColorStop(0.4, 'rgba(180,96,30,.14)'); fl.addColorStop(1, 'rgba(0,0,0,0)'); gb.save(); gb.translate(cx, cy); gb.scale(1, K * 1.15); gb.translate(-cx, -cy); gb.fillStyle = fl; gb.fillRect(0, cy - RX(), W, RX() * 2); gb.restore(); for (const t of T) for (const [w, al] of [[9, 0.018], [3.2, 0.05], [1, 0.16]]) { arc(gf, t, 0, 3.1416, t.w * w * 1.2, al * t.o); arc(gb, t, 3.1416, 6.2832, t.w * w * 0.8, al * t.o); } };
    const draw = (now, dt) => { if (!W) size(); if (!base) rings(); b.clearRect(0, 0, W, H); f.clearRect(0, 0, W, H); b.drawImage(base[0].canvas, 0, 0, W, H); f.drawImage(base[1].canvas, 0, 0, W, H); b.globalCompositeOperation = f.globalCompositeOperation = 'lighter'; for (const t of T) { t.a += t.s * dt * 2.4; const d = Math.sign(t.s), n = 5; for (let i = 0; i < n; i++) { const l0 = t.a - d * t.l * i / n, l1 = t.a - d * t.l * (i + 1) / n, k = 1 - i / n; halves(t, Math.min(l0, l1), Math.max(l0, l1), t.w * (0.7 + k * 1.1), 0.62 * k * k * t.o); } const [hx, hy] = at(t, t.a), g = Math.sin(t.a) > 0 ? f : b; for (const [r, al] of [[5.5, 0.10], [2.6, 0.30], [1.1, 0.95]]) { g.fillStyle = `rgba(${t.c},${al * t.o})`; g.beginPath(); g.arc(hx, hy, t.w * r, 0, 6.2832); g.fill(); } } b.globalCompositeOperation = f.globalCompositeOperation = 'source-over'; };
    size(); let rt = 0; new ResizeObserver(() => { clearTimeout(rt); rt = setTimeout(() => { size(); if (lite()) draw(0, 0); }, 100); }).observe(root); if (lite()) { draw(0, 0); return; } loop(root, draw, full() ? 60 : 30);
  };
})();
/* ═════════ the picture at the foot of the page: a long exposure on the home page, an engraved procession elsewhere ═════════ */
document.addEventListener('DOMContentLoaded', () => {
  const box = document.querySelector('.foot .ft-scene'); if (!box) return;
  FT.onView(box, () => { box.classList.add('grain'); box.innerHTML = '<canvas class="lx-back"></canvas><img class="lx-who" src="/assets/media/looks/grand-agbada.webp" alt="" loading="lazy"><canvas class="lx-front"></canvas>'; window.FTScene.exposure(box); }, 0);
});
