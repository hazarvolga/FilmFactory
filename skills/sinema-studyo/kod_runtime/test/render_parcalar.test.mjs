// Faz 2 ve 3 gercek render dumanlari (FF_KOD_TESTS=1): her parca icin tmp klasorde --verify ve 0/orta/son kare.
import { test } from 'node:test';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { dumanAtla, modulDumani } from './_duman.mjs';

const KOK = join(dirname(fileURLToPath(import.meta.url)), '..');
const atla = dumanAtla();

test('post: isik + bloom + DOF dumani', { skip: atla }, () => {
  modulDumani(join(KOK, 'test', 'sahneler', 'post_dumani.mjs'));
});
