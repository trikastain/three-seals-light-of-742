/* Verify the single-file HTML5 build from file://.
 * Run: node tools/test_single.js
 * Requires playwright-core and Chromium (same as test_browser.js).
 */
const path = require('path');
const { chromium } = require('playwright-core');

const ROOT = path.join(__dirname, '..');
const FILE = 'file://' + path.join(ROOT, 'the-three-seals.html');

(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.CHROMIUM_PATH || '/usr/local/bin/chromium',
    headless: true,
    args: ['--no-sandbox', '--disable-dev-shm-usage']
  });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const failures = [];
  const passes = [];
  const external = [];
  const consoleErrors = [];
  const pageErrors = [];

  function ok(cond, msg) {
    if (cond) passes.push(msg);
    else failures.push(msg);
  }

  page.on('console', msg => { if (msg.type() === 'error') consoleErrors.push(msg.text()); });
  page.on('pageerror', err => pageErrors.push(String(err && err.message || err)));
  page.on('request', req => {
    const u = req.url();
    if (!u.startsWith('data:') && !u.startsWith('file://' + path.join(ROOT, 'the-three-seals.html'))) {
      external.push(u);
    }
  });

  async function waitImage(sel) {
    await page.waitForFunction(sel => {
      const imgs = Array.from(document.querySelectorAll(sel));
      return imgs.length > 0 && imgs.every(i => i.complete && i.naturalWidth > 0);
    }, sel, { timeout: 15000 }).catch(() => {});
  }

  async function overflow(label) {
    const m = await page.evaluate(() => ({
      sw: document.documentElement.scrollWidth,
      iw: window.innerWidth,
      h1: document.querySelectorAll('h1').length
    }));
    ok(m.sw <= m.iw + 1, label + ': no horizontal overflow (' + m.sw + ' <= ' + m.iw + ')');
    return m;
  }

  try {
    await page.goto(FILE, { waitUntil: 'load', timeout: 120000 });
    await page.waitForFunction(() => window.TM_setMode && document.querySelector('#peta-shell'), null, { timeout: 60000 });
    ok((await page.title()).startsWith('The Three Seals: Light of 742'), 'page title is English');
    const homeH1 = (await page.locator('#app h1').first().textContent().catch(() => '')) || '';
    ok(homeH1.trim() === 'The Three Seals: Light of 742', 'encyclopedia home h1 is the English title');

    const manifest = await page.evaluate(() => {
      const m = window.INLINE_ASSETS || {};
      const keys = Object.keys(m);
      return {
        count: keys.length,
        allData: keys.every(k => /^data:(image\/webp|audio\/ogg);base64,/.test(m[k])),
        images: keys.filter(k => k.startsWith('assets/') && k.endsWith('.png')).length,
        audio: keys.filter(k => k.startsWith('assets/audio/')).length
      };
    });
    ok(manifest.count === 1986, 'inline asset map has 1,986 entries (got ' + manifest.count + ')');
    ok(manifest.allData, 'every inline asset is a data URI');
    ok(manifest.images === 1963, 'inline map has 1,963 PNG paths');
    ok(manifest.audio === 23, 'inline map has 23 audio paths');

    // Peta mode is the default; strategy renders and its art is inlined.
    ok(await page.locator('#peta-shell').isVisible(), 'Peta shell visible by default');
    ok(await page.locator('#app').isHidden(), 'encyclopedia shell hidden in Peta mode');
    await page.click('[data-action="start"]');
    await page.waitForSelector('.topbar');
    await page.waitForFunction(() => document.querySelectorAll('.province').length === 45, null, { timeout: 15000 });
    ok(await page.locator('.topbar').count() === 1, 'strategy topbar renders');
    ok(await page.locator('.province').count() === 45, 'strategy map renders 45 provinces');
    await page.click('[data-province="B01-P1"]');
    await page.waitForSelector('.province-art');
    await waitImage('.province-art');
    ok(await page.locator('.province-art').first().evaluate(img => img.src.startsWith('data:image/webp;base64,')), 'province art is a WebP data URI');
    ok(await page.locator('.district-icon').count() === 3, '3 kabupaten icons render');
    ok(await page.locator('.subdistrict-icon').count() === 9, '9 kecamatan icons render');
    ok(await page.locator('.village-icon').count() === 27, '27 desa icons render');
    await overflow('peta @1440');

    // Diplomacy faction emblems.
    await page.click('.tab-btn[data-tab="diksi"]');
    await page.waitForSelector('.faction-icon');
    ok(await page.locator('.faction-icon').count() === 10, '10 faction emblems render');
    ok(await page.locator('.faction-icon').first().evaluate(img => img.src.startsWith('data:image/webp;base64,')), 'faction emblem is a WebP data URI');
    await page.click('.tab-btn[data-tab="wilayah"]');

    // Real action SFX request/data path is present; audio toggle toggles.
    ok(await page.locator('.audio-toggle').count() === 1, 'audio toggle exists');
    await page.click('.audio-toggle');
    ok((await page.locator('.audio-toggle').getAttribute('aria-pressed')) === 'false', 'audio can mute');
    await page.click('.audio-toggle');
    ok((await page.locator('.audio-toggle').getAttribute('aria-pressed')) === 'true', 'audio can unmute');

    // Switch to encyclopedia, render home and a list route.
    await page.click('[data-mode="encyclopedia"]');
    await page.waitForFunction(() => document.body.classList.contains('mode-encyclopedia') && document.querySelector('#app .hero, #app .start-wrap, #app .page-head'), null, { timeout: 15000 });
    ok(await page.locator('#app').isVisible(), 'encyclopedia shell visible after mode switch');
    const h1 = await page.locator('#app h1').first().innerText().catch(() => '');
    ok(h1.length > 0, 'encyclopedia renders an h1');
    await overflow('encyclopedia @1440');

    await page.evaluate(() => { location.hash = '#/sekte'; });
    await page.waitForFunction(() => document.querySelectorAll('#app .card').length === 24, null, { timeout: 15000 });
    ok(await page.locator('#app .card').count() === 24, 'encyclopedia Sekte list shows 24 cards');
    await waitImage('#app .card-art');
    ok(await page.locator('#app .card-art').first().evaluate(img => img.src.startsWith('data:')), 'encyclopedia card art is inlined');
    await page.evaluate(() => { location.hash = '#/jejak'; });
    await page.waitForSelector('#app .start-card', { timeout: 15000 });
    ok(await page.locator('#app .start-card').count() === 24, 'Jejak picker shows 24 sects');
    await page.locator('#app .start-card').first().click();
    await page.waitForSelector('#app .choice');
    ok(await page.locator('#app .choice').count() === 2, 'Jejak scene 1 shows two choices');
    await page.locator('#app .choice').first().click();
    await page.waitForSelector('#app .choice');
    await page.locator('#app .choice').first().click();
    await page.waitForSelector('#app .choice');
    await page.locator('#app .choice').first().click();
    await page.waitForSelector('#app .game-end, #app .ending');
    ok(await page.locator('#app .game-end, #app .ending').count() > 0, 'Jejak ending renders');
    await waitImage('#app .game-art, #app .ending-art');
    await overflow('encyclopedia ending @1440');

    // Back to Peta and exercise a real action.
    await page.click('[data-mode="peta"]');
    await page.waitForFunction(() => document.body.classList.contains('mode-peta') && document.querySelector('#peta-shell .topbar'), null, { timeout: 15000 });
    await page.click('[data-action="advance"][data-days="30"]');
    await page.waitForTimeout(300);
    ok(await page.locator('.topbar').count() === 1, 'Peta still renders after switching back');
    await page.click('[data-action="save"]');
    await page.waitForTimeout(300);
    await page.reload({ waitUntil: 'load', timeout: 120000 });
    await page.waitForFunction(() => window.TM_setMode && document.querySelector('#peta-shell'), null, { timeout: 60000 });
    ok(await page.locator('[data-action="continue"]').count() === 1, 'save persists across reload');
    await page.click('[data-action="continue"]');
    await page.waitForFunction(() => document.querySelectorAll('.province').length === 45, null, { timeout: 15000 });
    await page.setViewportSize({ width: 800, height: 900 });
    await overflow('peta @800');
    await page.setViewportSize({ width: 390, height: 844 });
    await overflow('peta @390');
  } catch (e) {
    failures.push('EXCEPTION: ' + (e && e.message ? e.message : e));
  } finally {
    if (external.length) failures.push('external requests: ' + external.slice(0, 5).join(' | '));
    if (consoleErrors.length) failures.push('console errors: ' + consoleErrors.slice(0, 5).join(' | '));
    if (pageErrors.length) failures.push('page errors: ' + pageErrors.slice(0, 5).join(' | '));
    await browser.close();
  }

  for (const p of passes) console.log('ok -', p);
  for (const f of failures) console.error('FAIL -', f);
  console.log('\n' + passes.length + ' passed, ' + failures.length + ' failed');
  process.exit(failures.length ? 1 : 0);
})();