(() => {
  document.addEventListener('DOMContentLoaded', async () => {
    const { $, reduced } = FT;


    /* the opening picture: three looks, each with its own wall and its own word */
    const LOOKS = [
      { id: 'grand-agbada', name: 'Grand agbada, ivory aso-oke', word: 'Owambe', img: '/assets/media/hero/grand-agbada.webp', alt: 'A man in an ivory aso-oke agbada with gold embroidery', wall: ['#4a2c0c', '#b07a2e', '#ecd09a'], h: 1.0 },
      { id: 'ankara-jumpsuit', name: 'Ankara jumpsuit, red wax print', word: 'Lagos', img: '/assets/media/hero/ankara-jumpsuit.webp', alt: 'A woman in a red ankara jumpsuit with a gold belt', wall: ['#0c2f2c', '#2c7466', '#b5dcc0'], h: 1.0 },
      { id: 'isiagu', name: 'Isiagu, red velvet and gold', word: 'Enugu', img: '/assets/media/hero/isiagu.webp', alt: 'A man in a red velvet isiagu with gold buttons on a chain', wall: ['#1d1a2c', '#5d5a78', '#e2cfc2'], h: 1.0 },
    ];
    const dots = $('#heroDots'), name = $('#demoName'); dots.innerHTML = LOOKS.map((l, i) => `<button type="button" data-l="${i}" aria-label="${FT.esc(l.name)}" aria-pressed="${!i}"></button>`).join('');
    const heroP = window.FTScene.hero($('#heroStage'), LOOKS, { onlook: (l, i) => { window.FTCraft.swap(name, FT.esc(l.name)); name.href = '/studio?template=' + l.id; [...dots.children].forEach((b, k) => b.setAttribute('aria-pressed', k === i)); } });
    /* anything that moves by itself can be stopped */
    const holdBtn = $('#heroHold'), held = v => { holdBtn.classList.toggle('on', v); holdBtn.setAttribute('aria-label', v ? 'Let the pictures change' : 'Stop the pictures changing'); }; heroP.then(h => { holdBtn.hidden = !h.live; });
    holdBtn.addEventListener('click', async () => { const v = !holdBtn.classList.contains('on'); (await heroP).pause(v); held(v); });
    dots.addEventListener('click', async e => { const b = e.target.closest('[data-l]'); if (!b) return; const h = await heroP; h.go(+b.dataset.l); if (h.live) { h.pause(true); held(true); } });

    /* gold thread follows the pointer over the concept film, which bends as it passes */
    FT.trail($('#heroTrail'), $('#filmBox')); window.FTScene.film($('#filmGl'), $('#filmBox video'));

    /* marquee */
    const star = FT.STAR;
    const names = FTApi.SAMPLE_VENDORS.map(v => v.name).concat(['Aso Ebi Atelier', 'Bogolan Studio', 'Lagos Island Fashion House']);
    const row = names.map(n => `<span>${star}${FT.esc(n)}</span>`).join('');
    $('#mq').innerHTML = FT.render.marquee === false ? row : row + row; // the scrolling version needs two copies

    /* compare demo: FLIP reorder */
    const list = $('#cmpList'), all = FTApi.SAMPLE_VENDORS.slice(0, 4);
    const els = new Map(all.map(v => [v.id, FT.vendorEl(v, { tag: 'div' })]));
    const order = by => FT.sortVendors(all, by).forEach(v => { FT.vendorFill(els.get(v.id), v, FT.vendorTags(v, all)); list.appendChild(els.get(v.id)); });
    order('match');
    FT.seg($('#cmpSeg'), by => FT.flip(() => [...list.children], () => order(by)));

    /* community: trending designs and featured designers */
    (async () => {
      const App = window.FTApp, feed = $('#homeFeed'), ds = $('#homeDesigners'); if (!App || !feed) return;
      feed.innerHTML = Array.from({ length: 5 }, () => '<div class="dcard sk"><div class="dcard-art"></div><div class="sk-l"></div></div>').join('');
      try { const r = await FTApi.discover({ sort: 'trending', limit: 12 }); feed.innerHTML = r.items.map((d, i) => App.dcard(d, { rank: i < 3 ? i + 1 : null, n: i })).join(''); App.hydrate(feed); if (!r.items.length) $('#community').hidden = true; } catch { $('#community').hidden = true; }
      try { const all = await FTApi.listDesigners({}), work = await App.workOf(), list = all.filter(p => p.open).slice(0, 3); ds.innerHTML = list.map(p => App.pcard(p, work[p.id])).join(''); const row = $('#homePeople'); if (row) row.innerHTML = window.FTCraft.people(all.slice(0, 6), Math.max(0, all.length - 6), 'Designers on Fashion Teller'); } catch { ds.innerHTML = ''; }
    })();

    await FT.ready;

    /* refine demo on the hero */
    const lines = ['Embroidery → chest and hem', 'Palette → Royal Owambe', 'Sketch: gold motif on the cuffs', 'Cloth → hand-woven aso-oke'];
    const el = $('#demoLine'), ver = $('#demoV'), st = $('#demoState'); let i = 0, v = 1;
    if (reduced) { el.textContent = lines[0]; }
    else {
      const type = (s, k = 0) => {
        if (k <= s.length) { el.textContent = s.slice(0, k); return setTimeout(() => type(s, k + 1), 30 + Math.random() * 45); }
        st.textContent = 'Saving';
        setTimeout(() => { v = v >= 5 ? 1 : v + 1; ver.textContent = 'v' + v; st.textContent = 'Saved +10 XP'; setTimeout(erase, 1600); }, 900);
      };
      const erase = () => { const s = el.textContent; if (s.length) { el.textContent = s.slice(0, -1); setTimeout(erase, 14); } else { st.textContent = 'Designing'; i = (i + 1) % lines.length; setTimeout(() => type(lines[i]), 450); } };
      setTimeout(() => type(lines[0]), 1200);
    }

    /* finale: a stitch runs across the section when it comes into view */
    const fin = $('#finale');
    FT.onView(fin, () => FT.thread($('#finaleThread'), {
      paths: [[[0.02, 0.86], [0.18, 0.8], [0.34, 0.9], [0.5, 0.82], [0.66, 0.9], [0.82, 0.8], [0.98, 0.86]], [[0.02, 0.14], [0.2, 0.2], [0.4, 0.12], [0.6, 0.2], [0.8, 0.12], [0.98, 0.18]]],
      duration: 2600, width: 1.6, light: true, glints: 0.15,
    }), 0.35);
  });
})();
