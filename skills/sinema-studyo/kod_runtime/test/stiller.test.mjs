// Faz 3: stil paketleri. paket.json semasi, istem.md siniri, ornekler statik denetimden gecer, malzeme davranisi.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import * as THREE from 'three/webgpu';
import * as stiller from '../stiller/index.js';
import { basamakDegerleri } from '../stiller/manga/malzeme.js';
import { donusumEk, taramaYaricapi } from '../stiller/hologram/malzeme.js';
import { konturEsikleri } from '../post/post.js';
import { parcaKur } from '../host/parcalar.js';
import { denetle } from '../denetim/statik.mjs';
import { sahteCtx } from './_ctx.mjs';

const KOK = join(dirname(fileURLToPath(import.meta.url)), '..');
const katalog = JSON.parse(readFileSync(join(KOK, 'katalog.json'), 'utf8'));
const MALZEMELER = ['toon', 'emissive_nokta'];
const YASAK_SOZ = /\b(grade|lut)\b|renk tonu/i;
// Varligi katalog.test.mjs denetler; burada var olan paketlerin icerigi denetlenir.
const PAKETLER = Object.keys(katalog.stil).filter((id) => existsSync(join(KOK, 'stiller', id, 'paket.json')));

function parcaGecerli(p) {
  const [grup, id] = p.split('.');
  return (grup === 'stil' && katalog.stil[id]) || (katalog[grup] && katalog[grup][id]);
}

for (const id of PAKETLER) {
  const kl = join(KOK, 'stiller', id);
  test(`${id}: paket.json semasi`, () => {
    const p = JSON.parse(readFileSync(join(kl, 'paket.json'), 'utf8'));
    assert.equal(p.id, id);
    assert.equal(p.surum, 1);
    assert.equal(p.ad_tr, katalog.stil[id].ad_tr);
    const k = p.kurallar;
    assert.ok(Number.isInteger(k.isik_basamaklari) && k.isik_basamaklari >= 1);
    assert.equal(typeof k.kontur.acik, 'boolean');
    assert.ok(k.kontur.kalinlik_px > 0);
    assert.ok(k.palet_ipucu_isik.every((h) => /^#[0-9a-f]{6}$/i.test(h)));
    assert.ok(MALZEMELER.includes(k.malzeme));
    for (const h of k.kamera_egilimi) assert.ok(katalog.kamera[h], h);
    for (const p2 of [...p.denetim.gerekli_parcalar, ...p.denetim.yasak_parcalar]) assert.ok(parcaGecerli(p2), p2);
  });

  test(`${id}: istem.md en fazla 80 satir ve renk derecelendirme sozcugu yok`, () => {
    const metin = readFileSync(join(kl, 'istem.md'), 'utf8');
    assert.ok(metin.split('\n').length <= 80);
    assert.ok(!YASAK_SOZ.test(metin), metin.match(YASAK_SOZ)?.[0]);
  });

  test(`${id}: ornek1 ve ornek2 serbest statik denetimden ok`, () => {
    for (const ad of ['ornek1.mjs', 'ornek2.mjs']) {
      const yol = join(kl, 'ornekler', ad);
      assert.ok(existsSync(yol), ad);
      const r = denetle(readFileSync(yol, 'utf8'), 'serbest');
      assert.equal(r.ok, true, `${ad}: ${JSON.stringify(r.ihlaller)}`);
    }
  });

  test(`${id}: malzeme.js LOOK=0 temiz ve kayitli`, () => {
    const r = denetle(readFileSync(join(kl, 'malzeme.js'), 'utf8'), 'serbest', { kutuphane: true });
    assert.deepEqual(r.ihlaller, []);
    assert.ok(stiller.ADLAR.includes(id));
  });
}

test('manga: uc basamak -> golge yarisi + iki artan basamak', () => {
  const d = basamakDegerleri(3);
  assert.equal(d.length, 4);
  assert.equal(d[0], d[1]);
  assert.ok(d[1] < d[2] && d[2] < d[3]);
  assert.equal(d[3], 1);
});

test('manga: uygula standart malzemeleri toon yapar ve konturu acar', async () => {
  let kontur = null;
  let bloom = 'dokunulmadi';
  let ao = 'dokunulmadi';
  const post = { bloom(a) { bloom = a; }, ao(a) { ao = a; }, dof() { return { odak() {} }; }, kontur(a) { kontur = a; } };
  const ctx = await sahteCtx({}, { parcaKur, post });
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(), new THREE.MeshStandardNodeMaterial({ color: 0x888888 }));
  ctx.scene.add(mesh);
  stiller.uygula(ctx, 'manga', {});
  assert.ok(mesh.material.isMeshToonNodeMaterial);
  assert.ok(mesh.material.color.equals(new THREE.Color(0x888888)));
  assert.equal(kontur.kalinlik_px, 1.5);
  assert.equal(bloom, null);
  assert.equal(ao, null, 'manga: ortam ortusu kapali (kagit fonda gri leke yok)');
});

test('kontur esikleri sinirli ve sirali', () => {
  const e = konturEsikleri(0.5);
  assert.ok(e.derinlik[0] < e.derinlik[1] && e.normal[0] < e.normal[1]);
  assert.deepEqual(konturEsikleri(99), konturEsikleri(1));
});

test('bilinmeyen stil acik hata', () => {
  assert.throws(() => stiller.uygula({}, 'suluboya', {}), /bilinmeyen stil: suluboya/);
});

test('hologram: nokta bulutu olmadan acik hata', async () => {
  const ctx = await sahteCtx({}, { parcaKur });
  assert.throws(() => stiller.uygula(ctx, 'hologram', {}), /nokta_bulutu gerektirir/);
});

test('hologram: nokta bulutuyla izgara, halka ve guclu bloom kurulur; kaide gizlenir', async () => {
  let bloom = null;
  let ao = 'dokunulmadi';
  const post = { bloom(a) { bloom = a; }, ao(a) { ao = a; }, dof() { return { odak() {} }; }, kontur() {} };
  const ctx = await sahteCtx({}, { parcaKur, post });
  const ozne = await ctx.parca.ozne.kur({ tur: 'prosedurel', ad: 'heykel', olcek: 1, konum: [0, 0, 0] });
  const bulut = ctx.parca.donusum.kur('nokta_bulutu', ozne.nesne, { parca_sayisi: 500, ...donusumEk('nokta_bulutu') });
  const s = stiller.uygula(ctx, 'hologram', { ozne, donusum: bulut, donusumAd: 'nokta_bulutu' });
  assert.ok(ctx.scene.getObjectByName('ff-hologram-izgara'));
  assert.ok(ctx.scene.getObjectByName('ff-hologram-halka'));
  assert.ok(bloom.guc >= 0.8);
  assert.equal(ao, null, 'hologram: isiksiz sahnede ortam ortusu kapali');
  assert.equal(ozne.ekler[0].visible, false);
  s.guncelle(1.2);
});

test('hologram: tarama yaricapi saf ve sinirli; donusum eki yalniz nokta bulutuna', () => {
  assert.equal(taramaYaricapi(2), taramaYaricapi(2));
  for (const t of [0, 3.3, 50]) assert.ok(taramaYaricapi(t) >= 0 && taramaYaricapi(t) < 12);
  assert.deepEqual(donusumEk('akan_malzeme'), {});
  assert.equal(donusumEk('nokta_bulutu').renk.length, 3);
});

test('stil paketleri birbirini yasaklar', () => {
  const p = (id) => JSON.parse(readFileSync(join(KOK, 'stiller', id, 'paket.json'), 'utf8'));
  assert.ok(p('manga').denetim.yasak_parcalar.includes('stil.hologram'));
  assert.ok(p('hologram').denetim.yasak_parcalar.includes('stil.manga'));
  assert.deepEqual(p('hologram').denetim.gerekli_parcalar, ['donusum.nokta_bulutu']);
});
