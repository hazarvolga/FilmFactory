// Gorev 1B.2 gercek render dumani (FF_KOD_TESTS=1): en kucuk modul host'tan gecer, belirlenimci ve okunur.
import { test } from 'node:test';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { dumanAtla, modulDumani } from './_duman.mjs';

const KOK = join(dirname(fileURLToPath(import.meta.url)), '..');

test('host: ornekler/kup.mjs render dumani', { skip: dumanAtla() }, () => {
  modulDumani(join(KOK, 'ornekler', 'kup.mjs'));
});
