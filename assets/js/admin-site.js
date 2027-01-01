/**
 * Admin -> Website: everything about the public site that an admin can change without a deploy.
 * Switches save the moment they are flipped; words and pictures save with the button beside them.
 * The backend (core/site.py) checks every value and refuses whatever is switched off.
 */
(() => {
  const FEATURE = [
    ['People', [['signup', 'New accounts', 'Off: nobody new can join. Members still sign in.'], ['google', 'Google sign-in', 'The Google button on the sign-in page.'], ['applications', 'Tailor applications', 'The form for new workshops.']]],
    ['Buying', [['orders', 'New orders', 'Quote requests and new orders. Orders already placed carry on.'], ['deposit', 'Pay a deposit', 'Off: customers pay in full.'], ['commissions', 'Designers for hire', 'The Designers page and new commissions.'], ['bag', 'Bag', 'The bag, and the Add buttons on the home page.']]],
    ['Studio', [['tryon', 'Try it on', 'The camera, photo and video fitting room.'], ['photoreal', 'Photoreal pictures', 'Needs the AI service connected.'], ['streaks', 'Challenges and streaks', 'The daily challenge, XP and badges.']]],
    ['Community', [['discover', 'Discover', 'The public feed of designs.'], ['publishing', 'Publishing', 'Off: nothing new is added to Discover.'], ['messages', 'Messages', 'Between customers, tailors and designers, orders included.'], ['reviews', 'Reviews', 'New ratings after an order or a commission.'], ['contact', 'Contact form', 'On the About page.']]],
  ];
  const SECTION = { rail: 'The Rail', walk: 'The walk (complete looks)', phases: 'One order, four phases', film: 'It starts with one thread', community: 'Trending in the studio', compare: 'Compare tailors', tailors: 'For tailors', audiences: 'Who it is for', finale: 'Closing call to action' };
  let dirty = false, filter = '';

  window.FTAdminSite = async root => {
    const { $, $$ } = FT, A = window.FTApi, App = window.FTApp, E = window.FTEngine, T = window.FTSite, esc = FT.esc;
    if (dirty && root.dataset.on) return;                                        // somebody is halfway through an edit: leave it alone
    let { site } = await A.adminSite(), looks = site.hero.looks.map(x => ({ ...x }));
    const sw = (g, k, on, label, hint = '') => `<label class="swrow"><span><b>${esc(label)}</b>${hint ? `<small>${esc(hint)}</small>` : ''}</span><input type="checkbox" role="switch" class="sw" data-g="${g}" data-k="${k}"${on ? ' checked' : ''}></label>`;
    const field = (g, k, label, v, { max = 120, area = false, hint = '', ph = '', type = 'text', attrs = '' } = {}) => `<div class="field${area ? ' full' : ''}"><label for="w-${g}-${k}">${esc(label)}</label>${area ? `<textarea id="w-${g}-${k}" name="${k}" maxlength="${max}" rows="${area}" placeholder="${esc(ph)}">${esc(v ?? '')}</textarea>` : `<input id="w-${g}-${k}" name="${k}" type="${type}" maxlength="${max}" placeholder="${esc(ph)}" value="${esc(v ?? '')}" ${attrs}>`}${hint ? `<small class="tip">${esc(hint)}</small>` : ''}</div>`;
    const card = (id, title, intro, body, extra = '') => `<section class="feebox" id="ws-${id}" aria-labelledby="wh-${id}"><div class="ws-h"><div><h2 class="h4" id="wh-${id}">${title}</h2><p class="muted small">${intro}</p></div>${extra}</div>${body}</section>`;
    const form = (g, body, ok = 'Save') => `<form class="form two" data-form="${g}" novalidate>${body}<p class="err full" role="alert"></p><div class="foot-row full"><span></span><button class="btn ink" type="submit">${ok}</button></div></form>`;
    const reset = g => `<button class="btn ghost sm" type="button" data-reset="${g}">Back to original</button>`;
    const lookRows = () => looks.map((l, i) => `<li class="lookrow${l.on ? '' : ' off'}" data-i="${i}"><img src="/assets/media/hero/${esc(l.look)}.webp" alt="" width="52" height="76" loading="lazy">
        <div class="field"><label for="lw-${i}">City or word</label><input id="lw-${i}" data-word maxlength="14" value="${esc(l.word)}"></div>
        <div class="field"><label for="lp-${i}">Outfit</label><select id="lp-${i}" data-look>${Object.entries(T.PICTURES).map(([k, p]) => `<option value="${k}"${k === l.look ? ' selected' : ''}>${esc(p.name)}</option>`).join('')}</select></div>
        <div class="lr-b"><button class="btn ghost sm" type="button" data-up aria-label="Move ${esc(l.word)} earlier"${i ? '' : ' disabled'}>↑</button><button class="btn ghost sm" type="button" data-down aria-label="Move ${esc(l.word)} later"${i < looks.length - 1 ? '' : ' disabled'}>↓</button><input type="checkbox" role="switch" class="sw" data-lon aria-label="Show ${esc(l.word)}"${l.on ? ' checked' : ''}><button class="btn ghost sm" type="button" data-del aria-label="Remove ${esc(l.word)}"${looks.length > 1 ? '' : ' disabled'}>Remove</button></div></li>`).join('');
    const tpls = () => E.TEMPLATES.filter(t => !filter || (t.name + ' ' + t.tag).toLowerCase().includes(filter)).map(t => `<label class="swrow tplrow"><span class="art">${App.art(t.spec, { crop: 'template' })}</span><span><b>${esc(t.name)}</b><small>${esc(t.tag)}</small></span><input type="checkbox" role="switch" class="sw" data-tpl="${esc(t.id)}"${site.hidden_templates.includes(t.id) ? '' : ' checked'}></label>`).join('') || '<p class="muted small">No design by that name.</p>';

    root.dataset.on = '1'; dirty = false;
    root.innerHTML = `<div class="ws">
      ${card('closed', 'Open or closed', 'Close the whole site while you work on something. You and other admins still see everything.', `<div class="swgrid one">${sw('maintenance', 'on', site.maintenance.on, 'Close the site to visitors', 'Payments already under way still go through.')}</div>${form('maintenance', field('maintenance', 'message', 'What visitors read', site.maintenance.message, { area: 2, max: 240, ph: 'Fashion Teller is closed for a short while. Please come back soon.' }))}`)}
      ${card('features', 'Features', 'Each switch takes effect straight away. What is off disappears from the site, and the backend refuses it too.', FEATURE.map(([h, l]) => `<h3 class="ws-k">${h}</h3><div class="swgrid">${l.map(([k, n, t]) => sw('features', k, site.features[k] !== false, n, t)).join('')}</div>`).join(''), reset('features'))}
      ${card('cities', 'Opening pictures and cities', 'The big picture at the top of the home page. The first one shows first; each word stands behind its outfit.', `<ol class="looks" id="wsLooks">${lookRows()}</ol><p class="err" id="wsLooksErr" role="alert"></p><div class="foot-row"><button class="btn ghost" type="button" data-addlook>Add a city</button><button class="btn ink" type="button" data-savelooks>Save pictures</button></div>`)}
      ${card('words', 'Home page words', 'Leave a box empty to keep the original words.', form('hero', field('hero', 'title', 'Headline', site.hero.title, { area: 3, max: 90, ph: 'Design it.\nSee it on you.\nHave it made.', hint: 'Each line of the box is a line on the page.' }) + field('hero', 'lead', 'Introduction', site.hero.lead, { area: 3, max: 320, ph: 'Pick a template, swap the collar and sleeves…' }) + field('hero', 'cta', 'Gold button', site.hero.cta, { max: 30, ph: 'Start designing' })), reset('hero'))}
      ${card('sections', 'Home page sections', 'Turn a section off, or give it your own heading.', `<div class="secs">${Object.entries(SECTION).map(([k, n]) => `<div class="secrow">${sw('sections', k, site.sections[k].on !== false, n)}${k === 'walk' ? '' : `<input class="mini" data-sect="${k}" maxlength="90" value="${esc(site.sections[k].title)}" placeholder="Own heading" aria-label="Heading for ${esc(n)}">`}</div>`).join('')}</div>`, reset('sections'))}
      ${card('announce', 'Announcement bar', 'One line across the top of the site, for news, offers or delivery dates.', `<div class="swgrid one">${sw('announce', 'on', site.announce.on, 'Show the announcement')}</div>${form('announce', field('announce', 'text', 'Message', site.announce.text, { area: 2, max: 140, ph: 'Order by 10 March for Eid.' }) + field('announce', 'label', 'Link words', site.announce.label, { max: 30, ph: 'See the collection' }) + field('announce', 'link', 'Link', site.announce.link, { max: 200, ph: '/studio', hint: 'A page here, such as /studio, or a full https:// address.' }))}`)}
      ${card('templates', 'Designs on offer', 'Switch a design off and it leaves the studio, the fitting room and the rail. Designs people already made from it stay.', `<div class="field"><label for="wsFind">Find a design</label><input id="wsFind" type="search" placeholder="Agbada, suit, Ghana…" value="${esc(filter)}"></div><div class="swgrid tplgrid" id="wsTpl">${tpls()}</div>`, reset('hidden_templates'))}
      ${card('contact', 'Contact details', 'Shown at the foot of every page. Empty ones are left out.', form('contact', field('contact', 'email', 'Email', site.contact.email, { type: 'email' }) + field('contact', 'phone', 'Phone', site.contact.phone, { max: 30, ph: '+234 803 000 0000' }) + field('contact', 'whatsapp', 'WhatsApp', site.contact.whatsapp, { max: 30, ph: '+234 803 000 0000' }) + field('contact', 'instagram', 'Instagram username', site.contact.instagram, { max: 60 }) + field('contact', 'tiktok', 'TikTok username', site.contact.tiktok, { max: 60 }) + field('contact', 'x', 'X username', site.contact.x, { max: 60 })))}
      ${card('limits', 'Amounts', 'The platform fee is under Payouts.', form('limits', field('limits', 'deposit_percent', 'Deposit (%)', site.limits.deposit_percent, { type: 'number', attrs: 'min="10" max="90" step="1"', hint: 'From 10 to 90. Orders already placed keep the rate they had.' }) + field('limits', 'photoreal_daily', 'Photoreal pictures per person a day', site.limits.photoreal_daily, { type: 'number', attrs: 'min="0" max="100" step="1"', hint: 'Each one costs money with the AI service.' })))}
    </div>`;

    const send = async (body, said = 'Saved') => { site = (await A.adminSaveSite(body)).site; FT.toast(said); };
    const redraw = () => { $('#wsLooks', root).innerHTML = lookRows(); };
    root.oninput = e => {
      const row = e.target.closest('.lookrow'); if (row && e.target.matches('[data-word]')) { looks[+row.dataset.i].word = e.target.value; dirty = true; }
      if (e.target.closest('[data-form],[data-sect]')) dirty = true;
      if (e.target.id === 'wsFind') { filter = e.target.value.trim().toLowerCase(); $('#wsTpl', root).innerHTML = tpls(); App.hydrate?.(root); }
    };
    root.onchange = async e => {
      const el = e.target, row = el.closest('.lookrow');
      if (row) { const l = looks[+row.dataset.i]; if (el.matches('[data-look]')) l.look = el.value; if (el.matches('[data-lon]')) l.on = el.checked; dirty = true; if (!el.matches('[data-word]')) { const id = el.id, lon = el.matches('[data-lon]'), i = row.dataset.i; redraw(); (lon ? $(`[data-i="${i}"] [data-lon]`, root) : document.getElementById(id))?.focus(); } return; }
      if (el.matches('[data-sect]')) { try { await send({ sections: { [el.dataset.sect]: { title: el.value } } }, 'Heading saved'); dirty = false; } catch (x) { FT.toast(x.message); } return; }
      if (!el.matches('.sw')) return;
      const on = el.checked, { g, k, tpl } = el.dataset, name = el.closest('label').querySelector('b').textContent;
      if (g === 'maintenance' && on && !(await App.confirm('Close the site?', 'Visitors see the closed sign until you open it again.', { ok: 'Close the site', danger: true }))) { el.checked = false; return; }
      el.disabled = true;
      try { await send(tpl ? { hidden_templates: on ? site.hidden_templates.filter(x => x !== tpl) : [...site.hidden_templates, tpl] } : g === 'sections' ? { sections: { [k]: { on } } } : { [g]: { [k]: on } }, `${name}: ${on ? 'on' : 'off'}`); }
      catch (x) { el.checked = !on; FT.toast(x.message); } finally { el.disabled = false; el.focus({ preventScroll: true }); }
    };
    root.onsubmit = async e => {
      const f = e.target.closest('[data-form]'); if (!f) return; e.preventDefault();
      const g = f.dataset.form, err = $('.err', f), btn = $('button[type="submit"]', f), d = Object.fromEntries(new FormData(f)); err.textContent = ''; btn.disabled = true;
      if (g === 'limits') for (const k of Object.keys(d)) d[k] = d[k] === '' ? null : Number(d[k]);
      try { await send({ [g]: d }); dirty = false; } catch (x) { err.textContent = x.message; } finally { btn.disabled = false; }
    };
    root.onclick = async e => {
      const row = e.target.closest('.lookrow'), b = e.target.closest('button'); if (!b) return;
      if (row) {
        const i = +row.dataset.i, to = b.matches('[data-up]') ? i - 1 : b.matches('[data-down]') ? i + 1 : -1;
        if (b.matches('[data-del]')) looks.splice(i, 1); else if (to >= 0) looks.splice(to, 0, looks.splice(i, 1)[0]); else return;
        dirty = true; redraw(); $(`[data-i="${Math.min(Math.max(to, 0), looks.length - 1)}"] [data-word]`, root)?.focus(); return;
      }
      if (b.matches('[data-addlook]')) { if (looks.length >= 8) { FT.toast('Eight is the most.'); return; } looks.push({ word: '', look: Object.keys(T.PICTURES)[looks.length % 4], on: true }); dirty = true; redraw(); $(`[data-i="${looks.length - 1}"] [data-word]`, root).focus(); return; }
      if (b.matches('[data-savelooks]')) {
        const err = $('#wsLooksErr', root); err.textContent = ''; b.disabled = true;
        try { await send({ hero: { looks: looks.map(l => ({ ...l, word: l.word.trim() })) } }, 'Pictures saved'); looks = site.hero.looks.map(x => ({ ...x })); dirty = false; redraw(); } catch (x) { err.textContent = x.message; } finally { b.disabled = false; } return;
      }
      if (b.matches('[data-reset]') && (await App.confirm('Back to the original?', 'This part of the site goes back to how it was made.', { ok: 'Put it back' }))) { try { await send({ reset: b.dataset.reset }, 'Back to the original'); dirty = false; window.FTAdminSite(root); } catch (x) { FT.toast(x.message); } }
    };
    App.hydrate?.(root);
  };
})();
