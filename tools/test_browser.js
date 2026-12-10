/* Browser verification for the The Three Seals: Light of 742 static app.
 * Run: node tools/test_browser.js
 * Requires playwright-core and a Chromium binary (defaults to /usr/local/bin/chromium).
 */
const fs = require('fs');
const path = require('path');
const http = require('http');
const crypto = require('crypto');
const { chromium } = require('playwright-core');

const ROOT = path.join(__dirname, '..');
const PORT = 8123;
const URL = 'http://127.0.0.1:' + PORT + '/';

function loadData() {
  const js = fs.readFileSync(path.join(ROOT, 'js/data.js'), 'utf8');
  const sandbox = { window: {} };
  // eslint-disable-next-line no-new-func
  const fn = new Function('window', js + '\nreturn window.TM_DATA;');
  return fn(sandbox.window);
}

const DATA = loadData();

function startServer() {
  const server = http.createServer((req, res) => {
    let p = decodeURIComponent((req.url || '/').split('?')[0]);
    if (p === '/') p = '/index.html';
    const file = path.join(ROOT, p);
    if (!file.startsWith(ROOT) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) {
      res.writeHead(404, { 'content-type': 'text/plain' });
      res.end('not found');
      return;
    }
    const ext = path.extname(file).toLowerCase();
    const types = {
      '.html': 'text/html; charset=utf-8',
      '.css': 'text/css; charset=utf-8',
      '.js': 'text/javascript; charset=utf-8',
      '.png': 'image/png',
      '.ogg': 'audio/ogg',
      '.md': 'text/plain; charset=utf-8'
    };
    res.writeHead(200, { 'content-type': types[ext] || 'application/octet-stream' });
    fs.createReadStream(file).pipe(res);
  });
  return new Promise(resolve => server.listen(PORT, '127.0.0.1', () => resolve(server)));
}

(async () => {
  const server = await startServer();
  const browser = await chromium.launch({
    executablePath: process.env.CHROMIUM_PATH || '/usr/local/bin/chromium',
    headless: true,
    args: ['--no-sandbox', '--disable-dev-shm-usage']
  });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const failures = [];
  const passes = [];
  const asset404 = [];
  const consoleErrors = [];
  const pageErrors = [];
  const audioRequests = new Set();

  function ok(cond, msg) {
    if (cond) passes.push(msg);
    else failures.push(msg);
  }

  page.on('console', msg => { if (msg.type() === 'error') consoleErrors.push(msg.text()); });
  page.on('pageerror', err => pageErrors.push(String(err && err.message || err)));
  page.on('response', resp => {
    if (resp.url().includes('/assets/') && resp.status() >= 400) asset404.push(resp.status() + ' ' + resp.url());
    if (resp.url().includes('/assets/audio/')) audioRequests.add(resp.url());
  });

  async function gotoHash(hash) {
    await page.evaluate(h => { location.hash = h; }, hash);
    await page.waitForFunction(() => document.querySelector('.infobox, .hero, .page-head, .start-grid, .game-shell, #app .boot') !== null, null, { timeout: 5000 });
  }

  async function waitForImages(selector) {
    if (!selector) return;
    await page.locator(selector).first().scrollIntoViewIfNeeded().catch(() => {});
    await page.waitForFunction(sel => {
      const imgs = Array.from(document.querySelectorAll(sel));
      return imgs.length > 0 && imgs.every(i => i.complete && i.naturalWidth > 0);
    }, selector, { timeout: 10000 }).catch(() => {});
  }

  async function assertNoOverflow(label, expectH1 = true) {
    const m = await page.evaluate(() => ({
      sw: document.documentElement.scrollWidth,
      iw: window.innerWidth,
      h1: document.querySelectorAll('h1').length
    }));
    ok(m.sw <= m.iw + 1, label + ': no horizontal overflow (' + m.sw + ' <= ' + m.iw + ')');
    if (expectH1) ok(m.h1 === 1, label + ': exactly one h1 (got ' + m.h1 + ')');
  }

  try {
    await page.goto(URL, { waitUntil: 'networkidle' });
    await page.waitForFunction(() => window.TM_DATA && document.querySelector('.hero'), null, { timeout: 10000 });

    // Manifest and every referenced file must exist and decode.
    await page.addScriptTag({ path: path.join(ROOT, 'assets/manifest.js') });
    const manifest = await page.evaluate(() => window.TM_ASSETS);
    ok(!!manifest, 'asset manifest loads');
    ok(manifest.counts.sects === DATA.sects.length, 'manifest sect count matches data');
    ok(manifest.counts.weapons === DATA.weapons.length, 'manifest weapon count matches data');
    ok(manifest.counts.heroes === DATA.heroes.length, 'manifest hero count matches data');
    ok(manifest.counts.secrets === DATA.secrets.length, 'manifest secret count matches data');
    ok(manifest.counts.wars === DATA.wars.length, 'manifest war count matches data');
    ok(manifest.images.length === 1963, 'manifest lists 1963 images (' + manifest.images.length + ')');
    ok(manifest.counts.provinces === 45 && manifest.counts.kabupaten === 135 &&
       manifest.counts.kecamatan === 405 && manifest.counts.desa === 1215 &&
       manifest.counts.factions === 10, 'manifest canonical world counts (45/135/405/1215/10)');
    ok(manifest.audio.length === 23, 'manifest lists 23 audio files');
    ok(manifest.audio.filter(i => i.startsWith('audio/sfx_')).length === 20, 'manifest lists 20 SFX');

    for (const item of manifest.images) {
      const r = await page.request.get(URL + 'assets/' + item.file);
      ok(r.status() === 200, 'image 200: ' + item.file);
      if (r.status() !== 200) break;
    }
    for (const item of manifest.audio) {
      const r = await page.request.get(URL + 'assets/' + item);
      ok(r.status() === 200 && (r.headers()['content-type'] || '').includes('audio'), 'audio 200/audio: ' + item);
      if (r.status() !== 200) break;
    }

    // The 37 portraits should be distinct images, not one reused placeholder.
    const portraits = manifest.images.filter(i => i.file.startsWith('portraits/'));
    const hashes = new Set();
    for (const item of portraits) {
      const r = await page.request.get(URL + 'assets/' + item.file);
      hashes.add(crypto.createHash('sha256').update(await r.body()).digest('hex'));
    }
    ok(hashes.size === 37 && portraits.length === 37, '37 unique hero portraits (' + hashes.size + ' hashes)');

    // Home: heading, stats, images, layout.
    ok((await page.locator('.hero-copy h1').innerText()) === 'The Three Seals: Light of 742', 'home h1 is the English title');
    ok(await page.locator('.stat').count() === 6, 'home shows six stats');
    await waitForImages('.pick-art');
    ok(await page.locator('.pick-art').count() >= 3, 'home featured sect picks have art');
    await assertNoOverflow('home @1440');

    // List routes.
    const lists = [
      ['#/sekte', '.card', DATA.sects.length, 'sekte'],
      ['#/senjata', '.card', DATA.weapons.length, 'senjata'],
      ['#/tokoh', '.card', DATA.heroes.length, 'tokoh'],
      ['#/rahasia', '.card', DATA.secrets.length, 'rahasia'],
      ['#/perang', '.card', DATA.wars.length, 'perang']
    ];
    for (const [hash, sel, n, label] of lists) {
      await gotoHash(hash);
      await page.waitForFunction(s => document.querySelectorAll(s).length > 0, sel, { timeout: 5000 });
      ok(await page.locator(sel).count() === n, label + ' list shows ' + n + ' cards');
      await assertNoOverflow('list ' + label);
      await waitForImages('.card-art');
      ok(await page.locator('.card-art').first().evaluate(img => img.complete && img.naturalWidth > 0).catch(() => false), label + ' first card art decodes');
    }

    // Every detail route: one h1, infobox art decodes, no placeholder text.
    const routes = [];
    for (const s of DATA.sects) routes.push(['#/sekte/' + s.code, s.name, 'sekte']);
    for (const s of DATA.weapons) routes.push(['#/senjata/' + s.code, s.name, 'senjata']);
    for (const s of DATA.heroes) routes.push(['#/tokoh/' + s.code, s.name, 'tokoh']);
    for (const s of DATA.secrets) routes.push(['#/rahasia/' + s.num, s.title, 'rahasia']);
    for (const s of DATA.wars) routes.push(['#/perang/' + s.num, s.title, 'perang']);

    let routeFails = 0;
    for (const [hash, expected, label] of routes) {
      await gotoHash(hash);
      await page.waitForSelector('.infobox-art', { timeout: 5000 });
      const info = await page.evaluate(() => {
        const h1 = document.querySelector('h1');
        const img = document.querySelector('.infobox-art');
        const text = document.body.textContent || '';
        return {
          h1: h1 ? h1.textContent.trim() : '',
          imgOk: !!img && img.complete && img.naturalWidth > 0,
          placeholder: /undefined|NaN/.test(text),
          h1count: document.querySelectorAll('h1').length
        };
      });
      if (!info.imgOk || info.placeholder || info.h1count !== 1 || info.h1 !== expected) {
        routeFails++;
        if (routeFails <= 10) failures.push(label + ' ' + hash + ': h1=' + JSON.stringify(info.h1) + ' expected=' + JSON.stringify(expected) + ' img=' + info.imgOk + ' placeholder=' + info.placeholder + ' h1count=' + info.h1count);
      }
    }
    ok(routeFails === 0, 'all ' + routes.length + ' detail routes render with one h1, correct title, and decoded art');

    // Search with a space.
    await page.goto(URL + '#/beranda', { waitUntil: 'networkidle' });
    await page.fill('#q', 'pei suyun');
    await page.press('#q', 'Enter');
    await page.waitForTimeout(300);
    ok((await page.locator('.card').count()) > 0, 'search with a space returns results');
    ok(!(await page.evaluate(() => /undefined|NaN/.test(document.body.textContent))), 'search results have no undefined/NaN');

    // Jejak: picker -> scene 1 -> choices -> scene 2 -> choices -> scene 3 -> choices -> ending.
    await page.goto(URL + '#/jejak', { waitUntil: 'networkidle' });
    await page.waitForSelector('.start-card');
    ok(await page.locator('.start-card').count() === 24, 'jejak picker shows 24 sects');
    await page.locator('.start-card').first().click();
    await page.waitForSelector('.choice');
    ok(await page.locator('.choice').count() === 2, 'scene 1 shows two choices');
    await page.locator('.choice').first().click();
    await page.waitForSelector('.choice');
    ok(await page.locator('.choice').count() === 2, 'scene 2 shows two choices');
    await page.locator('.choice').first().click();
    await page.waitForSelector('.choice');
    ok(await page.locator('.choice').count() === 2, 'scene 3 shows two choices');
    await page.locator('.choice').first().click();
    await page.waitForSelector('.game-end, .ending');
    ok((await page.locator('.game-end').count()) > 0, 'ending panel renders after real choices');
    ok(await page.locator('.game-art').first().evaluate(img => img.complete && img.naturalWidth > 0).catch(() => false), 'ending art decodes');
    await assertNoOverflow('jejak ending @1440');

    // Alternate branch: second path through scene 2 and third choice.
    await page.goto(URL + '#/jejak/reset', { waitUntil: 'networkidle' });
    await page.waitForSelector('.start-card');
    await page.locator('.start-card').nth(1).click();
    await page.waitForSelector('.choice');
    await page.locator('.choice').nth(1).click(); // kebebasan
    await page.waitForSelector('.choice');
    await page.locator('.choice').nth(1).click(); // alliance
    await page.waitForSelector('.choice');
    await page.locator('.choice').nth(1).click(); // open
    await page.waitForSelector('.game-end, .ending');
    ok((await page.locator('.game-end').count()) > 0, 'alternate branch reaches an ending');

    // Reset route returns to picker, not a stale scene.
    await page.goto(URL + '#/jejak/reset', { waitUntil: 'networkidle' });
    await page.waitForSelector('.start-card');
    ok(await page.locator('.start-card').count() === 24, 'reset returns to the sect picker');

    // Audio toggle and audio requests.
    const audioToggle = page.locator('.audio-toggle');
    ok(await audioToggle.count() === 1, 'audio toggle exists');
    await audioToggle.click();
    ok((await audioToggle.getAttribute('aria-pressed')) === 'false', 'audio toggle can mute');
    await audioToggle.click();
    ok((await audioToggle.getAttribute('aria-pressed')) === 'true', 'audio toggle can unmute');
    ok(audioRequests.size > 0, 'audio files are requested by the page');

    // Strategy page: boots, has content, no asset 404, no overflow.
    await page.goto(URL + 'peta.html', { waitUntil: 'networkidle' });
    await page.waitForFunction(() => document.querySelector('#app .boot') === null && document.querySelector('#app').children.length > 0, null, { timeout: 10000 });
    ok(!(await page.evaluate(() => document.body.textContent.includes('Data peta tidak dimuat'))), 'peta boots without missing data');
    await page.click('[data-action="start"]');
    await page.waitForSelector('.topbar');
    await page.click('[data-province="B01-P1"]');
    await page.waitForSelector('.province-art');
    ok(await page.locator('.province-art').first().evaluate(img => img.complete && img.naturalWidth > 0), 'province detail art decodes');
    ok([...audioRequests].some(u => u.includes('sfx_map.ogg')), 'province click plays sfx_map');
    ok(await page.locator('.district-icon').count() === 3, 'province detail shows 3 kabupaten icons');
    ok(await page.locator('.subdistrict-icon').count() === 9, 'province detail shows 9 kecamatan icons');
    ok(await page.locator('.village-icon').count() === 27, 'province detail shows 27 desa icons');
    await page.click('[data-action="advance"][data-days="30"]');
    await page.waitForTimeout(250);
    ok([...audioRequests].some(u => u.includes('sfx_advance.ogg')), 'advance time plays sfx_advance');
    await page.click('.tab-btn[data-tab="tokoh"]');
    await page.waitForTimeout(250);
    ok([...audioRequests].some(u => u.includes('sfx_tab.ogg')), 'tab switch plays sfx_tab');
    await page.click('.tab-btn[data-tab="wilayah"]');
    await page.waitForTimeout(200);
    await page.click('[data-action="objective"]');
    await page.waitForTimeout(250);
    ok([...audioRequests].some(u => u.includes('sfx_objective.ogg')), 'objective button plays sfx_objective');
    await page.click('[data-action="save"]');
    await page.waitForTimeout(250);
    ok([...audioRequests].some(u => u.includes('sfx_save.ogg')), 'save button plays sfx_save');
    await page.click('[data-action="load"]');
    await page.waitForTimeout(250);
    ok([...audioRequests].some(u => u.includes('sfx_load.ogg')), 'load button plays sfx_load');
    await page.setViewportSize({ width: 800, height: 900 });
    await assertNoOverflow('peta @800', false);
    await page.click('.tab-btn[data-tab="diksi"]');
    await page.waitForSelector('.faction-icon');
    ok(await page.locator('.faction-icon').count() === 10, 'diplomacy shows 10 faction emblems');
    ok(await page.locator('.faction-icon').first().evaluate(img => img.complete && img.naturalWidth > 0), 'faction emblem decodes');
    await assertNoOverflow('peta @800 diplomasi', false);
    await page.setViewportSize({ width: 1440, height: 900 });

    // 390px mobile check on the encyclopedia home.
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(URL, { waitUntil: 'networkidle' });
    await page.waitForSelector('.hero');
    await assertNoOverflow('home @390');
  } catch (e) {
    failures.push('EXCEPTION: ' + (e && e.message ? e.message : e));
  } finally {
    if (asset404.length) failures.push('asset 404s: ' + asset404.slice(0, 10).join(' | '));
    if (consoleErrors.length) failures.push('console errors: ' + consoleErrors.slice(0, 5).join(' | '));
    if (pageErrors.length) failures.push('page errors: ' + pageErrors.slice(0, 5).join(' | '));
    await browser.close();
    server.close();
  }

  for (const p of passes) console.log('ok -', p);
  for (const f of failures) console.error('FAIL -', f);
  console.log('\n' + passes.length + ' passed, ' + failures.length + ' failed');
  process.exit(failures.length ? 1 : 0);
})();