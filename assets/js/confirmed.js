/** After something has been confirmed.  /confirmed?what=email   your address    /confirmed?what=workshop   your workshop, with a badge to download and share */
(() => {
  document.addEventListener('DOMContentLoaded', async () => {
    const { $ } = FT, A = window.FTApi, Acc = window.FTAccount, App = window.FTApp, esc = FT.esc, root = $('#cfRoot'), what = new URLSearchParams(location.search).get('what');
    const seal = kind => `<img class="cf-seal" src="/assets/media/mail/${kind}.png" alt="" width="160" height="160">`;
    if (what !== 'workshop') {
      let u = A.me(); if (u && !A.local) u = (await A.refreshMe()) || null; const tailor = u?.role === 'tailor', fresh = u && !u.onboarding?.welcome;
      if (u && !u.emailVerified) { root.innerHTML = App.empty(App.ICON.inbox, 'Your email is not confirmed yet', `Open the link we sent to ${esc(u.email)}.`, '<a class="btn gold" href="/account">Go to your account</a>').replace(/h2>/g, 'h1>'); return; }
      root.innerHTML = `<div class="cf">${seal('confirmed')}<h1 class="h2">Your email is confirmed</h1><p class="body">${u ? `Thank you, ${esc(u.name.split(' ')[0])}. ${tailor ? 'You can be paid to your bank account, and customers can reach you.' : 'Quotes, receipts and delivery updates will reach you at ' + esc(u.email) + '.'}` : 'Thank you. Sign in to carry on.'}</p>
        <div class="row-btns">${!u ? '<a class="btn gold" href="/signin">Sign in</a>' : u.role === 'admin' ? '<a class="btn gold" href="/admin">Open Admin</a>' : fresh ? '<a class="btn gold" href="/welcome">Finish setting up</a>' : tailor ? '<a class="btn gold" href="/workshop">Open my workshop</a>' : '<a class="btn gold" href="/studio">Open the studio</a>'}</div></div>`;
      return;
    }
    const u = await Acc.require(root, { role: 'tailor', title: 'See your verified badge', message: 'Sign in with your workshop account.' }); if (!u) return;
    let v = null; try { v = await A.myVendor(); } catch {}
    if (!v || v.status !== 'verified') { root.innerHTML = App.empty(App.ICON.tape, v ? 'Not verified yet' : 'No workshop on this account yet', v ? 'We are still checking your workshop. We will email you when it is done.' : 'Tell us about your workshop and we will check it.', `<a class="btn gold" href="${v ? '/workshop' : '/welcome'}">${v ? 'Open my workshop' : 'Set up my workshop'}</a>`).replace(/h2>/g, 'h1>'); return; }

    const SIZES = { post: ['Post', 1080, 1080, 'Instagram and Facebook'], story: ['Story', 1080, 1920, 'WhatsApp status and stories'] }, host = location.host, where = [v.city, v.country].filter(Boolean).join(', ');
    const load = src => new Promise((ok, no) => { const im = new Image(); im.onload = () => ok(im); im.onerror = no; im.src = src; });
    await Promise.all([400, 600].map(w => document.fonts.load(`${w} 60px Jost`).catch(() => {}))); const stamp = await load('/assets/media/mail/verified.png');
    /* the card: a border, the seal, the name, the place. The name shrinks and wraps until it fits. */
    const draw = (W, H) => {
      const c = document.createElement('canvas'); c.width = W; c.height = H; const x = c.getContext('2d'), m = 48; x.fillStyle = '#0A1128'; x.fillRect(0, 0, W, H); x.strokeStyle = '#D4AF37'; x.lineWidth = 6; x.strokeRect(m, m, W - m * 2, H - m * 2);
      x.textAlign = 'center'; const top = H > W ? H * 0.2 : 130, s = 250; x.drawImage(stamp, (W - s) / 2, top, s, s);
      const spaced = (t, y, size, color, w = 600) => { x.font = `${w} ${size}px Jost, sans-serif`; x.fillStyle = color; try { x.letterSpacing = size * 0.16 + 'px'; } catch {} x.fillText(t, W / 2, y); try { x.letterSpacing = '0px'; } catch {} };
      spaced('VERIFIED TAILOR', top + s + 86, 38, '#D4AF37'); let size = 112, lines; const words = v.name.split(/\s+/), room = W - m * 2 - 110;
      const wrap = () => { x.font = `600 ${size}px Jost, sans-serif`; const out = ['']; for (const w of words) { const t = (out[out.length - 1] + ' ' + w).trim(); if (x.measureText(t).width > room && out[out.length - 1]) out.push(w); else out[out.length - 1] = t; } return out; };
      for (lines = wrap(); size > 40 && (lines.length > 2 || lines.some(l => x.measureText(l).width > room)); ) { size -= 4; lines = wrap(); }
      x.fillStyle = '#fff'; x.font = `600 ${size}px Jost, sans-serif`; let y = top + s + 120 + size; for (const l of lines) { x.fillText(l, W / 2, y, room); y += size * 1.08; }
      x.font = '400 42px Jost, sans-serif'; x.fillStyle = '#C9CDD2'; x.fillText(where, W / 2, y + 8, room);
      x.font = '600 34px Jost, sans-serif'; try { x.letterSpacing = '8px'; } catch {} const fy = H - m - 62, w1 = x.measureText('FASHION  ').width, w2 = x.measureText('TELLER').width, fx = (W - w1 - w2 + 8) / 2;
      x.textAlign = 'left'; x.fillStyle = '#fff'; x.fillText('FASHION', fx, fy); x.fillStyle = '#D4AF37'; x.fillText('TELLER', fx + w1, fy); return c;
    };
    const blob = k => new Promise(r => draw(SIZES[k][1], SIZES[k][2]).toBlob(r, 'image/png')), file = k => `${v.name.replace(/[^\p{L}\p{N}]+/gu, '-').replace(/^-|-$/g, '') || 'workshop'}-verified-${k}.png`, save = (b, name) => { const a = document.createElement('a'); a.href = URL.createObjectURL(b); a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 4000); };
    const words = `${v.name} is now a verified tailor on Fashion Teller. Send me your design: https://${host}`;
    root.innerHTML = `<div class="cf two"><div>${seal('verified')}<h1 class="h2">${esc(v.name)} is verified</h1><p class="body">Customers see it beside every quote you send.${v.verifiedAt ? ` Verified on ${App.date(v.verifiedAt)}.` : ''}</p><div class="row-btns"><a class="btn gold" href="/workshop#requests">See open requests</a><a class="btn ghost" href="/workshop?tour=1">Show me round</a></div></div>
      <section class="cf-share" aria-labelledby="cfS"><h2 class="h4" id="cfS">Your badge</h2><div class="cf-cards">${Object.entries(SIZES).map(([k, [l, , , t]]) => `<figure><div class="cf-pic" data-pic="${k}"></div><figcaption><b>${l}</b><small>${t}</small></figcaption><button class="btn ghost sm" type="button" data-save="${k}">Download</button></figure>`).join('')}</div>
      <div class="row-btns">${navigator.canShare ? '<button class="btn ink" type="button" data-share>Share it</button>' : ''}<button class="btn ghost" type="button" data-words>Copy a caption</button></div></section></div>`;
    for (const k of Object.keys(SIZES)) { const c = draw(SIZES[k][1], SIZES[k][2]); c.setAttribute('role', 'img'); c.setAttribute('aria-label', `${v.name}, verified tailor, ${where}`); $(`[data-pic="${k}"]`).appendChild(c); }
    root.addEventListener('click', async e => {
      const s = e.target.closest('[data-save]'); if (s) return save(await blob(s.dataset.save), file(s.dataset.save));
      if (e.target.closest('[data-words]')) { try { await navigator.clipboard.writeText(words); FT.toast('Caption copied'); } catch { FT.toast(words); } }
      if (e.target.closest('[data-share]')) { const pic = new File([await blob('post')], file('post'), { type: 'image/png' }); try { await navigator.share(navigator.canShare({ files: [pic] }) ? { files: [pic], text: words } : { text: words }); } catch {} }
    });
  });
})();
