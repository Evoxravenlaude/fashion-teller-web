/** The first minutes after signing up. Customers: a style, how to reach them, measurements. Tailors: the workshop, how the work runs, getting paid. */
(() => {
  document.addEventListener('DOMContentLoaded', async () => {
    const { $, $$ } = FT, A = window.FTApi, App = window.FTApp, Acc = window.FTAccount, E = window.FTEngine, O = window.FTOnboard, T = window.FTSite, esc = FT.esc;
    const root = $('#wlRoot'), raw = new URLSearchParams(location.search).get('next') || '', next = /^\/[a-z][a-z0-9\-/?=&%#._]*$/i.test(raw) ? raw : '';
    let u = await Acc.require(root, { title: 'Welcome to Fashion Teller', message: 'Sign in to finish setting up your account.' }); if (!u) return;
    if (u.role === 'admin') { location.replace('/admin'); return; }
    const first = u.name.split(' ')[0], tailor = u.role === 'tailor', f = await A.features(); let i = 0, pick = '', vendor = null;
    if (tailor) { try { vendor = await A.myVendor(); } catch {} }
    const val = (id, l, v, { req = true, type = 'text', ph = '', ac = '', max = 80, hint = '' } = {}) => `<div class="field"><label for="wl-${id}">${l}${req ? '' : ' <small class="muted">optional</small>'}</label><input id="wl-${id}" name="${id}" type="${type}" maxlength="${max}" placeholder="${esc(ph)}" autocomplete="${ac}" value="${esc(v || '')}">${hint ? `<small class="tip">${hint}</small>` : ''}</div>`;
    const countries = v => `<div class="field"><label for="wl-country">Country</label><select id="wl-country" name="country">${[...new Set([...App.COUNTRIES, v].filter(Boolean))].map(c => `<option${c === (v || 'Nigeria') ? ' selected' : ''}>${esc(c)}</option>`).join('')}</select></div>`;
    const buttons = (go = 'Continue', skip = '') => `<p class="err full" role="alert"></p><div class="wl-b full">${i ? '<button class="btn ghost" type="button" data-back>Back</button>' : '<span></span>'}<span class="row-btns">${skip ? `<button class="btn ghost" type="button" data-skip>${skip}</button>` : ''}<button class="btn gold" type="submit">${go}</button></span></div>`;
    const mailLine = () => (u.emailVerified || f.mail === 'off' ? '' : `<div class="notice gold" role="status"><b>Check your inbox.</b> We sent a link to ${esc(u.email)} to confirm it is yours. If it is not there, look in spam. <button class="linkbtn" type="button" data-resend>Send it again</button></div>`);
    const say = (h, p) => `<h1 class="h2" tabindex="-1">${h}</h1><p class="body">${p}</p>`;
    const MAKES = ['Kaftans', 'Agbada', 'Dresses', 'Suits', 'Shirts', 'Streetwear', 'Embroidery', 'Aso-oke', 'Ankara', 'Lace', 'Trousers', 'Knitwear'];

    const CUSTOMER = [
      { html: () => { const ids = ['senator', 'grand-agbada', 'iro-buba', 'ankara-flare', 'sharp-suit', 'grey-hoodie'], l = [...ids.map(E.template).filter(t => t && !T.hidden(t.id)), ...T.templates()].filter((t, k, a) => a.indexOf(t) === k).slice(0, 6);
        return `${say(`Welcome, ${esc(first)}`, 'What would you like to make first? You can change everything about it.')}<form novalidate><div class="wl-picks" role="radiogroup" aria-label="What to make first">${l.map(t => `<label><input type="radio" name="pick" value="${esc(t.id)}"${pick === t.id ? ' checked' : ''}><span class="art">${App.art(t.spec, { crop: 'template' })}</span><b>${esc(t.name)}</b></label>`).join('')}</div>${buttons('Continue', 'Not sure yet')}</form>`; },
        save: d => { pick = d.pick || ''; } },
      { html: () => `${say('Where should we reach you?', 'Tailors need your city to price delivery. Your number is only for your orders.')}<form class="form two" novalidate>${val('phone', 'Phone or WhatsApp', u.phone, { type: 'tel', ac: 'tel', max: 30, ph: '0803 000 0000' })}${val('city', 'City', u.city, { ac: 'address-level2', max: 60 })}${countries(u.country)}${buttons()}</form>`,
        save: async d => { if (d.phone.replace(/\D/g, '').length < 7) throw new Error('Enter a phone number we can reach you on.'); if (!d.city.trim()) throw new Error('Enter your city.'); u = await A.updateProfile(d); } },
      { html: () => `${say('Your measurements', 'Add them once and every order is cut to you. Start from a size if you have no tape to hand, and correct it later.')}<div id="wlM"></div><div class="wl-b"><button class="btn ghost" type="button" data-back>Back</button><button class="btn ghost" type="button" data-skip>I will do this later</button></div>`,
        on: async () => { let have = []; try { have = await A.listMeasurements(); } catch {} App.measureForm($('#wlM'), { existing: have[0] || null, compact: true, onSave: () => go(i + 1) }); $('#wlM [data-cancel]').hidden = true; if (!have.length) $('#mf-label').value = 'Me'; } },
      { end: true, html: () => `<div class="wl-end">${window.FTCraft.check('gold')}${say(`You are ready, ${esc(first)}`, 'Here is how it goes from here.')}</div><ol class="wl-path"><li><b>Design it</b><span>Change the template until it is yours.</span></li><li><b>Compare quotes</b><span>Verified tailors send a price and a delivery time.</span></li><li><b>Pay safely</b><span>We hold your money until you have the garment.</span></li><li><b>Follow it home</b><span>Updates and photos at every stage.</span></li></ol>${mailLine()}<div class="wl-b"><a class="btn ghost" href="/discover">Look around first</a><a class="btn gold" href="${esc(next || `/studio?tour=1${pick ? '&template=' + pick : ''}`)}">${next ? 'Continue' : 'Start designing'}</a></div>` },
    ];
    const fee = f.fees?.order ?? f.feePercent ?? 20;
    const TAILOR = [
      { html: () => { const v = vendor || {}, on = new Set(v.specialties || []); return `${say(vendor ? 'Your workshop details' : `Welcome, ${esc(first)}`, vendor ? 'Check that this is right. We use it to verify you.' : 'Tell us about your workshop. We check every one before it can quote, so customers know who they are buying from.')}<form class="form two" novalidate>
          ${val('workshop', 'Workshop name', v.name, { ac: 'organization' })}${val('phone', 'Phone or WhatsApp', u.phone, { type: 'tel', ac: 'tel', max: 30, ph: '0803 000 0000' })}${val('city', 'City', v.city || u.city, { ac: 'address-level2', max: 60 })}${countries(v.country || u.country)}
          <div class="field full"><span class="lbl" id="wlS">What you make</span><div class="chips" role="group" aria-labelledby="wlS">${[...new Set([...MAKES, ...on])].map(s => `<button class="chip" type="button" data-make="${esc(s)}" aria-pressed="${on.has(s)}">${esc(s)}</button>`).join('')}</div></div>
          ${val('leadMin', 'Days you usually need', v.leadMin || 7, { type: 'number', hint: 'For one ordinary outfit, from 2 to 60.' })}
          <div class="field full"><label for="wl-about">About your workshop</label><textarea id="wl-about" name="about" rows="4" maxlength="500" placeholder="How long you have been sewing, your team, a link to your work">${esc(v.bio || '')}</textarea></div>${buttons(vendor ? 'Save and continue' : 'Send application')}</form>`; },
        save: async (d, form) => {
          const specialties = $$('[data-make][aria-pressed="true"]', form).map(b => b.dataset.make), days = Number(d.leadMin);
          if (!d.workshop.trim()) throw new Error('Enter the name of your workshop.'); if (d.phone.replace(/\D/g, '').length < 7) throw new Error('Enter a phone number we can reach you on.'); if (!d.city.trim()) throw new Error('Enter the city your workshop is in.'); if (!specialties.length) throw new Error('Choose at least one thing you make.'); if (!(days >= 2 && days <= 60)) throw new Error('Enter from 2 to 60 days.');
          if (!vendor) vendor = await A.applyAsVendor({ workshop: d.workshop, name: u.name, email: u.email, phone: d.phone, city: d.city, country: d.country, specialties, about: d.about });
          vendor = await A.updateVendor({ name: d.workshop, city: d.city, country: d.country, specialties, bio: d.about, leadMin: days }); u = await A.updateProfile({ phone: d.phone, city: d.city, country: d.country });
        } },
      { html: () => `${say('How the work runs', 'Three things to know before your first order.')}<ol class="wl-path three"><li><b>You name your price</b><span>Each request has the design, the measurements and the customer’s notes. Quote what it is worth, cloth included.</span></li><li><b>The customer pays first</b><span>Fashion Teller holds the money, so you never start unpaid. Post a photo at each stage.</span></li><li><b>You are paid on delivery</b><span>When the customer confirms, your money goes to your bank. On ${FT.money(60000)} you receive <b>${FT.money(60000 - Math.round(60000 * fee / 100))}</b>; our ${esc(fee)}% is taken from it.</span></li></ol><form novalidate>${buttons('Got it')}</form>`, save: () => {} },
      { end: true, html: () => { const ok = vendor?.status === 'verified'; return `<div class="wl-end">${window.FTCraft.check('gold')}${say(ok ? `${esc(vendor.name)} is verified` : 'Application received', ok ? 'You can quote on requests now.' : `We will check ${esc(vendor?.name || 'your workshop')} and email ${esc(u.email)} when it is done.`)}</div>
          ${ok ? '' : '<ol class="wl-track"><li class="done"><b>Application sent</b></li><li class="now"><b>We check your details</b><span>We may call the number you gave.</span></li><li><b>You start quoting</b><span>You also get a verified badge to share.</span></li></ol>'}${mailLine()}<div class="wl-b"><a class="btn ghost" href="/account#payouts">Add my bank account</a><a class="btn gold" href="/workshop?tour=1">Open my workshop</a></div>`; } },
    ];
    const steps = tailor ? TAILOR : CUSTOMER;
    function show(focus = true) {
      const s = steps[i]; root.innerHTML = `<div class="wl-bar" role="img" aria-label="Step ${i + 1} of ${steps.length}">${steps.map((_, k) => `<i class="${k <= i ? 'on' : ''}"></i>`).join('')}</div><div class="wl-step">${s.html()}</div>`;
      App.hydrate?.(root); s.on?.(); if (s.end) O.done({ welcome: true }); scrollTo(0, 0); if (focus) $('h1', root)?.focus({ preventScroll: true });
    }
    const go = n => { i = Math.max(0, Math.min(steps.length - 1, n)); show(); };
    root.addEventListener('click', async e => {
      const b = e.target.closest('button'); if (!b) return;
      if (b.matches('[data-back]')) go(i - 1); else if (b.matches('[data-skip]')) go(i + 1); else if (b.matches('[data-make]')) b.setAttribute('aria-pressed', b.getAttribute('aria-pressed') !== 'true');
      else if (b.matches('[data-resend]')) { b.disabled = true; try { await A.sendVerification(); FT.toast('Sent. Check your inbox.'); } catch (x) { FT.toast(x.message); } b.disabled = false; }
    });
    root.addEventListener('submit', async e => {
      if (e.target.closest('#wlM') || e.defaultPrevented) return; e.preventDefault(); const form = e.target, err = $('.err', form), btn = $('button[type="submit"]', form); err.textContent = ''; btn.disabled = true;
      try { await steps[i].save(Object.fromEntries(new FormData(form)), form); go(i + 1); } catch (x) { err.textContent = x.message; btn.disabled = false; }
    });
    show(false);
  });
})();
