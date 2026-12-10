/* Smoke test for the The Three Seals: Light of 742 static app, using jsdom.
 * Run: node tools/smoke.js
 */
const fs = require('fs');
const path = require('path');
const { JSDOM, VirtualConsole } = require('jsdom');

const root = path.join(__dirname, '..');
const html = fs.readFileSync(path.join(root, 'index.html'), 'utf8');
const data = fs.readFileSync(path.join(root, 'js', 'data.js'), 'utf8');
const appSrc = fs.readFileSync(path.join(root, 'js', 'app.js'), 'utf8');

const errors = [];
const vc = new VirtualConsole();
vc.on('jsdomError', e => errors.push('jsdomError: ' + e.message));
vc.on('error', (...a) => errors.push('console.error: ' + a.join(' ')));

const dom = new JSDOM(html, {
  url: 'http://localhost/',
  runScripts: 'dangerously',
  virtualConsole: vc
});
const { window } = dom;
const { document } = window;

// inject data + app (resources usable would load them, but be explicit and deterministic)
window.eval(data);
window.eval(appSrc);

const wait = ms => new Promise(r => setTimeout(r, ms));
function assert(cond, msg) {
  if (!cond) { console.error('FAIL:', msg); process.exitCode = 1; }
  else console.log('ok -', msg);
}
function text(sel) { const el = document.querySelector(sel); return el ? el.textContent.trim() : null; }
function count(sel) { return document.querySelectorAll('#app ' + sel).length; }

(async () => {
  await wait(50);

  assert(window.TM_DATA && window.TM_DATA.sects.length === 24, 'data has 24 sects');
  assert(window.TM_DATA.weapons.length === 24, 'data has 24 weapons');
  assert(window.TM_DATA.heroes.length === 37, 'data has 37 heroes');
  assert(window.TM_DATA.secrets.length === 12, 'data has 12 secrets');
  assert(window.TM_DATA.wars.length === 20, 'data has 20 wars');

  // home
  assert(text('.hero-copy h1') === 'The Three Seals: Light of 742', 'home heading renders the English title');
  assert(count('.stat') === 6, 'home shows six stats');

  // encyclopedia list
  window.location.hash = '#/sekte';
  await wait(50);
  assert(count('.card') === 24, 'sekte list shows 24 cards, got ' + count('.card'));
  assert(text('.page-head h1') === 'Dua puluh empat sekte', 'sekte list title');

  window.location.hash = '#/sekte/SK01';
  await wait(50);
  assert(text('.infobox h1') === 'Perguruan Pedang Awan', 'sect detail renders');
  assert(!!document.querySelector('.related'), 'sect detail has related section');
  assert(text('.infobox dd') !== null, 'sect detail has definition list');

  // weapon, hero, secret, war
  window.location.hash = '#/senjata/SJT01';
  await wait(50);
  assert(text('.infobox h1') === 'Jian Daun Awan', 'weapon detail renders');

  window.location.hash = '#/tokoh/H22';
  await wait(50);
  assert(text('.infobox h1') === 'Shen Luhua', 'living hero detail renders');
  assert((document.querySelector('.infobox') || {}).textContent.indexOf('Qi 7') !== -1, 'living hero shows Qi level');

  window.location.hash = '#/rahasia/7';
  await wait(50);
  assert(text('.infobox h1') === 'Murid hitam pasti sukarela', 'secret detail renders');
  assert(!!document.querySelector('blockquote'), 'secret shows common belief blockquote');

  window.location.hash = '#/perang/1';
  await wait(50);
  assert(text('.infobox h1') === 'Perang Nadi Pecah', 'war detail renders');

  // search
  window.location.hash = '#/cari/' + encodeURIComponent('pei suyun');
  await wait(50);
  assert(count('.card') >= 1, 'search finds a result for "pei suyun"');

  // game: picker -> sect -> three choices -> ending
  window.location.hash = '#/jejak';
  await wait(50);
  assert(count('.start-card') === 24, 'game picker shows 24 sects, got ' + count('.start-card'));

  document.querySelector('[data-start="SK01"]').click();
  await wait(30);
  assert(text('.game-body h2') === 'S1 · Pendahuluan', 'game starts at scene 1');
  assert(text('.game-bar').indexOf('Qi 1') !== -1, 'game starts at Qi 1');

  document.querySelector('[data-choice="disiplin"]').click();
  await wait(30);
  assert(text('.game-body h2') === 'S2 · Konflik', 'game advances to scene 2');

  document.querySelector('[data-choice="formal"]').click();
  await wait(30);
  assert(text('.game-body h1, .game-body h2') === 'S3 · Rahasia', 'game advances to scene 3');

  document.querySelector('[data-choice="custody"]').click();
  await wait(30);
  assert(text('.game-body h1, .game-body h2') === 'Penjaga Piagam', 'ending renders for disiplin/custody');
  assert((text('.game-body') || '').indexOf('Rahasia yang kau bawa') !== -1, 'ending reveals a secret');
  assert((text('.game-body') || '').indexOf('Penjaga Piagam') !== -1, 'ending title present');

  // restart flow
  document.querySelector('#restart').click();
  await wait(30);
  assert(count('.start-card') === 24, 'restart returns to sect picker');

  // data completeness
  const D = window.TM_DATA;
  const has = (o, fields) => fields.every(f => String(o[f] == null ? '' : o[f]).trim() !== '');
  assert(D.sects.every(s => has(s, ['code', 'name', 'type', 'location', 'leader', 'history', 'teachings', 'conflict'])), 'all sects have complete fields');
  assert(D.weapons.every(w => has(w, ['code', 'name', 'user', 'strength', 'weakness'])), 'all weapons have complete fields');
  assert(D.heroes.every(h => has(h, ['code', 'name', 'title', 'life', 'image', 'dark'])), 'all heroes have complete fields');
  assert(D.secrets.every(s => has(s, ['num', 'title', 'belief', 'canon', 'find'])), 'all secrets have complete fields');
  assert(D.wars.every(w => has(w, ['num', 'title', 'time', 'cause', 'figures', 'result'])), 'all wars have complete fields');

  // every detail route renders without placeholder text
  const badPages = [];
  const allItems = [
    ...D.sects.map(s => ['sekte', s.code]),
    ...D.weapons.map(w => ['senjata', w.code]),
    ...D.heroes.map(h => ['tokoh', h.code]),
    ...D.secrets.map(s => ['rahasia', String(s.num)]),
    ...D.wars.map(w => ['perang', String(w.num)])
  ];
  for (const [kind, id] of allItems) {
    window.location.hash = '#/' + kind + '/' + encodeURIComponent(id);
    await wait(10);
    const body = document.body.textContent || '';
    if (!document.querySelector('.detail-grid') || /undefined|NaN/.test(body)) badPages.push(kind + '/' + id);
  }
  assert(badPages.length === 0, 'all ' + allItems.length + ' detail routes render cleanly' + (badPages.length ? ' — failed: ' + badPages.slice(0, 5).join(', ') : ''));

  // game branch: kebebasan / evidence / open -> Penghubung
  window.location.hash = '#/jejak/reset';
  await wait(30);
  document.querySelector('[data-start="SK03"]').click();
  await wait(20);
  document.querySelector('[data-choice="kebebasan"]').click();
  await wait(20);
  assert(text('.game-body h2') === 'S2 · Konflik', 'kebebasan path reaches scene 2');
  document.querySelector('[data-choice="evidence"]').click();
  await wait(20);
  document.querySelector('[data-choice="open"]').click();
  await wait(30);
  assert(text('.game-body h1, .game-body h2') === 'Penghubung', 'ending renders for kebebasan/evidence/open');
  assert((document.querySelector('.game-bar') || {}).textContent.indexOf('Reputasi +1') !== -1, 'game shows reputation total');

  // restart from a preselected route returns to the picker, not the same sect
  window.location.hash = '#/jejak/reset';
  await wait(30);
  window.location.hash = '#/jejak/SK01';
  await wait(30);
  assert(text('.game-body h2') === 'S1 · Pendahuluan', 'preselected route starts at scene 1');
  document.querySelector('[data-choice="disiplin"]').click();
  await wait(20);
  document.querySelector('[data-choice="private"]').click();
  await wait(20);
  document.querySelector('[data-choice="open"]').click();
  await wait(30);
  assert(text('.game-body h1, .game-body h2') === 'Pembuka Bukti', 'preselected route ending renders');
  document.querySelector('#restart').click();
  await wait(30);
  assert(count('.start-card') === 24, 'restart from preselected route returns to picker');

  // filters
  window.location.hash = '#/sekte';
  await wait(30);
  document.querySelector('[data-filter="hitam"]').click();
  await wait(30);
  const blackCount = D.sects.filter(s => s.type === 'hitam').length;
  assert(count('.card') === blackCount, 'type filter shows only black sects (' + blackCount + ')');

  // bad route
  window.location.hash = '#/nope';
  await wait(30);
  assert(text('h1') === 'Halaman tidak ditemukan', 'unknown route shows 404');

  if (errors.length) {
    console.error('\nConsole errors:');
    errors.forEach(e => console.error(' -', e));
    process.exitCode = 1;
  } else {
    console.log('\nNo console errors.');
  }
  console.log(process.exitCode ? '\nSMOKE TEST FAILED' : '\nSMOKE TEST PASSED');
  window.close();
})();
