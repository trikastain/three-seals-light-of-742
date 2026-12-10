/* Smoke test for the Peta strategy layer, using jsdom.
 * Run: node tools/smoke_strategy.js
 */
const fs = require('fs');
const path = require('path');
const { JSDOM, VirtualConsole } = require('jsdom');

const root = path.join(__dirname, '..');
const html = fs.readFileSync(path.join(root, 'peta.html'), 'utf8');
const world = fs.readFileSync(path.join(root, 'js', 'world.js'), 'utf8');
const data = fs.readFileSync(path.join(root, 'js', 'data.js'), 'utf8');
const strategy = fs.readFileSync(path.join(root, 'js', 'strategy.js'), 'utf8');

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

window.eval(world);
window.eval(data);
window.eval(strategy);

const wait = ms => new Promise(r => setTimeout(r, ms));
function assert(cond, msg) {
  if (!cond) { console.error('FAIL:', msg); process.exitCode = 1; }
  else console.log('ok -', msg);
}
function text(sel) { const el = document.querySelector(sel); return el ? el.textContent.trim() : null; }
function count(sel) { return document.querySelectorAll('#app ' + sel).length; }
function click(sel) {
  const el = document.querySelector(sel);
  if (!el) throw new Error('missing ' + sel);
  if (typeof el.click === 'function') el.click();
  else el.dispatchEvent(new window.MouseEvent('click', { bubbles: true, cancelable: true }));
}

(async () => {
  await wait(50);

  assert(window.TM_WORLD.meta.canonical.provinces === 45, 'world data has 45 provinces');
  assert(window.TM_DATA.heroes.length === 37, 'data has 37 heroes');
  assert(text('.start-wrap h1') === 'Pilih negerimu', 'start screen heading renders');
  assert(count('[data-action="start"]') === 18, 'start screen offers 15 kingdoms + 3 empires');

  click('[data-action="start"]');
  await wait(80);
  assert(!!document.querySelector('.topbar'), 'game topbar renders');
  assert(count('.tab-btn') === 5, 'five tabs render');
  assert(count('.province') === 45, 'map renders 45 provinces');
  assert(text('.side-body').includes('Kabupaten, kecamatan, dan desa'), 'selected province shows administrative hierarchy');

  // tokoh
  click('[data-tab="tokoh"]');
  await wait(30);
  assert(text('.side-body').includes('Dewan') && text('.side-body').includes('Pewaris'), 'tokoh tab shows ruler, heir, and council');

  // diplomasi
  click('[data-tab="diksi"]');
  await wait(30);
  assert(text('.side-body').includes('Kerajaan lain'), 'diplomacy tab lists foreign kingdoms');
  assert(count('[data-action="alliance"]') === 14, '14 alliance actions available');

  // war declaration and resolution
  click('[data-tab="perang"]');
  await wait(30);
  assert(count('#war-target option') === 14, 'war target select has 14 kingdoms');
  assert(count('#war-goal option') === 42, 'war goal select has 42 provinces');
  document.getElementById('war-target').value = 'U01';
  document.getElementById('war-goal').value = 'U01-P1';
  click('[data-action="declare-war"]');
  await wait(80);
  assert(text('.side-body').includes('Perang aktif'), 'war appears in the war tab');

  let modalOpen = false;
  for (let i = 0; i < 25; i++) {
    if (!document.getElementById('event-modal').hidden) { modalOpen = true; break; }
    click('[data-action="war-step"]');
    await wait(20);
  }
  assert(modalOpen, 'war reaches a peace modal');
  if (modalOpen) {
    const labels = Array.from(document.querySelectorAll('#event-choices .choice')).map(b => b.innerText);
    assert(labels.length >= 2, 'peace modal offers choices');
    click('#event-choices .choice');
    await wait(80);
    assert(document.getElementById('event-modal').hidden, 'peace choice closes the modal');
  }

  // administrative detail and map selection
  click('[data-tab="wilayah"]');
  await wait(30);
  click('[data-province="B01-P1"]');
  await wait(50);
  assert(count('.side-body details') === 3, 'province detail lists three kabupaten');
  assert(!!document.querySelector('.province-art'), 'province detail includes province art');
  assert(count('.district-icon') === 3, 'province detail includes 3 kabupaten icons');
  assert(count('.subdistrict-icon') === 9, 'province detail includes 9 kecamatan icons');
  assert(count('.village-icon') === 27, 'province detail includes 27 desa icons');
  assert(text('.province.selected .p-name') === 'Lingyun', 'selected province is highlighted on the map');

  // diplomacy faction emblems
  click('[data-tab="diksi"]');
  await wait(30);
  assert(count('.faction-icon') === 10, 'diplomacy includes 10 faction emblems');
  assert(!!document.querySelector('.faction-icon[src="assets/factions/F01.png"]'), 'faction F01 emblem is referenced');

  // laws
  click('[data-tab="hukum"]');
  await wait(30);
  assert(count('[data-action="change-law"]') === 9, 'three laws with three options each');
  click('[data-action="change-law"][data-option="rakyat"]');
  await wait(80);
  assert(text('.side-body').includes('Pajak rakyat'), 'law change updates the tax law');

  // time advances without errors
  click('[data-action="advance"][data-days="30"]');
  await wait(80);
  assert(document.querySelector('.topbar') !== null, 'game still renders after advancing time');

  assert(errors.length === 0, 'no jsdom errors: ' + errors.slice(0, 3).join(' | '));
  console.log('\nSMOKE STRATEGY PASSED');
  process.exit(process.exitCode || 0);
})().catch(e => {
  console.error('FAIL:', e.message);
  process.exit(1);
});