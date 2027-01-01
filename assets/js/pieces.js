/**
 * The pieces on the rail and the looks on the walk. Each piece is a studio template, so its price, delivery time and
 * the design a tailor receives all come from the engine (engine.js, catalog.js): change the template and the rail follows.
 * `spec` holds the few options where the piece on the rail differs from the template's starting point.
 */
(() => {
  const P = [
    ['olive-bomber', 'Outerwear', 'Olive Bomber', 'Nylon shell, ribbed collar, cuffs and hem', 'A zip-front jacket cut to the hip, with slant pockets and a shoulder that sits easy over a tee.'],
    ['haori', 'Outerwear', 'Charcoal Haori', 'Washed linen, straight open front', 'An open, thigh-length jacket with wide sleeves and one long band from hem to hem. It never closes.', { length: 'knee' }],
    ['classic-tee', 'Tops', 'White Tee', 'Mid-weight cotton jersey', 'Crew neck, set-in short sleeves and a straight hem. The one that goes under everything.'],
    ['grand-agbada', 'Owambe', 'Grand Agbada', 'Striped aso-oke, gold embroidery', 'The full robe, worn over a tunic and trousers. The chest carries the embroidery; the cloth does the rest.'],
    ['chinos', 'Trousers', 'Khaki Chinos', 'Cotton twill, flat front', 'Straight leg, slant pockets, a waistband that lies flat. Cut to your inseam, so no turning up.'],
    ['classic-shirt', 'Shirts', 'White Shirt', 'Cotton poplin, point collar', 'A placket, one chest pocket, barrel cuffs and a shirt-tail hem that stays tucked in.'],
    ['iro-wrapper', 'Heritage', 'Iro Wrapper', 'Wine aso-oke with a gold edge', 'The wrapped, tied skirt, woven in strips and sewn to your waist and height.'],
    ['senator', 'Heritage', 'Senator Set', 'Navy cotton, gold lattice', 'A knee-length tunic with a band collar, embroidered each side of the placket. The trousers come with it.', { embroidery: 'chest' }],
    ['adire-boubou', 'Heritage', 'Adire Boubou', 'Resist-dyed cotton, indigo', 'Rings tied and dyed into soft cotton, cut as one wide robe that moves when you do.'],
    ['grey-hoodie', 'Street', 'Grey Hoodie', 'Brushed jersey, drawcord hood', 'Drawcords, a pouch pocket, ribbed cuffs and hem. Roomy through the body.'],
    ['wide-leg', 'Trousers', 'Wide-leg Trousers', 'Ivory linen, pleated front', 'Two pleats, then a full leg all the way to the floor.'],
    ['evening-gown', 'Gala', 'Evening Gown', 'Burgundy velvet, V neckline', 'Close to the body, then released below the knee. Floor length on you, not on a size chart.', { collar: 'v' }],
    ['grey-joggers', 'Street', 'Grey Joggers', 'Brushed jersey, ribbed cuffs', 'Drawstring waist, slant pockets, a leg that tapers to the ankle.'],
    ['tank', 'Tops', 'Charcoal Tank', 'Cotton jersey, close fit', 'Sleeveless with a low scoop neck. Good alone, better under the haori.'],
  ];
  const LOOKS = [
    { id: 'weekend', by: 'him', pieces: ['olive-bomber', 'classic-tee', 'chinos'] },
    { id: 'studio', by: 'her', pieces: ['haori', 'tank', 'wide-leg'] },
    { id: 'owambe', by: 'him', pieces: ['grand-agbada', 'senator'] },
    { id: 'market', by: 'her', pieces: ['classic-shirt', 'iro-wrapper'] },
    { id: 'off-duty', by: 'him', pieces: ['grey-hoodie', 'grey-joggers'] },
    { id: 'indigo', by: 'her', pieces: ['adire-boubou'] },
  ];
  const E = window.FTEngine, SIZES = ['S', 'M', 'L', 'XL'], cap = s => s[0].toUpperCase() + s.slice(1), byId = {};
  P.forEach(([id, cat, name, material, text, over]) => {
    const t = E.TEMPLATES.find(x => x.id === id), spec = E.normalize({ ...t.spec, ...(over || {}) }), q = E.price(spec, {});
    byId[id] = { id, cat, name, material, text, spec, price: q.price, days: q.deliveryDays, colour: cap(E.colorName(spec.color)), fabric: cap(spec.fabric), img: `/assets/media/rail/${id}.webp` };
  });
  window.FTPieces = { list: P.map(p => byId[p[0]]).filter(p => !window.FTSite?.hidden(p.id)), get: id => byId[id] || null, looks: LOOKS.filter(l => !l.pieces.some(id => window.FTSite?.hidden(id))), sizes: SIZES };
})();
