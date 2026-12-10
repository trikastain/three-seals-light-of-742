/* The Three Seals: Light of 742 — ensiklopedia dan jejak petualangan.
 * Data berasal dari window.TM_DATA (tools/parse_data.py). */
(function () {
  'use strict';

  const DATA = window.TM_DATA;
  const app = document.getElementById('app');
  const searchInput = document.getElementById('q');
  const toastEl = document.getElementById('toast');

  if (!DATA) {
    app.innerHTML = '<p class="empty">Data tidak dimuat. Pastikan js/data.js ada di sebelah app.js.</p>';
    return;
  }

  const SECTS = DATA.sects;
  const WEAPONS = DATA.weapons;
  const HEROES = DATA.heroes;
  const SECRETS = DATA.secrets;
  const WARS = DATA.wars;

  const GKEY = 'tm-jejak-v1';
  const ui = { filters: {} };
  let game = loadGame();
  let suppressingSearch = false;

  /* ---------- utilities ---------- */

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  function md(s) {
    let t = esc(s);
    t = t.replace(/`([^`]+)`/g, '<code>$1</code>');
    t = t.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
    t = t.replace(/(^|[^*])\*([^*]+)\*/g, '$1<em>$2</em>');
    return t;
  }

  function shorten(s, n) {
    s = String(s || '');
    if (s.length <= n) return s;
    return s.slice(0, n - 1).replace(/\s+\S*$/, '') + '…';
  }

  function byCode(list, code) {
    return list.find(function (x) { return x.code === code; }) || null;
  }

  function byNum(list, n) {
    const nn = Number(n);
    return list.find(function (x) { return x.num === nn; }) || null;
  }

  function typeClass(t) {
    return 'type-' + (t || '');
  }

  function typeLabel(t) {
    return t === 'putih' ? 'putih' : t === 'abu-abu' ? 'abu-abu' : t === 'hitam' ? 'hitam' : (t || 'umum');
  }

  function showToast(msg) {
    toastEl.textContent = msg;
    toastEl.classList.add('show');
    clearTimeout(showToast._t);
    showToast._t = setTimeout(function () { toastEl.classList.remove('show'); }, 2400);
  }

  function saveGame() {
    try { localStorage.setItem(GKEY, JSON.stringify(game)); } catch (e) { /* mode privat */ }
  }

  function loadGame() {
    try {
      const raw = localStorage.getItem(GKEY);
      return raw ? JSON.parse(raw) : null;
    } catch (e) { return null; }
  }

  function freshGame(sectCode) {
    return {
      sect: sectCode || null,
      qi: 1,
      rep: 0,
      path: null,
      scene: sectCode ? 's1' : 'pick',
      flags: {},
      trace: [],
      final: null
    };
  }

  function heroLife(h) {
    const m = String(h.life).match(/^(\d{3}),\s*(\d+)\s*tahun,\s*\*?\*?(\d)/);
    if (m) {
      return { living: true, birth: m[1], age: m[2], level: m[3], text: 'Lahir ' + m[1] + ' TM · ' + m[2] + ' tahun · Qi ' + m[3] };
    }
    return { living: false, text: md(h.life) };
  }

  function findHeroByName(text) {
    if (!text) return null;
    const t = String(text);
    for (var i = 0; i < HEROES.length; i++) {
      const n = HEROES[i].name;
      if (t.indexOf(n) !== -1) return HEROES[i];
    }
    return null;
  }

  function mentions(haystack, name) {
    if (!haystack || !name) return false;
    return String(haystack).toLowerCase().indexOf(String(name).toLowerCase()) !== -1;
  }

  /* ---------- card builders ---------- */

  function pad2(n) {
    return String(n).padStart(2, '0');
  }

  function artSrc(kind, item) {
    if (kind === 'sekte') return 'assets/icons/sects/' + encodeURIComponent(item.code) + '.png';
    if (kind === 'senjata') return 'assets/icons/weapons/' + encodeURIComponent(item.code) + '.png';
    if (kind === 'tokoh') return 'assets/portraits/' + encodeURIComponent(item.code) + '.png';
    if (kind === 'rahasia') return 'assets/sigils/' + pad2(item.num) + '.png';
    return 'assets/banners/W' + pad2(item.num) + '.png';
  }

  function artHTML(kind, item, cls, eager) {
    return '<img class="' + cls + '" src="' + artSrc(kind, item) + '" alt="" loading="' + (eager ? 'eager' : 'lazy') + '" decoding="async">';
  }

  function card(kind, item) {
    if (kind === 'sekte') {
      return '<a class="card ' + typeClass(item.type) + '" href="#/sekte/' + encodeURIComponent(item.code) + '">' +
        artHTML('sekte', item, 'card-art') +
        '<span class="code">' + esc(item.code) + ' · ' + esc(typeLabel(item.type)) + '</span>' +
        '<h3>' + esc(item.name) + '</h3>' +
        '<p>' + esc(shorten(item.location, 150)) + '</p>' +
        '<span class="tag">Ketua: ' + esc(shorten(item.leader, 90)) + '</span></a>';
    }
    if (kind === 'senjata') {
      return '<a class="card" href="#/senjata/' + encodeURIComponent(item.code) + '">' +
        artHTML('senjata', item, 'card-art') +
        '<span class="code">' + esc(item.code) + '</span>' +
        '<h3>' + esc(item.name) + '</h3>' +
        '<p>' + esc(shorten(item.strength, 160)) + '</p>' +
        '<span class="tag">Pemakai khas: ' + esc(shorten(item.user, 110)) + '</span></a>';
    }
    if (kind === 'tokoh') {
      const life = heroLife(item);
      return '<a class="card" href="#/tokoh/' + encodeURIComponent(item.code) + '">' +
        artHTML('tokoh', item, 'card-art') +
        '<span class="code">' + esc(item.code) + '</span>' +
        '<h3>' + esc(item.name) + '</h3>' +
        '<p>' + esc(shorten(item.title || item.image, 160)) + '</p>' +
        '<span class="tag">' + esc(life.text.replace(/<[^>]+>/g, '')) + '</span></a>';
    }
    if (kind === 'rahasia') {
      return '<a class="card" href="#/rahasia/' + item.num + '">' +
        artHTML('rahasia', item, 'card-art') +
        '<span class="code">Rahasia ' + String(item.num).padStart(2, '0') + '</span>' +
        '<h3>' + esc(item.title) + '</h3>' +
        '<p>' + esc(shorten(item.belief, 160)) + '</p>' +
        '<span class="tag">Cara menemukan ada di halaman</span></a>';
    }
    // perang
    return '<a class="card" href="#/perang/' + item.num + '">' +
      artHTML('perang', item, 'card-art') +
      '<span class="code">Perang ' + String(item.num).padStart(2, '0') + ' · ' + esc(item.time) + '</span>' +
      '<h3>' + esc(item.title) + '</h3>' +
      '<p>' + esc(shorten(item.cause, 160)) + '</p>' +
      '<span class="tag">' + esc(shorten(item.result, 120)) + '</span></a>';
  }

  function grid(items, kind) {
    return '<div class="card-grid">' + items.map(function (it) { return card(kind, it); }).join('') + '</div>';
  }

  function infoHTML(kind, item) {
    return artHTML(kind, item, kind === 'tokoh' ? 'infobox-art portrait' : 'infobox-art', true);
  }

  /* ---------- routes ---------- */

  function parseRoute() {
    const raw = location.hash.replace(/^#\/?/, '');
    const parts = raw.split('/').filter(Boolean);
    let arg = parts[1] || '';
    try { arg = decodeURIComponent(arg); } catch (e) { /* keep raw */ }
    return { view: parts[0] || 'beranda', arg: arg };
  }

  function updateNav() {
    const r = parseRoute();
    const base = r.view === 'sekte' || r.view === 'senjata' || r.view === 'tokoh' || r.view === 'rahasia' || r.view === 'perang' ? r.view : r.view;
    document.querySelectorAll('[data-nav]').forEach(function (a) {
      const key = a.getAttribute('data-nav');
      if (key === base || (key === 'beranda' && r.view === 'beranda')) {
        a.setAttribute('aria-current', 'page');
      } else {
        a.removeAttribute('aria-current');
      }
    });
  }

  function render() {
    const r = parseRoute();
    let html = '';
    switch (r.view) {
      case 'beranda':
      case '':
        html = renderHome();
        break;
      case 'sekte':
        html = r.arg ? renderDetail('sekte', r.arg) : renderList('sekte');
        break;
      case 'senjata':
        html = r.arg ? renderDetail('senjata', r.arg) : renderList('senjata');
        break;
      case 'tokoh':
        html = r.arg ? renderDetail('tokoh', r.arg) : renderList('tokoh');
        break;
      case 'rahasia':
        html = r.arg ? renderDetail('rahasia', r.arg) : renderList('rahasia');
        break;
      case 'perang':
        html = r.arg ? renderDetail('perang', r.arg) : renderList('perang');
        break;
      case 'cari':
        html = renderSearch(r.arg);
        break;
      case 'jejak':
        html = renderGame(r.arg);
        break;
      default:
        html = renderNotFound();
    }
    app.innerHTML = html;
    updateNav();
    if (location.hash.indexOf('#/cari/') === 0) {
      searchInput.value = r.arg;
    } else if (!suppressingSearch) {
      searchInput.value = '';
    }
  }

  function renderNotFound() {
    return '<div class="page-head"><p class="kicker">404</p><h1>Halaman tidak ditemukan</h1>' +
      '<p class="lede">Yang kau cari tidak ada di ensiklopedia ini, atau alamatnya berubah.</p>' +
      '<p><a class="btn" href="#/beranda">Kembali ke beranda</a></p></div>';
  }

  /* ---------- home ---------- */

  function renderHome() {
    const featuredSects = SECTS.slice(0, 3);
    const featuredSecrets = SECRETS.slice(0, 3);
    const featuredWars = WARS.slice(0, 2);
    const featuredHeroes = HEROES.filter(function (h) { return heroLife(h).living; }).slice(0, 3);

    return '' +
      '<div class="hero">' +
        '<div class="hero-copy">' +
          '<p class="kicker" style="font-size:12.5px;letter-spacing:.12em;text-transform:uppercase;color:var(--accent);margin:0 0 8px">Ensiklopedia · dunia wuxia fiksi</p>' +
          '<h1>The Three Seals: Light of 742</h1>' +
          '<p class="lead">Sebuah dunia ber-Qi, bendungan, buku utang, dan dua belas rahasia yang saling menutup. Jelajahi 24 sekte, 24 senjata, 37 tokoh, dan 20 perang — lalu ambil jejakmu sendiri di perguruan pilihanmu.</p>' +
          '<div class="hero-actions">' +
            '<a class="btn gold" href="#/jejak">Mulai Jejak Jianghu</a>' +
            '<a class="btn secondary" href="peta.html">Main Peta Strategi</a>' +
            '<a class="btn secondary" href="#/sekte">Jelajahi 24 sekte</a>' +
          '</div>' +
        '</div>' +
        '<aside class="hero-panel">' +
          '<h2>Isi ensiklopedia</h2>' +
          '<div class="stat-grid">' +
            '<div class="stat"><strong>24</strong><span>sekt utama (putih, abu-abu, hitam)</span></div>' +
            '<div class="stat"><strong>24</strong><span>jenis senjata, SJT01–SJT24</span></div>' +
            '<div class="stat"><strong>37</strong><span>tokoh: 22 sejarah (termasuk pendiri) + 15 hidup</span></div>' +
            '<div class="stat"><strong>12</strong><span>rahasia berlapis</span></div>' +
            '<div class="stat"><strong>20</strong><span>perang dan pemberontakan</span></div>' +
            '<div class="stat"><strong>7</strong><span>tingkat latihan Qi</span></div>' +
          '</div>' +
        '</aside>' +
      '</div>' +

      '<div class="section-head"><h2>Sektor pilihan</h2><span class="count">dari ' + SECTS.length + ' sekte</span></div>' +
      '<div class="picks">' +
        featuredSects.map(function (s) {
          return '<article class="pick">' + artHTML('sekte', s, 'pick-art') +
            '<span class="code">' + esc(s.code) + ' · ' + esc(typeLabel(s.type)) + '</span>' +
            '<h3><a href="#/sekte/' + esc(s.code) + '">' + esc(s.name) + '</a></h3>' +
            '<p>' + esc(shorten(s.conflict, 220)) + '</p>' +
            '<a class="pill" href="#/sekte/' + esc(s.code) + '">Buka halaman</a></article>';
        }).join('') +
      '</div>' +

      '<div class="section-head"><h2>Rahasia yang layak ditelusuri</h2><span class="count">dari ' + SECRETS.length + ' rahasia</span></div>' +
      '<div class="picks">' +
        featuredSecrets.map(function (s) {
          return '<article class="pick">' + artHTML('rahasia', s, 'pick-art') +
            '<span class="code">Rahasia ' + String(s.num).padStart(2, '0') + '</span>' +
            '<h3>' + esc(s.title) + '</h3>' +
            '<p>' + esc(shorten(s.belief, 220)) + '</p>' +
            '<a class="pill" href="#/rahasia/' + s.num + '">Buka rahasia</a></article>';
        }).join('') +
      '</div>' +

      '<div class="section-head"><h2>Perang yang meninggalkan bekas</h2><span class="count">dari ' + WARS.length + ' perang</span></div>' +
      '<div class="card-grid">' + featuredWars.map(function (w) { return card('perang', w); }).join('') + '</div>' +

      '<div class="section-head"><h2>Tokoh hidup yang membentuk jianghu</h2><span class="count">dari 15 tokoh hidup</span></div>' +
      '<div class="card-grid">' + featuredHeroes.map(function (h) { return card('tokoh', h); }).join('') + '</div>' +

      '<div class="section-head"><h2>Main</h2><span class="count">dua game</span></div>' +
      '<div class="card-grid">' +
        '<article class="pick"><span class="code">Game pendek · 3 keputusan</span>' +
          '<h3>Jejak: The Three Seals</h3>' +
          '<p>Pilih sebuah perguruan, hadapi konfliknya, dan pilih bagaimana kau menanganinya. Setiap pilihan mengubah jalan, reputasi, dan rahasia yang kau bawa. Selesai dalam beberapa menit.</p>' +
          '<p><a class="btn gold" href="#/jejak">Main Jejak</a> <a class="btn secondary" href="#/tokoh">Lihat tokoh dulu</a></p></article>' +
        '<article class="pick"><span class="code">Game strategi · 45 provinsi</span>' +
          '<h3>The Map of 742 TM</h3>' +
          '<p>Pimpin kerajaan atau kekaisaran: kelola kabupaten, kecamatan, dan desa, pajak, pasukan, diplomasi, perang, hukum, suksesi, dan simpanan.</p>' +
          '<p><a class="btn gold" href="peta.html">Main Peta</a></p></article>' +
      '</div>';
  }

  /* ---------- list ---------- */

  const LIST_META = {
    sekte: {
    kicker: 'Perguruan',
    title: 'Dua puluh empat sekte',
      lede: 'Setiap perguruan punya letak, ketua, sejarah, ajaran dan ekonomi, serta konflik yang tidak pernah benar-benar selesai.'
    },
    senjata: {
      kicker: 'Senjata',
      title: 'Dua puluh empat jenis senjata',
      lede: 'Senjata biasa yang baik lebih dapat diandalkan daripada pusaka rusak. Qi dapat disalurkan melalui senjata yang sesuai, tetapi tidak membuat kayu rapuh sanggup menahan semua tebasan.'
    },
    tokoh: {
      kicker: 'Tokoh',
      title: 'Tiga puluh tujuh tokoh',
      lede: 'Dua puluh dua tokoh sejarah (termasuk pendiri) dan lima belas tokoh hidup. Masing-masing membawa citra besar, luka batin, dan kemungkinan alur yang tidak sama.'
    },
    rahasia: {
      kicker: 'Rahasia',
      title: 'Dua belas rahasia berlapis',
      lede: 'Setiap rahasia memuat keyakinan umum, fakta kanon pengarang, dan cara menemukannya tanpa jalan pintas.'
    },
    perang: {
      kicker: 'Perang',
      title: 'Dua puluh perang dan pemberontakan',
      lede: 'Angka korban dalam babad sering dimanipulasi. “Pemenang” di sini berarti hasil politik, bukan pembenaran moral.'
    }
  };

  function renderList(kind) {
    const meta = LIST_META[kind];
    let items = [];
    if (kind === 'sekte') items = SECTS.slice();
    else if (kind === 'senjata') items = WEAPONS.slice();
    else if (kind === 'tokoh') items = HEROES.slice();
    else if (kind === 'rahasia') items = SECRETS.slice();
    else items = WARS.slice();

    const filter = ui.filters[kind] || 'semua';
    if (kind === 'sekte') items = items.filter(function (s) { return filter === 'semua' || s.type === filter; });
    else if (kind === 'tokoh') {
      items = items.filter(function (h) {
        if (filter === 'semua') return true;
        return filter === 'hidup' ? heroLife(h).living : !heroLife(h).living;
      });
    }

    let chips = '<button class="chip" data-filter="semua" aria-pressed="' + (filter === 'semua') + '">Semua</button>';
    if (kind === 'sekte') {
      ['putih', 'abu-abu', 'hitam'].forEach(function (t) {
        chips += '<button class="chip" data-filter="' + t + '" aria-pressed="' + (filter === t) + '">' + t + '</button>';
      });
    } else if (kind === 'tokoh') {
      chips += '<button class="chip" data-filter="hidup" aria-pressed="' + (filter === 'hidup') + '">Tokoh hidup</button>';
      chips += '<button class="chip" data-filter="sejarah" aria-pressed="' + (filter === 'sejarah') + '">Tokoh sejarah</button>';
    }

    return '' +
      '<div class="page-head">' +
        '<p class="kicker">' + esc(meta.kicker) + '</p>' +
        '<h1>' + esc(meta.title) + '</h1>' +
        '<p class="lede">' + esc(meta.lede) + '</p>' +
      '</div>' +
      '<div class="toolbar">' + chips +
        '<span class="spacer"></span>' +
        '<span class="result-count">' + items.length + ' entri</span>' +
      '</div>' +
      (items.length ? grid(items, kind) : '<p class="empty">Tidak ada entri untuk filter ini.</p>');
  }

  /* ---------- detail ---------- */

  function renderDetail(kind, id) {
    let item = null;
    if (kind === 'sekte') item = byCode(SECTS, id);
    else if (kind === 'senjata') item = byCode(WEAPONS, id);
    else if (kind === 'tokoh') item = byCode(HEROES, id);
    else if (kind === 'rahasia') item = byNum(SECRETS, id);
    else if (kind === 'perang') item = byNum(WARS, id);
    if (!item) return renderNotFound();

    const crumb = { sekte: 'Sekte', senjata: 'Senjata', tokoh: 'Tokoh', rahasia: 'Rahasia', perang: 'Perang' }[kind];
    let body = '';
    const related = [];

    if (kind === 'sekte') {
      const leaderHero = findHeroByName(item.leader);
      if (leaderHero) related.push({ kind: 'tokoh', item: leaderHero });
      SECTS.filter(function (s) { return s.type === item.type && s.code !== item.code; }).slice(0, 2).forEach(function (s) {
        related.push({ kind: 'sekte', item: s });
      });
      body =
        '<aside class="infobox">' + infoHTML(kind, item) +
          '<span class="code">' + esc(item.code) + '</span>' +
          '<span class="type-badge ' + typeClass(item.type) + '">' + esc(typeLabel(item.type)) + '</span>' +
          '<h1 class="infobox-title">' + esc(item.name) + '</h1>' +
          '<dl>' +
            '<dt>Ketua</dt><dd>' + md(item.leader) + '</dd>' +
            '<dt>Letak</dt><dd>' + md(item.location) + '</dd>' +
          '</dl>' +
        '</aside>' +
        '<div class="prose">' +
          '<h2>Sejarah</h2><p>' + md(item.history) + '</p>' +
          '<h3>Ajaran dan ekonomi</h3><p>' + md(item.teachings) + '</p>' +
          '<h3>Konflik</h3><p>' + md(item.conflict) + '</p>' +
          '<p><a class="btn gold" href="#/jejak/' + encodeURIComponent(item.code) + '">Mulai Jejak di perguruan ini</a></p>' +
        '</div>';

    } else if (kind === 'senjata') {
      const relatedSects = SECTS.filter(function (s) { return item.user.indexOf(s.name) !== -1; }).slice(0, 2).map(function (s) {
        return { kind: 'sekte', item: s };
      });
      body =
        '<aside class="infobox">' + infoHTML(kind, item) +
          '<span class="code">' + esc(item.code) + '</span>' +
          '<h1 class="infobox-title">' + esc(item.name) + '</h1>' +
          '<dl>' +
            '<dt>Pemakai khas</dt><dd>' + md(item.user) + '</dd>' +
            '<dt>Kelebihan</dt><dd>' + md(item.strength) + '</dd>' +
            '<dt>Kelemahan</dt><dd>' + md(item.weakness) + '</dd>' +
          '</dl>' +
        '</aside>' +
        '<div class="prose">' +
          '<h2>Senjata ini</h2><p>' + md(item.strength) + '</p>' +
          '<h3>Kelemahan dan nilai cerita</h3><p>' + md(item.weakness) + '</p>' +
          '<div class="pill-row"><a class="pill" href="#/senjata">← Semua senjata</a></div>' +
        '</div>';

    } else if (kind === 'tokoh') {
      const life = heroLife(item);
      WARS.forEach(function (w) {
        if (mentions(w.cause, item.name) || mentions(w.figures, item.name) || mentions(w.result, item.name)) {
          if (related.length < 4) related.push({ kind: 'perang', item: w });
        }
      });
      SECRETS.forEach(function (s) {
        if (related.length >= 6) return;
        if (mentions(s.belief, item.name) || mentions(s.canon, item.name) || mentions(s.find, item.name)) {
          related.push({ kind: 'rahasia', item: s });
        }
      });
      if (!related.length) {
        SECTS.slice(0, 2).forEach(function (s) { related.push({ kind: 'sekte', item: s }); });
      }
      body =
        '<aside class="infobox">' + infoHTML(kind, item) +
          '<span class="code">' + esc(item.code) + '</span>' +
          '<h1 class="infobox-title">' + esc(item.name) + '</h1>' +
          '<dl>' +
            '<dt>Gelar</dt><dd>' + md(item.title) + '</dd>' +
            '<dt>Masa hidup</dt><dd>' + life.text + '</dd>' +
          '</dl>' +
        '</aside>' +
        '<div class="prose">' +
          '<h2>Citra dan perbuatan besar</h2><p>' + md(item.image) + '</p>' +
          '<h3>Sisi gelap, keterbatasan, dan warisan</h3><p>' + md(item.dark) + '</p>' +
        '</div>';

    } else if (kind === 'rahasia') {
      body =
        '<aside class="infobox">' + infoHTML(kind, item) +
          '<span class="code">Rahasia ' + String(item.num).padStart(2, '0') + '</span>' +
          '<h1 class="infobox-title">' + esc(item.title) + '</h1>' +
          '<dl>' +
            '<dt>Keyakinan umum</dt><dd>' + md(item.belief) + '</dd>' +
            '<dt>Fakta kanon</dt><dd>' + md(item.canon) + '</dd>' +
            '<dt>Cara menemukan</dt><dd>' + md(item.find) + '</dd>' +
          '</dl>' +
        '</aside>' +
        '<div class="prose">' +
          '<h2>Keyakinan umum</h2><blockquote>' + md(item.belief) + '</blockquote>' +
          '<h2>Fakta kanon pengarang</h2><p>' + md(item.canon) + '</p>' +
          '<h2>Cara menemukan tanpa jalan pintas</h2><p>' + md(item.find) + '</p>' +
        '</div>';

    } else if (kind === 'perang') {
      body =
        '<aside class="infobox">' + infoHTML(kind, item) +
          '<span class="code">Perang ' + String(item.num).padStart(2, '0') + '</span>' +
          '<h1 class="infobox-title">' + esc(item.title) + '</h1>' +
          '<dl>' +
            '<dt>Waktu</dt><dd>' + md(item.time) + '</dd>' +
            '<dt>Penyebab dan pihak</dt><dd>' + md(item.cause) + '</dd>' +
            '<dt>Tokoh penentu</dt><dd>' + md(item.figures) + '</dd>' +
            '<dt>Hasil dan bekas luka</dt><dd>' + md(item.result) + '</dd>' +
          '</dl>' +
        '</aside>' +
        '<div class="prose">' +
          '<h2>Penyebab dan pihak</h2><p>' + md(item.cause) + '</p>' +
          '<h3>Tokoh serta peristiwa penentu</h3><p>' + md(item.figures) + '</p>' +
          '<h3>Hasil dan bekas luka</h3><p>' + md(item.result) + '</p>' +
        '</div>';
    }

    if (kind === 'senjata') {
      SECTS.filter(function (s) { return item.user.indexOf(s.name) !== -1; }).slice(0, 2).forEach(function (s) {
        related.push({ kind: 'sekte', item: s });
      });
    } else if (kind === 'rahasia') {
      WARS.slice(0, 3).forEach(function (w) { related.push({ kind: 'perang', item: w }); });
    } else if (kind === 'perang') {
      HEROES.filter(function (h) { return mentions(item.figures, h.name) || mentions(item.cause, h.name); }).slice(0, 3).forEach(function (h) {
        related.push({ kind: 'tokoh', item: h });
      });
      if (!related.length) WARS.slice(0, 2).forEach(function (w) { related.push({ kind: 'perang', item: w }); });
    }

    const relHtml = related.length ? '<section class="related"><h3>Terkait</h3><div class="card-grid">' +
      related.map(function (r) { return card(r.kind, r.item); }).join('') + '</div></section>' : '';

    return '<nav class="breadcrumb"><a href="#/beranda">Beranda</a> › <a href="#/' + kind + '">' + esc(crumb) + '</a> › ' + esc(item.name || item.title) + '</nav>' +
      '<div class="detail-grid">' + body + '</div>' + relHtml;
  }

  /* ---------- search ---------- */

  function haystack(item, kind) {
    if (kind === 'sekte') return [item.name, item.location, item.leader, item.history, item.teachings, item.conflict].join(' ');
    if (kind === 'senjata') return [item.name, item.user, item.strength, item.weakness].join(' ');
    if (kind === 'tokoh') return [item.name, item.title, item.image, item.dark].join(' ');
    if (kind === 'rahasia') return [item.title, item.belief, item.canon, item.find].join(' ');
    return [item.title, item.time, item.cause, item.figures, item.result].join(' ');
  }

  function renderSearch(q) {
    q = String(q || '').trim();
    if (!q) return renderHome();

    const groups = [
      ['sekte', 'Sekte', SECTS],
      ['senjata', 'Senjata', WEAPONS],
      ['tokoh', 'Tokoh', HEROES],
      ['rahasia', 'Rahasia', SECRETS],
      ['perang', 'Perang', WARS]
    ];

    const blocks = [];
    let total = 0;
    groups.forEach(function (g) {
      const hits = g[2].filter(function (it) { return haystack(it, g[0]).toLowerCase().indexOf(q.toLowerCase()) !== -1; }).slice(0, 6);
      total += hits.length;
      if (!hits.length) return;
      blocks.push('<div class="section-head"><h2>' + esc(g[1]) + '</h2><span class="count">' + hits.length + ' tampilan</span></div>' + grid(hits, g[0]));
    });

    if (!total) {
      return '<div class="page-head"><p class="kicker">Pencarian</p><h1>Tidak ada hasil</h1>' +
        '<p class="lede">Tidak ada entri yang cocok dengan “' + esc(q) + '”. Coba kata umum seperti air, piagam, atau nadi.</p>' +
        '<p><a class="btn secondary" href="#/beranda">Kembali ke beranda</a></p></div>';
    }

    return '<div class="page-head"><p class="kicker">Pencarian</p><h1>Hasil untuk “' + esc(q) + '”</h1>' +
      '<p class="lede">' + total + ' entri ditemukan. Pilih satu untuk membaca.</p></div>' +
      blocks.join('');
  }

  /* ---------- game ---------- */

  const ENDINGS = {
    charter: {
      title: 'Penjaga Piagam',
      text: 'Kau tidak menang perdebatan ini dengan pedang atau dengan janji. Kau menjaga agar piagam, pemilik air, dan warga tetap punya suara. Perguruan kehilangan beberapa murid, tetapi mendapat seorang penjaga yang tahu batas jabatan.'
    },
    witness: {
      title: 'Pembuka Bukti',
      text: 'Kau membuka apa yang seharusnya tertutup. Bukti itu berguna bagi banyak orang dan berbahaya bagi sebagian lagi. Kau menerima konsekuensinya, dan nama kau menjadi bagian dari arsip yang tidak bisa lagi direkonstruksi.'
    },
    balancer: {
      title: 'Penimbang',
      text: 'Kau mengambil jalan tengah yang tidak estetis: memastikan tidak satu pihak memenangi semua, dan tidak satu pihak kehilangan segalanya. Gajah biasa menyebut pendekatannya “uang dan waktu”, padahal itu cara kerja kesetaraan yang jujur.'
    },
    bridge: {
      title: 'Penghubung',
      text: 'Kau berdiri di antara dua pihak yang tidak saling percaya. Kau membuka jalur komunikasi, menukar jaminan, dan menunda keputusan yang mematikan. Jianghu membutuhkan lebih banyak orang seperti itu, meski tak pernah diberi gelar.'
    }
  };

  const GAME_COPY = {
    s1: {
      title: 'S1 · Pendahuluan',
      text: 'Anda tiba di {location} dengan satu carry dan banyak pertanyaan. Ketua perguruan itu: {leader} Konflik di sini sudah lama berjalan, dan tidak ada yang datang ke sini tanpa alasan.'
    },
    s2: {
      title: 'S2 · Konflik',
      text: 'Konflik ini bukan urusan perguruan semata. {conflict}'
    },
    s3: {
      title: 'S3 · Rahasia',
      text: 'Kau telah sampai ke bagian yang tidak bisa ditawar: rahasia di balik konflik ini. {secret} Ini bukan jalan pintas; ini yang kau temukan setelah bertahan.'
    }
  };

  function secretForSect(sect) {
    if (sect.type === 'putih') return SECRETS.find(function (s) { return s.num === 7; });
    if (sect.type === 'abu-abu') return SECRETS.find(function (s) { return s.num === 11; });
    return SECRETS.find(function (s) { return s.num === 2; });
  }

  function pathLabel(p) {
    return p === 'disiplin' ? 'Disiplin perguruan' : p === 'kebebasan' ? 'Jalan sendiri' : 'Belum memilih';
  }

  function renderGame(preselect) {
    if (preselect === 'reset') {
      game = freshGame(null);
      saveGame();
      history.replaceState(null, '', location.pathname + '#/jejak');
      return renderPicker();
    }
    if (!game) {
      game = freshGame(preselect || null);
      saveGame();
    } else if (preselect && game.sect !== preselect) {
      game = freshGame(preselect);
      saveGame();
    } else if (game.scene === 'pick' && preselect) {
      game = freshGame(preselect);
      saveGame();
    }
    if (game.scene === 'end') return renderEnd();
    if (game.scene === 's1' || game.scene === 's2' || game.scene === 's3') return renderScene();

    return renderPicker();
  }

  function renderPicker() {
    const filter = ui.filters.jejak || 'semua';
    const list = SECTS.filter(function (s) { return filter === 'semua' || s.type === filter; });
    const chips = '<button class="chip" data-jfilter="semua" aria-pressed="' + (filter === 'semua') + '">Semua</button>' +
      ['putih', 'abu-abu', 'hitam'].map(function (t) {
        return '<button class="chip" data-jfilter="' + t + '" aria-pressed="' + (filter === t) + '">' + t + '</button>';
      }).join('');

    return '' +
      '<div class="page-head"><p class="kicker">Game pendek</p><h1>The Three Seals: Light of 742</h1>' +
      '<p class="lede">Anda adalah penguasa muda yang tiba di salah satu dari 24 perguruan. Pilih sekte, baca konfliknya, lalu pilih tiga kali. Setiap pilihan mengubah jalan, reputasi, dan rahasia yang kau bawa.</p></div>' +
      '<div class="toolbar">' + chips + '<span class="spacer"></span><span class="result-count">' + list.length + ' perguruan</span></div>' +
      '<div class="start-grid">' + list.map(function (s) {
        return '<button class="start-card" data-start="' + esc(s.code) + '">' +
          artHTML('sekte', s, 'start-art') +
          '<span class="code">' + esc(s.code) + ' · ' + esc(typeLabel(s.type)) + '</span>' +
          '<strong>' + esc(s.name) + '</strong>' +
          '<span>' + esc(shorten(s.leader, 110)) + '</span></button>';
      }).join('') + '</div>' +
      '<p class="game-help">Simpan otomatis di browser ini. Kalau mau mulai dari nol, muat ulang halaman.</p>';
  }

  function renderScene() {
    const s = byCode(SECTS, game.sect);
    if (!s) { game = freshGame(null); saveGame(); return renderPicker(); }

    if (game.scene === 's1') {
      const copy = GAME_COPY.s1.text
        .replace('{location}', md(s.location))
        .replace('{leader}', md(s.leader));
      return gameFrame(s,
        '<p class="kicker" style="color:var(--accent);font-size:12.5px;letter-spacing:.1em;text-transform:uppercase;margin:0 0 6px">Jejakmu dimulai</p>' +
        '<p><strong>' + esc(s.name) + '</strong> · ' + esc(typeLabel(s.type)) + ' · ' + esc(s.code) + '</p>' +
        '<h2>' + GAME_COPY.s1.title + '</h2>' +
        '<div class="scene-text"><p>' + copy + '</p>' +
        '<p>Ketua dan muridnya mengamati. Banyak jalan tersedia; hanya satu yang akan kau pilih.</p></div>' +
        '<div class="choice-list">' +
          '<button class="choice" data-choice="disiplin"><strong>Ikut disiplin ajaran perguruan</strong><span>Kau bertanya pada piagam, guru, dan prosedur sebelum bertindak.</span></button>' +
          '<button class="choice" data-choice="kebebasan"><strong>Menemukan jalan sendiri</strong><span>Kau menguji sendiri dan tidak menunggu izin.</span></button>' +
        '</div>'
      );
    }

    if (game.scene === 's2') {
      const copy = GAME_COPY.s2.text.replace('{conflict}', md(s.conflict));
      const choices = game.path === 'disiplin'
        ? '<button class="choice" data-choice="formal"><strong>Menuntut pembuktian di depan piagam</strong><span>Semua pihak mendengar, lalu keputusan diambil sesuai prosedur.</span></button>' +
          '<button class="choice" data-choice="private"><strong>Menyelesaikan secara privat</strong><span>Kau berbicara langsung dengan pihak yang terlibat, tanpa publik.</span></button>'
        : '<button class="choice" data-choice="evidence"><strong>Menelusuri bukti di luar jalur resmi</strong><span>Kau menguji keterangan, dokumen, dan aliran barang.</span></button>' +
          '<button class="choice" data-choice="alliance"><strong>Bekerja sama dengan pihak yang berlawanan</strong><span>Kau menjalin kesepakatan dengan yang paling tidak terduga.</span></button>';

      return gameFrame(s,
        '<p class="kicker" style="color:var(--accent);font-size:12.5px;letter-spacing:.1em;text-transform:uppercase;margin:0 0 6px">Jalan: ' + esc(pathLabel(game.path)) + '</p>' +
        '<h2>' + GAME_COPY.s2.title + '</h2>' +
        '<div class="scene-text"><p>' + copy + '</p></div>' +
        '<div class="choice-list">' + choices + '</div>'
      );
    }

    // s3
    const secret = secretForSect(s);
    const copy = GAME_COPY.s3.text
      .replace('{secret}', 'Rahasia yang relevan: <strong>' + esc(secret.title) + '</strong> — ' + md(secret.canon))
      .replace('{location}', md(s.location));
    return gameFrame(s,
      '<p class="kicker" style="color:var(--accent);font-size:12.5px;letter-spacing:.1em;text-transform:uppercase;margin:0 0 6px">Rahasia ' + String(secret.num).padStart(2, '0') + '</p>' +
      '<h2>' + GAME_COPY.s3.title + '</h2>' +
      '<div class="scene-text"><p>' + copy + '</p></div>' +
      '<div class="choice-list">' +
        '<button class="choice" data-choice="custody"><strong>Menyimpan rahasia ini untuk keselamatan bersama</strong><span>Kau menunggu waktu yang tepat dan membukanya ketika membawa manfaat.</span></button>' +
        '<button class="choice" data-choice="open"><strong>Membukanya di hadapan semua</strong><span>Kau mengambil risiko bahwa sebagian orang tidak akan bersyukur.</span></button>' +
      '</div>'
    );
  }

  function gameFrame(s, content) {
    return '<div class="game-shell">' +
      '<div class="game-art-wrap">' + artHTML('sekte', s, 'game-art', true) + '</div>' +
      '<div class="game-bar">' +
        '<span class="qipill">Qi <strong>' + game.qi + '</strong> / 7</span>' +
        '<span class="qipill">Reputasi <strong>' + (game.rep >= 0 ? '+' : '') + game.rep + '</strong></span>' +
        '<span>Jalan: <strong>' + esc(pathLabel(game.path)) + '</strong></span>' +
        '<span class="spacer"></span>' +
        '<a class="tiny" href="#/sekte/' + encodeURIComponent(s.code) + '">← Ensiklopedia</a>' +
      '</div>' +
      '<div class="game-body">' + content + '</div>' +
    '</div>';
  }

  function renderEnd() {
    const s = byCode(SECTS, game.sect);
    if (!s) { game = freshGame(null); saveGame(); return renderPicker(); }
    const ending = ENDINGS[endingKey()] || ENDINGS.balancer;
    const secret = secretForSect(s);

    const trace = game.trace.length
      ? '<ol class="small">' + game.trace.map(function (t) { return '<li>' + md(t); }).join('') + '</ol>'
      : '<p class="small">Tidak ada jejak yang tersimpan.</p>';

    return '<div class="game-shell">' +
      '<div class="game-bar"><span class="qipill">Qi <strong>' + game.qi + '</strong> / 7</span>' +
      '<span class="qipill">Reputasi <strong>' + (game.rep >= 0 ? '+' : '') + game.rep + '</strong></span>' +
      '<span>Jalan: <strong>' + esc(pathLabel(game.path)) + '</strong></span><span class="spacer"></span>' +
      '<a class="tiny" href="#/jejak/reset">Main lagi</a></div>' +
      '<div class="game-body">' +
        artHTML('sekte', s, 'game-art', true) +
        '<p class="kicker" style="color:var(--accent);font-size:12.5px;letter-spacing:.1em;text-transform:uppercase;margin:14px 0 6px">Selesai · ' + esc(s.code) + '</p>' +
        '<h1>' + esc(ending.title) + '</h1>' +
        '<div class="scene-text"><p>' + md(ending.text) + '</p></div>' +
        '<div class="game-end">' +
          '<h3>Rahasia yang kau bawa</h3>' +
          '<p><strong>' + esc(secret.title) + '</strong> — ' + md(secret.canon) + '</p>' +
          '<p><a class="pill" href="#/rahasia/' + secret.num + '">Buka halaman rahasia</a> ' +
          '<a class="pill" href="#/sekte/' + encodeURIComponent(s.code) + '">Lihat perguruan</a></p>' +
        '</div>' +
        '<h3>Jejak kau</h3>' + trace +
        '<div class="hero-actions">' +
          '<button class="btn gold" id="restart">Pilih sekte lain</button>' +
          '<a class="btn secondary" href="#/tokoh">Lihat tokoh</a>' +
        '</div>' +
      '</div></div>';
  }

  function endingKey() {
    if (game.path === 'disiplin') return game.final === 'custody' ? 'charter' : 'witness';
    return game.final === 'custody' ? 'balancer' : 'bridge';
  }

  function applyChoice(choice) {
    if (game.scene === 's1') {
      game.path = choice;
      game.scene = 's2';
      game.trace.push('Jalan: ' + pathLabel(choice));
    } else if (game.scene === 's2') {
      if (choice === 'formal') { game.rep += 1; game.qi += 1; game.flags.formal = true; }
      else if (choice === 'private') { game.rep -= 1; game.qi += 1; game.flags.private = true; }
      else if (choice === 'evidence') { game.rep += 1; game.qi += 1; game.flags.evidence = true; }
      else if (choice === 'alliance') { game.rep += 2; game.qi += 0; game.flags.alliance = true; }
      game.scene = 's3';
      game.trace.push('Konflik: ' + choice);
    } else if (game.scene === 's3') {
      game.final = choice;
      game.scene = 'end';
      game.trace.push('Rahasia: ' + choice);
    }
    game.qi = Math.min(7, game.qi);
    saveGame();
    render();
  }

  /* ---------- events ---------- */

  app.addEventListener('click', function (e) {
    const start = e.target.closest('[data-start]');
    if (start) {
      game = freshGame(start.getAttribute('data-start'));
      saveGame();
      render();
      return;
    }

    const choice = e.target.closest('[data-choice]');
    if (choice) {
      applyChoice(choice.getAttribute('data-choice'));
      return;
    }

    const filter = e.target.closest('[data-filter]');
    if (filter) {
      ui.filters[currentListKind()] = filter.getAttribute('data-filter');
      render();
      return;
    }

    const jfilter = e.target.closest('[data-jfilter]');
    if (jfilter) {
      ui.filters.jejak = jfilter.getAttribute('data-jfilter');
      render();
      return;
    }

    if (e.target.closest('#restart')) {
      game = freshGame(null);
      saveGame();
      history.replaceState(null, '', location.pathname + '#/jejak');
      render();
      return;
    }
  });

  function currentListKind() {
    const r = parseRoute();
    if (r.view === 'sekte' || r.view === 'senjata' || r.view === 'tokoh' || r.view === 'rahasia' || r.view === 'perang') return r.view;
    return 'sekte';
  }

  searchInput.addEventListener('input', function () {
    if (suppressingSearch) return;
    const q = searchInput.value;
    if (!q.trim()) {
      if (location.hash.indexOf('#/cari/') === 0) {
        history.replaceState(null, '', location.pathname + '#/beranda');
      }
      renderHome();
      return;
    }
    suppressingSearch = true;
    app.innerHTML = renderSearch(q);
    updateNav();
    suppressingSearch = false;
  });

  searchInput.addEventListener('keydown', function (e) {
    if (e.key === 'Enter') {
      const q = searchInput.value.trim();
      if (q) { location.hash = '#/cari/' + encodeURIComponent(q); searchInput.blur(); }
    }
    if (e.key === 'Escape') { searchInput.value = ''; renderHome(); }
  });

  document.addEventListener('keydown', function (e) {
    if (e.key === '/' && document.activeElement !== searchInput && !/INPUT|TEXTAREA/.test(document.activeElement.tagName)) {
      e.preventDefault();
      searchInput.focus();
    }
  });

  window.addEventListener('hashchange', function () {
    if (location.hash.indexOf('#/cari/') === 0) {
      suppressingSearch = true;
      searchInput.value = decodeURIComponent(location.hash.split('/').slice(2).join('/'));
      suppressingSearch = false;
    }
    render();
  });

  render();
})();
