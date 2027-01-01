/**
 * Website controls on the page. An admin sets them in Admin -> Website (backend/core/site.py); this file reads them and
 * hides what is switched off, puts the admin's words and pictures in place, and shows the announcement or the closed sign.
 *
 * The last answer is kept in this browser, so a page opens as it should be at once; the fresh answer follows and is applied
 * in place. Hiding is only for show: the backend refuses whatever is switched off.
 *
 *   FTSite.data         the settings     FTSite.on('tryon')   is it on?     FTSite.ready   resolves when they are known
 *   FTSite.templates()  the templates on offer     FTSite.looks()   the opening pictures, in order
 */
(() => {
  const A = window.FTApi, E = window.FTEngine, KEY = 'ft.site', LOCALKEY = 'ft.site.local', doc = document, obj = v => v && typeof v === 'object' && !Array.isArray(v);
  const ls = { get: k => { try { return JSON.parse(localStorage.getItem(k)); } catch { return null; } }, set: (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} } };
  const yes = list => Object.fromEntries(list.map(k => [k, true]));
  const FEATURES = ['signup', 'google', 'orders', 'deposit', 'commissions', 'applications', 'publishing', 'messages', 'reviews', 'photoreal', 'contact', 'discover', 'tryon', 'bag', 'streaks'];
  const SECTIONS = ['rail', 'walk', 'phases', 'film', 'community', 'compare', 'tailors', 'audiences', 'finale'];
  const DEFAULTS = {
    maintenance: { on: false, message: '' }, announce: { on: false, text: '', label: '', link: '' }, features: yes(FEATURES),
    hero: { title: '', lead: '', cta: '', looks: [['Ilorin', 'grand-agbada'], ['Owambe', 'iro-buba'], ['Lagos', 'ankara-jumpsuit'], ['Enugu', 'isiagu']].map(([word, look]) => ({ word, look, on: true })) },
    sections: Object.fromEntries(SECTIONS.map(k => [k, { on: true, title: '' }])), hidden_templates: [],
    contact: { email: 'fashiontellerco@gmail.com', phone: '', whatsapp: '', instagram: '', tiktok: '', x: '' }, limits: { deposit_percent: window.FT_CONFIG?.payments?.depositPercent || 50, photoreal_daily: 10 },
  };
  /* the opening pictures there are: assets/media/hero/<id>.webp, and the wall each one stands in front of */
  const PICTURES = {
    'grand-agbada': { name: 'Grand agbada, ivory aso-oke', alt: 'A man in an ivory aso-oke agbada with gold embroidery', wall: ['#4a2c0c', '#b07a2e', '#ecd09a'] },
    'iro-buba': { name: 'Iro and buba, teal lace', alt: 'A woman in a teal lace buba and a wrapped iro', wall: ['#3b1420', '#a4485a', '#f2c9b4'] },
    'ankara-jumpsuit': { name: 'Ankara jumpsuit, red wax print', alt: 'A woman in a red ankara jumpsuit with a gold belt', wall: ['#0c2f2c', '#2c7466', '#b5dcc0'] },
    isiagu: { name: 'Isiagu, red velvet and gold', alt: 'A man in a red velvet isiagu with gold buttons on a chain', wall: ['#1d1a2c', '#5d5a78', '#e2cfc2'] },
  };
  const merge = (base, over) => { const out = { ...base }; for (const [k, v] of Object.entries(obj(over) ? over : {})) if (k in base) out[k] = obj(base[k]) ? merge(base[k], v) : v; return out; };
  const S = (window.FTSite = { DEFAULTS, FEATURES, SECTIONS, PICTURES, data: DEFAULTS });
  S.on = k => S.data.features[k] !== false;
  S.hidden = id => S.data.hidden_templates.includes(id);
  S.templates = () => { const l = E.TEMPLATES.filter(t => !S.hidden(t.id)); return l.length ? l : E.TEMPLATES; };
  S.looks = () => { const l = S.data.hero.looks.filter(x => x.on && PICTURES[x.look]); return (l.length ? l : DEFAULTS.hero.looks).map(x => ({ id: x.look, word: x.word, img: `/assets/media/hero/${x.look}.webp`, h: 1, ...PICTURES[x.look] })); };

  /* ───── what disappears with each switch ───── */
  const HIDE = {
    signup: '.auth-tabs [data-mode="up"]',
    deposit: '.planopt[data-v="deposit"]',
    commissions: 'a[href^="/designers"],.hirebox,#homeDesigners,#community .band-head:has([href="/designers"])',
    applications: '#apply,a[href$="#apply"]',
    publishing: '#publish',
    messages: 'a[href^="/messages"],[data-msg]',
    contact: '#contact,a[href$="#contact"]',
    discover: 'a[href^="/discover"],#homeFeed,#community .band-head:has([href="/discover"])',
    tryon: 'a[href^="/try-on"]',
    bag: '.bagbtn,.rail [data-add],.rail .sz,#rpSize,.walk [data-add],.walk [data-all],.walk .sz',
    streaks: '.streak,a[href*="challenge=1"],#daily,#gRoot,.hero-try>.muted',
  };
  const PAGES = { 'try-on': 'tryon', tryon: 'tryon', discover: 'discover', designers: 'commissions', messages: 'messages' };
  const OPEN = ['admin', 'signin', 'confirmed', 'legal'];                                     // pages that stay up while the site is closed
  const FULL = ['welcome', 'studio', 'tryon', 'messages', 'design'];                        // full-height screens: no announcement over them
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const sheet = doc.createElement('style'); doc.head.appendChild(sheet);
  const text = (el, t) => {                                                      // a headline may already have been cut into words (site.js)
    if (!el || !t || el.dataset.said === t) return; el.dataset.said = t; const cut = el.classList.contains('ready');
    el.innerHTML = esc(t).replace(/\n/g, '<br>'); if (cut) window.FT?.split?.(el);
  };
  const box = (id, html, before) => { let b = doc.getElementById(id); if (!html) { b?.remove(); return; } if (!b) { b = doc.createElement('div'); b.id = id; before.parentNode.insertBefore(b, before); } if (b.dataset.h !== html) { b.dataset.h = html; b.innerHTML = html; } return b; };
  const safe = l => /^(\/(?![/\\])|https:\/\/)[^\s"<>\\]*$/.test(l || '');

  S.apply = () => {
    const d = S.data, page = doc.body.dataset.page, main = doc.getElementById('main'), nav = doc.querySelector('.nav'), admin = A.me()?.role === 'admin', rules = [];
    for (const k of Object.keys(HIDE)) if (!S.on(k)) rules.push(HIDE[k]);
    for (const k of SECTIONS) if (d.sections[k].on === false) { rules.push(`[data-sec="${k}"]`); if (k === 'rail') rules.push('a[href="/#rail"]'); }
    for (const id of d.hidden_templates) if (/^[a-z0-9-]+$/.test(id)) rules.push(`a[href$="template=${id}"]:not(#demoName)`);
    const closed = d.maintenance.on && !admin && !OPEN.includes(page), off = !closed && PAGES[page] && !S.on(PAGES[page]);
    if (closed || off) rules.push('#main'); if (closed) rules.push('.nav-links,.nav-end,.tabbar,.foot,.menu');
    sheet.textContent = rules.map(r => `${r}{display:none!important}`).join('\n');          // one rule each: a browser that cannot read one still obeys the rest
    if (main) box('siteOff', closed ? `<h1 class="h2">We will be right back</h1><p class="body">${esc(d.maintenance.message || 'Fashion Teller is closed for a short while. Please come back soon.')}</p><p class="small muted">Questions? <a href="mailto:${esc(d.contact.email)}">${esc(d.contact.email)}</a> · <a href="/signin?next=/admin">Staff sign in</a></p>`
      : off ? '<h1 class="h2">This page is taking a break</h1><p class="body">It is switched off for now. Everything else is open.</p><p><a class="btn gold" href="/studio">Open the studio</a></p>' : '', main);
    if (nav) {
      const a = d.announce, gone = (() => { try { return sessionStorage.getItem('ft.bar') === a.text; } catch { return false; } })();
      box('siteBar', d.maintenance.on && admin ? '<p><b>The site is closed to visitors.</b> Only admins see it. <a href="/admin#website">Open it again</a></p>'
        : !closed && a.on && a.text && !gone && !FULL.includes(page) ? `<p>${esc(a.text)}${a.link && safe(a.link) ? ` <a href="${esc(a.link)}">${esc(a.label || 'See more')}</a>` : ''}</p><button type="button" data-barx aria-label="Close this announcement">×</button>` : '', nav);
    }
    if (page === 'home') {
      text(doc.querySelector('.hero-h'), d.hero.title); text(doc.querySelector('.hero .lead'), d.hero.lead); text(doc.querySelector('.hero-cta .gold'), d.hero.cta);
      for (const k of SECTIONS) text(doc.querySelector(`[data-sec="${k}"] h2`), d.sections[k].title);
    }
    const c = d.contact, list = doc.getElementById('ftContact'), digits = s => s.replace(/\D/g, '');
    if (list) list.innerHTML = [c.email && ['mailto:' + c.email, 'Email us'], c.phone && ['tel:+' + digits(c.phone), c.phone], c.whatsapp && ['https://wa.me/' + digits(c.whatsapp), 'WhatsApp'],
      c.instagram && ['https://www.instagram.com/' + c.instagram, 'Instagram'], c.tiktok && ['https://www.tiktok.com/@' + c.tiktok, 'TikTok'], c.x && ['https://x.com/' + c.x, 'X']].filter(Boolean)
      .map(([h, l]) => `<li><a href="${esc(h)}"${h.startsWith('https') ? ' target="_blank" rel="noopener"' : ''}>${esc(l)}</a></li>`).join('');
    doc.querySelectorAll('.legal a[href^="mailto:"]').forEach(a => { a.href = 'mailto:' + c.email; a.textContent = c.email; });
  };
  S.set = (site, keep = true) => { S.data = merge(DEFAULTS, site); if (keep && !A.local) ls.set(KEY, S.data); S.apply(); };
  doc.addEventListener('click', e => { if (!e.target.closest('[data-barx]')) return; try { sessionStorage.setItem('ft.bar', S.data.announce.text); } catch {} S.apply(); });
  doc.addEventListener('ft:auth', () => S.apply());

  const known = ls.get(A.local ? LOCALKEY : KEY); if (known) S.data = merge(DEFAULTS, known);
  S.apply();
  const fresh = A.local ? Promise.resolve() : A.features().then(f => { if (f.site) S.set(f.site); }).catch(() => {});
  S.ready = known || A.local ? Promise.resolve() : Promise.race([fresh, new Promise(r => setTimeout(r, 1500))]);
  A.onChange?.(() => S.apply());

  /* built-in mode has no backend: the same two calls, kept in this browser */
  if (A.local) {
    A.adminSite = async () => ({ site: S.data });
    A.adminSaveSite = async body => {
      const now = ls.get(LOCALKEY) || {}; if (body.reset) delete now[body.reset];
      for (const [g, v] of Object.entries(body)) if (g !== 'reset') now[g] = obj(v) ? merge(merge(DEFAULTS[g], now[g]), v) : v;
      ls.set(LOCALKEY, now); S.set(now); return { site: S.data };
    };
  }
})();
