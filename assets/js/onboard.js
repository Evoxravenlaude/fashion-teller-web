/**
 * Help for somebody new, shared by several pages:
 *   FTOnboard.tour('studio' | 'workshop')   the walkthrough: one thing at a time, lit up, in a few words
 *   FTOnboard.checklist(el, user, data)     what is left to set up, until it is done or put away
 *   FTOnboard.done({ welcome: true })       remember it on the account, so it is not shown again on another device
 * A page opens its walkthrough from ?tour=1. Anyone can take it again from the account menu.
 */
(() => {
  const O = (window.FTOnboard = {}), A = window.FTApi;
  const wantsTour = new URLSearchParams(location.search).get('tour') === '1';      // read now: the studio tidies the address as it starts
  O.done = async what => { try { const u = A.me(); if (u) await A.updateProfile({ onboarding: what }); } catch {} };

  const TOURS = {
    studio: [
      ['#stage', 'This is your design', 'Everything you change shows here straight away. Switch to 3D to turn it round.'],
      ['#bldTabs', 'Change any part of it', 'Start from a template, then move along: style, colours, fabric, collar, sleeves, and your own sketch.'],
      ['#aiBtn', 'Or just say it', 'Describe what you want in a sentence and the design sets itself up.'],
      ['#saveBtn', 'Save as you go', 'Every save is a version, so you can always go back to an earlier one.'],
      ['#stepper', 'From idea to your door', 'See it on a person, add your measurements, compare tailors, pay, and follow it being made.'],
      ['#acctBtn', 'Find it again here', 'Your designs, orders and measurements are in this menu. So is this walkthrough.'],
    ],
    workshop: [
      ['[data-tab="requests"]', 'Requests come here', 'Each one has the design, the customer’s measurements and their notes. Send your price and how many days you need.'],
      ['[data-tab="quotes"]', 'Keep track of your quotes', 'See which were accepted. The customer pays Fashion Teller first, so you never cut cloth unpaid.'],
      ['[data-tab="orders"]', 'Run your orders', 'Post a photo and a short update at each stage. Customers who can see progress do not need to call.'],
      ['[data-tab="reviews"]', 'Build your name', 'Customers rate you after delivery. Good ratings put your quotes higher.'],
      ['[data-tab="profile"]', 'Fill in your profile', 'What you make, how long you take, and a few words about your workshop. Customers read it before they choose.'],
      ['#acctBtn', 'Your account', 'Add your bank details for payouts here. You can take this walkthrough again from the same menu.'],
    ],
  };
  const seen = el => { if (!el) return false; const r = el.getBoundingClientRect(); return r.width > 4 && r.height > 4 && getComputedStyle(el).visibility !== 'hidden'; };

  O.tour = name => {
    const { $, esc } = FT, steps = (TOURS[name] || []).filter(([q]) => seen($(q))); if (!steps.length || $('.tour')) return;
    const box = document.createElement('div'), from = document.activeElement; let i = 0;
    box.className = 'tour'; box.innerHTML = '<div class="tour-hole" aria-hidden="true"></div><div class="tour-card" role="dialog" aria-modal="true" aria-labelledby="tourH" aria-describedby="tourP" tabindex="-1"></div>'; document.body.appendChild(box);
    const hole = $('.tour-hole', box), card = $('.tour-card', box);
    const place = () => {
      const r = $(steps[i][0]).getBoundingClientRect(), p = 8, W = innerWidth, H = innerHeight, x = Math.max(4, r.left - p), y = Math.max(4, r.top - p), w = Math.min(W - 4, r.right + p) - x, h = Math.min(H - 4, r.bottom + p) - y;
      hole.style.cssText = `left:${x}px;top:${y}px;width:${w}px;height:${h}px`;
      const cw = card.offsetWidth, ch = card.offsetHeight, g = 16, below = H - (y + h), side = x + w + g + cw < W - 12 ? x + w + g : x - g - cw > 12 ? x - g - cw : null;
      let cx, cy; if (below > ch + g * 2) [cx, cy] = [x + w / 2 - cw / 2, y + h + g]; else if (y > ch + g * 2) [cx, cy] = [x + w / 2 - cw / 2, y - g - ch]; else if (side != null) [cx, cy] = [side, y + h / 2 - ch / 2]; else [cx, cy] = [x + w / 2 - cw / 2, y + h - ch - g];      // a big thing: sit inside it
      card.style.left = Math.max(12, Math.min(W - cw - 12, cx)) + 'px'; card.style.top = Math.max(12, Math.min(H - ch - 12, cy)) + 'px';
    };
    const show = () => {
      const [q, h, t] = steps[i], last = i === steps.length - 1;
      card.innerHTML = `<h2 class="h4" id="tourH">${esc(h)}</h2><p id="tourP">${esc(t)}</p><div class="tour-f"><span class="small muted">${i + 1} of ${steps.length}</span><span class="row-btns">${i ? '<button class="btn ghost sm" type="button" data-b>Back</button>' : '<button class="btn ghost sm" type="button" data-x>Skip</button>'}<button class="btn ink sm" type="button" data-n>${last ? 'Done' : 'Next'}</button></span></div>`;
      $(q).scrollIntoView({ block: 'nearest', inline: 'center' }); place(); setTimeout(place, 120); $('[data-n]', card).focus({ preventScroll: true });
    };
    const end = () => { removeEventListener('resize', place); removeEventListener('scroll', place, true); document.removeEventListener('keydown', key, true); box.remove(); O.done({ [name]: true }); from?.focus?.({ preventScroll: true }); };
    const go = n => { if (n >= steps.length) return end(); i = Math.max(0, n); show(); };
    const key = e => {
      if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); end(); } else if (e.key === 'ArrowRight') { e.preventDefault(); go(i + 1); } else if (e.key === 'ArrowLeft') { e.preventDefault(); go(i - 1); }
      else if (e.key === 'Tab') { const b = [...card.querySelectorAll('button')], at = b.indexOf(document.activeElement); e.preventDefault(); b[(at + (e.shiftKey ? b.length - 1 : 1)) % b.length].focus(); }
    };
    card.addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; if (b.matches('[data-x]')) end(); else go(i + (b.matches('[data-b]') ? -1 : 1)); });
    addEventListener('resize', place); addEventListener('scroll', place, true); document.addEventListener('keydown', key, true); show(); requestAnimationFrame(() => box.classList.add('on'));
  };
  O.start = name => { if (wantsTour) FT.ready.then(() => setTimeout(() => O.tour(name), 700)); };

  /* ───── what is left to do ───── */
  O.checklist = (el, title, items, { onDismiss } = {}) => {
    const { esc } = FT, n = items.filter(x => x.done).length, u = A.me(); if (!el) return;
    if (!u || n === items.length || u.onboarding?.checklist) { el.innerHTML = ''; return; }
    el.innerHTML = `<section class="setup" aria-labelledby="setupH"><div class="setup-h"><div><h2 class="h4" id="setupH">${esc(title)}</h2><p class="muted small">${n} of ${items.length} done</p></div><button class="linkbtn" type="button" data-away>Hide this</button></div>
      <div class="setup-bar" aria-hidden="true"><i style="width:${Math.round(n / items.length * 100)}%"></i></div>
      <ol>${items.map(x => `<li class="${x.done ? 'done' : ''}"><i aria-hidden="true">${x.done ? '✓' : ''}</i><div><b>${esc(x.title)}${x.done ? '<span class="sr"> (done)</span>' : ''}</b>${x.done ? '' : `<small>${esc(x.text)}</small>`}</div>${x.done || !x.cta ? '' : x.href ? `<a class="btn ghost sm" href="${esc(x.href)}">${esc(x.cta)}</a>` : `<button class="btn ghost sm" type="button" data-do="${esc(x.do)}">${esc(x.cta)}</button>`}</li>`).join('')}</ol></section>`;
    el.onclick = async e => {
      if (e.target.closest('[data-away]')) { el.innerHTML = ''; await O.done({ checklist: true }); onDismiss?.(); }
      const b = e.target.closest('[data-do]'); if (b?.dataset.do === 'confirm') { b.disabled = true; try { await A.sendVerification(); FT.toast('Sent. Check your inbox, and the spam folder.'); } catch (x) { FT.toast(x.message); } b.disabled = false; }
    };
  };
  const confirmItem = (u, why) => ({ done: u.emailVerified, title: 'Confirm your email', text: `Open the link we sent to ${u.email}. ${why}`, cta: 'Send it again', do: 'confirm' });
  O.customerList = async el => {
    const u = A.me(); if (!u || u.role !== 'customer' || u.onboarding?.checklist) return; let m = [], d = [], f = {};
    try { [m, d, f] = await Promise.all([A.listMeasurements(), A.listDesigns(), A.features()]); } catch { return; }
    O.checklist(el, 'Getting started', [...(f.mail === 'off' ? [] : [confirmItem(u, 'It is how we reach you about orders.')]),
      { done: d.length > 0, title: 'Save your first design', text: 'Start from a template and change what you like.', cta: 'Open the studio', href: '/studio?tour=1' },
      { done: m.length > 0, title: 'Add your measurements', text: 'Once, and every order is cut to you.', cta: 'Add them', href: '/account#measurements' },
      { done: d.some(x => ['requested', 'ordered'].includes(x.status)), title: 'Ask for quotes', text: 'Verified tailors send their price and delivery time. Asking is free.', cta: 'Choose a design', href: d[0] ? '/studio?design=' + encodeURIComponent(d[0].id) : '/studio' }]);
  };
  O.tailorList = async (el, v) => {
    const u = A.me(); if (!u || u.role !== 'tailor' || u.onboarding?.checklist || ['rejected', 'suspended'].includes(v.status)) return; let acc = null, q = [], f = {};
    try { [f, acc, q] = await Promise.all([A.features(), A.payoutAccount().catch(() => null), A.myQuotes().catch(() => [])]); } catch { return; }
    O.checklist(el, 'Get your workshop ready', [{ done: true, title: 'Send your application' }, ...(f.mail === 'off' ? [] : [confirmItem(u, 'You need it before you can be paid.')]),
      { done: (v.bio || '').length > 20, title: 'Describe your workshop', text: 'Team size, what you are known for, how long you have been sewing.', cta: 'Edit profile', href: '/workshop#profile' },
      { done: !!(acc && (acc.last4 || acc.account)), title: 'Add your bank account', text: 'Payouts go here when a customer confirms delivery.', cta: 'Add it', href: '/account#payouts' },
      { done: v.status === 'verified', title: 'Get verified', text: 'We are checking your details and will email you. Nothing to do here.' },
      { done: q.length > 0, title: 'Send your first quote', text: v.status === 'verified' ? 'Open a request and name your price.' : 'Opens once you are verified.', ...(v.status === 'verified' ? { cta: 'See requests', href: '/workshop#requests' } : {}) }]);
  };
})();
