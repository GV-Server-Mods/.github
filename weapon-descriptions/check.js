// Check that the rates of fire and ranges a block or hand weapon's description quotes match its WeaponCore definition.
//
//   node check.js <mod folder> [--pipeline <GVK_Weapons folder>]
//
// Reads the mod's CoreParts through GVK_Weapons' Weapon Studio parser (studio/source_pipeline.js; the mod's own when it
// has one), so helpers, getters and omitted fields resolve as the Studio shows them. Descriptions come from every
// Definition and PhysicalItem in Content/Data/**/*.sbc, keyed by SubtypeId. Only these phrasings count, so other numbers never fail:
//   rate:   "1,800 rounds a minute", "600 shots per minute", "1800 RPM": RateOfFire, or RateOfFire x BarrelsPerShot
//   range:  "[3000m Auto Range]", "targets up to 1,500 m away": the auto range (MaxTargetDistance, else MaxTrajectory)
//           "[4000m Manual Range]": MaxTrajectory
//           "[900m Range]", "out to 3,300 m", "5km range", "range of 2 km": either of the two
// A mismatch the owner has accepted goes in the mod's tests/description-known.txt as "<SubtypeId>: <quote>", and the
// check warns once the line no longer applies. README.md beside this file says more. Node 18+, nothing else.
'use strict';
const fs = require('fs');
const path = require('path');

const KNOWN = 'tests/description-known.txt';
const NUM = '(\\d{1,3}(?:,\\d{3})+|\\d+(?:\\.\\d+)?)';
// A minimum range is another number than the range, so it isn't a quote
const NOT_MIN = '(?<!\\bmin(?:imum|\\.)?\\s+)';
const PHRASES = [
  ['auto', new RegExp(`\\[\\s*${NUM}\\s*(k?m)\\s+auto\\s+range\\s*\\]`, 'gi')],
  ['auto', new RegExp(`\\btargets\\s+up\\s+to\\s+${NUM}\\s*(k?m)\\s+away\\b`, 'gi')],
  ['manual', new RegExp(`\\[\\s*${NUM}\\s*(k?m)\\s+manual\\s+range\\s*\\]`, 'gi')],
  ['range', new RegExp(`${NOT_MIN}(?<!\\d[.,]?)${NUM}\\s*(k?m)\\s+range\\b`, 'gi')],
  ['range', new RegExp(`\\bout\\s+to\\s+${NUM}\\s*(k?m)\\b`, 'gi')],
  ['range', new RegExp(`${NOT_MIN}\\brange\\s+of\\s+${NUM}\\s*(k?m)\\b`, 'gi')],
  ['rate', new RegExp(`${NUM}\\s+(?:rounds|shots)\\s+(?:a|per)\\s+minute`, 'gi')],
  ['rate', new RegExp(`${NUM}\\s*(?:rpm|rounds/min|shots/min)\\b`, 'gi')],
];

const number = (text) => Number(text.replace(/,/g, ''));
const squash = (text) => text.replace(/\s+/g, ' ').trim();
const key = (subtype, quote) => `${subtype}: ${squash(quote.replace(/[[\]]/g, '')).toLowerCase()}`;

/** Every quote in a description: { kind, value (metres or per minute), text }. Overlapping phrasings count once. */
function quotes(description) {
  const found = [];
  const taken = [];
  for (const [kind, rx] of PHRASES) {
    for (const m of description.matchAll(rx)) {
      const end = m.index + m[0].length;
      if (taken.some(([a, b]) => m.index < b && end > a)) continue;
      taken.push([m.index, end]);
      const value = number(m[1]) * (m[2] && m[2].toLowerCase() === 'km' ? 1000 : 1);
      found.push({ kind, value, text: squash(m[0]) });
    }
  }
  return found;
}

/** The values a quote may name, from the weapon entries that mount one block or hand weapon. */
function accepted(kind, weapons) {
  const auto = weapons.map((w) => w.maxTargetDistance > 0 ? w.maxTargetDistance : w.maxTrajectory);
  const trajectory = weapons.map((w) => w.maxTrajectory);
  if (kind === 'auto') return auto;
  if (kind === 'manual') return trajectory;
  if (kind === 'range') return [...auto, ...trajectory];
  const rates = weapons.flatMap((w) => [w.rateOfFire, w.rateOfFire * (w.barrelsPerShot || 1)]);
  const total = weapons.reduce((sum, w) => sum + w.rateOfFire * (w.barrelsPerShot || 1), 0);
  return [...rates, total];
}

function readTree(dir, test, out = []) {
  for (const e of fs.existsSync(dir) ? fs.readdirSync(dir, { withFileTypes: true }) : []) {
    const f = path.join(dir, e.name);
    if (e.isDirectory()) readTree(f, test, out);
    else if (test(e.name)) out.push(f);
  }
  return out;
}

function readText(file) {
  const raw = fs.readFileSync(file);
  if (raw[0] === 0xff && raw[1] === 0xfe) return raw.toString('utf16le').replace(/^\uFEFF/, '');
  return raw.toString('utf8').replace(/^\uFEFF/, '');
}

/** { SubtypeId: [{ file, description }] } from every SBC Definition or PhysicalItem with a Description. */
function descriptions(modRoot) {
  const out = {};
  const data = path.join(modRoot, 'Content', 'Data');
  for (const file of readTree(data, (n) => n.endsWith('.sbc'))) {
    const text = readText(file).replace(/<!--[\s\S]*?-->/g, '');
    for (const m of text.matchAll(/<(Definition|PhysicalItem)\b[^>]*>([\s\S]*?)<\/\1>/g)) {
      const id = /<Id\b[^>]*>[\s\S]*?<SubtypeId>([^<]*)<\/SubtypeId>/.exec(m[2]) || /<Id\b[^>]*\bSubtype="([^"]*)"/.exec(m[2]);
      const desc = /<Description>([\s\S]*?)<\/Description>/.exec(m[2]);
      if (!id || !desc) continue;
      (out[id[1].trim()] = out[id[1].trim()] || []).push({ file: path.relative(modRoot, file).replace(/\\/g, '/'), description: desc[1] });
    }
  }
  return out;
}

/** The Studio's weapon entries for a mod, built with the given GVK_Weapons checkout's parser. */
function weapons(modRoot, pipelineRoot) {
  const SP = require(path.resolve(pipelineRoot, 'studio', 'source_pipeline.js'));
  const cs = {};
  for (const f of readTree(path.join(modRoot, 'CoreParts'), (n) => n.endsWith('.cs') && !/Animation/.test(n))) {
    cs[path.basename(f)] = readText(f);
  }
  const data = path.join(modRoot, 'Content', 'Data');
  const opt = (f) => fs.existsSync(path.join(data, f)) ? readText(path.join(data, f)) : '';
  const cubeBlocks = {};
  for (const f of readTree(path.join(data, 'CubeBlocks'), (n) => n.endsWith('.sbc'))) cubeBlocks[path.basename(f)] = readText(f);
  const magazines = ['AmmoMagazines_Ship.sbc', 'AmmoMagazines_Handheld.sbc'].map(opt).filter(Boolean);
  return SP.buildStudioData(cs, { magazines, blueprints: opt('Blueprints.sbc'), cubeBlocks }, {}).weapons;
}

function parseKnown(text) {
  const entries = new Map();
  const errors = [];
  text.split(/\r?\n/).forEach((raw, i) => {
    const line = raw.split('#')[0].trim();
    if (!line) return;
    const at = line.indexOf(':');
    if (at < 1 || !line.slice(at + 1).trim()) { errors.push(`${KNOWN}:${i + 1}: write "<SubtypeId>: <quote>"`); return; }
    entries.set(key(line.slice(0, at).trim(), line.slice(at + 1)), { line: i + 1, used: false });
  });
  return { entries, errors };
}

function check(modRoot, pipelineRoot) {
  const knownPath = path.join(modRoot, KNOWN);
  const { entries, errors } = parseKnown(fs.existsSync(knownPath) ? readText(knownPath) : '');
  const list = weapons(modRoot, pipelineRoot);
  if (!list.length) return { errors: [`the Weapon Studio parser found no weapons in ${modRoot}/CoreParts`], warnings: [], count: 0 };
  const bySubtype = {};
  for (const w of list) (bySubtype[w.subtypeId] = bySubtype[w.subtypeId] || []).push(w);
  let count = 0;
  for (const [subtype, defs] of Object.entries(descriptions(modRoot))) {
    const mounted = bySubtype[subtype];
    if (!mounted) continue;
    for (const { file, description } of defs) {
      for (const q of quotes(description)) {
        count++;
        const ok = accepted(q.kind, mounted);
        if (ok.includes(q.value)) continue;
        const known = entries.get(key(subtype, q.text));
        if (known) { known.used = true; continue; }
        const what = q.kind === 'rate' ? 'RateOfFire (x BarrelsPerShot)' : q.kind === 'manual' ? 'MaxTrajectory'
          : q.kind === 'auto' ? 'auto range' : 'auto range or MaxTrajectory';
        errors.push(`${file}: ${subtype} says "${q.text}", but its ${what} is ${[...new Set(ok)].join(' or ')}`);
      }
    }
  }
  const warnings = [...entries].filter(([, e]) => !e.used)
    .map(([quote, e]) => `${KNOWN}:${e.line}: "${quote}" no longer disagrees with the definition: delete the line`);
  return { errors, warnings, count };
}

function main() {
  const args = process.argv.slice(2);
  const at = args.indexOf('--pipeline');
  const pipeline = at >= 0 ? args.splice(at, 2)[1] : null;
  if (args.length !== 1 || (at >= 0 && !pipeline)) { console.log('node check.js <mod folder> [--pipeline <GVK_Weapons folder>]'); return 2; }
  const mod = path.resolve(args[0]);
  const root = pipeline ? path.resolve(pipeline) : mod;
  if (!fs.existsSync(path.join(root, 'studio', 'source_pipeline.js'))) {
    console.log(`No studio/source_pipeline.js in ${root}: pass --pipeline <GVK_Weapons folder>`);
    return 2;
  }
  const { errors, warnings, count } = check(mod, root);
  for (const w of warnings) console.log(process.env.GITHUB_ACTIONS ? `::warning::${w}` : `WARN  ${w}`);
  for (const e of errors) console.log(process.env.GITHUB_ACTIONS ? `::error::${e}` : `FAIL  ${e}`);
  if (!errors.length) console.log(`All ${count} quoted rates of fire and ranges match the weapon definitions.`);
  return errors.length ? 1 : 0;
}

if (require.main === module) process.exitCode = main();
module.exports = { quotes, accepted, check };
