#!/usr/bin/env node
/* camtrack_cli_weather_gate.mjs — W202: the --weather CLI-mirror domain gate.
 *
 * THE LAW: the SHUI panel's copied PoC command (cliCommand) must emit a
 * --weather value the C's own CLI accepts — sh1_main.c:3789-3792 refuses
 * everything outside {0,1,2,5,6} with exit 1 ("bad --weather (0 none,
 * 1 snow, 2 snow+, 5 rain, 6 rain+)" — fog_poc --help's own domain). The
 * camdat's bootWeather parse domain is wider (-1..6, sh1_camdat.c's
 * sanitizeEnv mirror): a hand-edited camdat can carry 3/4, a recipe the
 * C's camdat boot path passes RAW to particle_environment_set
 * (sh1_main.c:7196-7204) and the engine boots NONE for (the decomp's
 * Particle_EnvironmentSet default case sets the same four values as
 * case 0 — particle.c:3790-3796; the stored recipe E0CBA is extern-only,
 * never read). The mirror maps 3/4 -> 0 (the exact visible boot state);
 * the panel select and the URL gate cannot produce 3/4.
 *
 * usage: node camtrack_cli_weather_gate.mjs [camtrack.html]
 * exit:  0 all PASS, 1 any FAIL
 */
import { readFileSync } from 'fs';
import { dirname, join, resolve } from 'path';
import { fileURLToPath } from 'url';

const here = dirname(fileURLToPath(import.meta.url));
const HTML = resolve(process.argv[2] ?? join(here, '../../tools/camtrack.html'));
const src = readFileSync(HTML, 'utf8');

let PASS = 0, FAIL = 0;
const check = (cond, m) => {
  console.log(`  ${cond ? 'PASS' : '**FAIL'}  ${m}`);
  cond ? PASS++ : FAIL++;
};

console.log('='.repeat(72));
console.log('W202 CAMTRACK CLI --weather MIRROR GATE');
console.log('='.repeat(72));

/* 1. the emission maps the hostile 3/4 into the CLI's own domain */
check(/--weather \$\{U\.bootWeather === 3 \|\| U\.bootWeather === 4 \? 0 : U\.bootWeather\}/
  .test(src),
  'cliCommand emits --weather with the 3/4 -> 0 mapping (the C\'s domain {0,1,2,5,6})');
check(/sh1_main\.c:3789-3792/.test(src) && /particle\.c:3790-3796/.test(src),
  'the emission carries its engine cites (the CLI refusal + the default-case none)');

/* 2. the mapping law itself (the truth table over the parse domain) */
{
  const map = (v) => (v === 3 || v === 4) ? 0 : v;
  const legal = new Set([0, 1, 2, 5, 6]);
  let all = true;
  for (let v = -1; v <= 6; v++) {
    if (v < 0) continue;               /* -1 emits no flag (the W58 law) */
    if (!legal.has(map(v))) all = false;
  }
  check(all, 'every emittable value maps into the C\'s accepted set {0,1,2,5,6}');
  check(map(3) === 0 && map(4) === 0 &&
    map(0) === 0 && map(1) === 1 && map(2) === 2 && map(5) === 5 && map(6) === 6,
    'the exact table: 3/4 -> 0 (the engine\'s default-case none); 0/1/2/5/6 identity');
}

/* 3. the panel/URL gates still cannot produce 3/4 (the hostile-only class) */
check(/\[-1, 0, 1, 2, 5, 6\]/.test(src) || /\[-1,0,1,2,5,6\]/.test(src),
  'the URL weather gate keeps its [-1,0,1,2,5,6] set (3/4 unreachable from the UI)');

console.log(`== cli-weather gate: ${PASS} pass, ${FAIL} fail ==`);
process.exit(FAIL ? 1 : 0);
