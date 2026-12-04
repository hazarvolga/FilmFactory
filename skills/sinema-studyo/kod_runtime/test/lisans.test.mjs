// Gorev 1B.1: alinan her kaynak MIT ya da Apache-2.0, lisans metni LICENSES/ altinda, yasak adlar yok.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, existsSync, readdirSync, statSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const KOK = join(dirname(fileURLToPath(import.meta.url)), '..');
const YASAK = /OpenMontage|Theatre|Remotion|TRELLIS|godogen|gsap/i;

function atifSatirlari() {
  const metin = readFileSync(join(KOK, 'ATIF.md'), 'utf8');
  return metin.split('\n')
    .filter((s) => s.startsWith('|') && !/^\|\s*-/.test(s) && !/^\|\s*Ad\s*\|/.test(s))
    .map((s) => s.split('|').slice(1, -1).map((h) => h.trim()));
}

test('ATIF.md satirlari yalniz MIT ya da Apache-2.0', () => {
  const satirlar = atifSatirlari();
  assert.ok(satirlar.length >= 3, 'en az three, acorn, acorn-walk');
  for (const [ad, , lisans] of satirlar) {
    assert.match(lisans, /^(MIT|Apache-2\.0)$/, `${ad}: ${lisans}`);
  }
});

test('her ATIF satirinin LICENSES dosyasi var', () => {
  for (const satir of atifSatirlari()) {
    const dosya = satir[5];
    assert.match(dosya, /^LICENSES\//, `${satir[0]} lisans dosyasi sutunu`);
    assert.ok(existsSync(join(KOK, dosya)), `${dosya} yok`);
    assert.ok(readFileSync(join(KOK, dosya), 'utf8').length > 200, `${dosya} bos`);
  }
});

function tumDosyalar(klasor) {
  return readdirSync(klasor).flatMap((ad) => {
    const yol = join(klasor, ad);
    if (ad === 'test' || ad === 'LICENSES') return [];
    return statSync(yol).isDirectory() ? tumDosyalar(yol) : [yol];
  });
}

test('runtime dosyalarinda yasak kaynak adi gecmez', () => {
  for (const yol of tumDosyalar(KOK)) {
    if (!/\.(js|mjs|json|md|html)$/.test(yol)) continue;
    const metin = readFileSync(yol, 'utf8');
    assert.ok(!YASAK.test(metin), `${yol} yasak ad iceriyor`);
  }
});
