// Tests for check.js: node weapon-descriptions/test_check.js
// A stub studio/source_pipeline.js stands in for GVK_Weapons' parser, so these run without a GVK_Weapons checkout.
'use strict';
const fs = require('fs');
const os = require('os');
const path = require('path');
const { quotes, check } = require('./check.js');

let failed = 0;
function test(name, fn) {
  try { fn(); console.log('  PASS  ' + name); } catch (e) { failed++; console.log('  FAIL  ' + name + ': ' + e.message); }
}
function equal(actual, expected) {
  const a = JSON.stringify(actual), b = JSON.stringify(expected);
  if (a !== b) throw new Error(`got ${a}, want ${b}`);
}

const WEAPONS = [
  { subtypeId: 'Sentinel', rateOfFire: 1800, barrelsPerShot: 1, maxTargetDistance: 1500, maxTrajectory: 1700 },
  { subtypeId: 'Avenger', rateOfFire: 1200, barrelsPerShot: 2, maxTargetDistance: 1600, maxTrajectory: 1700 },
  { subtypeId: 'Osiris', rateOfFire: 60, barrelsPerShot: 1, maxTargetDistance: 0, maxTrajectory: 3300 },
  { subtypeId: 'RifleItem', rateOfFire: 720, barrelsPerShot: 1, maxTargetDistance: 0, maxTrajectory: 900 },
];

function mod(blocks, items = '', known = '') {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'wdesc-'));
  const write = (rel, text) => { fs.mkdirSync(path.dirname(path.join(root, rel)), { recursive: true }); fs.writeFileSync(path.join(root, rel), text); };
  write('studio/source_pipeline.js', `module.exports = { buildStudioData: () => ({ weapons: ${JSON.stringify(WEAPONS)}, errors: [] }) };`);
  write('CoreParts/Guns.cs', '// stub');
  const defs = Object.entries(blocks).map(([id, d]) => `<Definition xsi:type="X"><Id><TypeId>ConveyorSorter</TypeId><SubtypeId>${id}</SubtypeId></Id><Description>${d}</Description></Definition>`);
  write('Content/Data/CubeBlocks/CubeBlocks_Guns.sbc', `<Definitions><CubeBlocks>${defs.join('\n')}</CubeBlocks></Definitions>`);
  if (items) write('Content/Data/PhysicalItems.sbc', `<Definitions><PhysicalItems><PhysicalItem xsi:type="MyObjectBuilder_WeaponItemDefinition"><Id><TypeId>PhysicalGunObject</TypeId><SubtypeId>RifleItem</SubtypeId></Id><Description>${items}</Description></PhysicalItem></PhysicalItems></Definitions>`);
  if (known) write('tests/description-known.txt', known);
  return root;
}
const run = (root) => check(root, root);

test('reads each phrasing once, in metres and per minute', () => equal(
  quotes('[3000m Auto Range] fires 1,800 rounds a minute at targets up to 1,500 m away, out to 3.3 km. [5km Range] 600 RPM').map((q) => [q.kind, q.value]),
  [['auto', 3000], ['auto', 1500], ['range', 5000], ['range', 3300], ['rate', 1800], ['rate', 600]]));
test('ignores numbers that are not a rate or a range', () => equal(
  quotes('45 degree elevation range. Explosion: 20 Meters. min target distance 500m. [700m Effective Radius] 140-round bursts. Falls off after 1km.'), []));

test('matching quotes pass (current Kharak Arsenal text)', () => {
  const r = run(mod({
    Sentinel: 'Its 25 mm Gatling fires 140-round bursts at 1,800 rounds a minute, at targets up to 1,500 m away.',
    Avenger: 'Together they fire 2,400 rounds a minute at targets up to 1,600 m away.',
    Osiris: 'Each sabot punches through armor out to 3,300 m. [3300m Auto Range]',
  }, 'A rifle. [900m Range]'));
  equal(r.errors, []);
  equal(r.count, 7);
});
test('a changed rate of fire fails', () => {
  const r = run(mod({ Sentinel: 'fires at 1,500 rounds a minute' }));
  equal(r.errors, ['Content/Data/CubeBlocks/CubeBlocks_Guns.sbc: Sentinel says "1,500 rounds a minute", but its RateOfFire (x BarrelsPerShot) is 1800']);
});
test('a changed auto range fails, and the trajectory does not count for it', () => {
  equal(run(mod({ Sentinel: '[1700m Auto Range]' })).errors.length, 1);
  equal(run(mod({ Sentinel: 'targets up to 2,000 m away' })).errors.length, 1);
});
test('a plain range may be the auto range or the trajectory', () => {
  equal(run(mod({ Sentinel: '[1500m Range]', Avenger: '[1700m Range]' })).errors, []);
  equal(run(mod({}, 'A rifle. [800m Range]')).errors.length, 1);
});
test('a known mismatch passes, and only warns once fixed', () => {
  equal(run(mod({ Sentinel: '[2000m Range]' }, '', 'Sentinel: [2000m Range]  # accepted\n')).errors, []);
  const stale = run(mod({ Sentinel: '[1500m Range]' }, '', 'Sentinel: [2000m Range]\n'));
  equal(stale.errors, []);
  equal(stale.warnings.length, 1);
  if (!/no longer disagrees/.test(stale.warnings[0])) throw new Error(stale.warnings[0]);
});
test('a minimum range is not the weapon range', () => equal(
  quotes('Has a minimum range of 500 m. min. range of 1.2 km. 1,500m minimum range. Minimum 500m range.'), []));
test('a block no weapon mounts is skipped', () => equal(run(mod({ Armor: '[9999m Range]' })).errors, []));

console.log(`\nweapon-descriptions: ${failed ? failed + ' failed' : 'all passed'}`);
process.exit(failed ? 1 : 0);
