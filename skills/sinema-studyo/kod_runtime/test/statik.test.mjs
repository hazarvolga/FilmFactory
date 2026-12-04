// Gorev 1B.3: acorn tabanli statik denetleyici (S7). Her kural icin ihlal vakasi + temiz vaka.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, readFileSync, symlinkSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { spawnSync } from 'node:child_process';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { denetle } from '../denetim/statik.mjs';

const KOK = join(dirname(fileURLToPath(import.meta.url)), '..');
const vaka = (ad) => readFileSync(join(KOK, 'test', 'vakalar', ad), 'utf8');
const kurallar = (sonuc) => sonuc.ihlaller.map((i) => i.kural);

function ihlalVar(ad, kural) {
  const s = denetle(vaka(ad), 'serbest');
  assert.equal(s.ok, false, `${ad} gecmemeli`);
  assert.ok(kurallar(s).includes(kural), `${ad}: ${kural} bekleniyordu, gelen ${kurallar(s)}`);
  const i = s.ihlaller.find((x) => x.kural === kural);
  assert.ok(i.satir >= 1 && i.sutun >= 1 && i.mesaj.length > 0);
}

test('math_random yakalanir (Math["random"] dahil)', () => {
  ihlalVar('math_random.mjs', 'math_random');
  ihlalVar('math_random_hesap.mjs', 'math_random');
  ihlalVar('math_random_ayristirma.mjs', 'math_random');
});

test('globalThis.Math.random takma adi yakalanir', () => {
  ihlalVar('math_random_globalthis.mjs', 'math_random');
  ihlalVar('math_random_takma.mjs', 'math_random');
});

test('Date.now ve performance.now', () => {
  ihlalVar('date_now.mjs', 'date_now');
  ihlalVar('performance_now.mjs', 'performance_now');
});

test('argumansiz new Date(), Date(), Intl.DateTimeFormat ve Temporal date_now', () => {
  for (const v of ['date_yeni', 'date_cagri', 'date_takma', 'date_intl', 'date_temporal']) ihlalVar(`${v}.mjs`, 'date_now');
});

test('crypto erisimi kripto', () => {
  ihlalVar('kripto.mjs', 'kripto');
  ihlalVar('kripto_global.mjs', 'kripto');
});

test('sabit tarihli new Date(x) ve Date.UTC temiz', () => {
  assert.deepEqual(denetle(vaka('temiz_date_sabit.mjs'), 'serbest'), { ok: true, ihlaller: [] });
});

test('golgeleme: yerelde ayni adla tanim global kullanimi aklamaz', () => {
  ihlalVar('golge_settimeout.mjs', 'zamanlayici');
  ihlalVar('golge_fetch.mjs', 'ag_erisimi');
  ihlalVar('golge_localstorage.mjs', 'dom_disi');
  ihlalVar('golge_filmpass.mjs', 'look0');
  const s = denetle(vaka('golge_fetch.mjs'), 'serbest');
  assert.ok(s.ihlaller.some((i) => i.kural === 'ag_erisimi' && i.satir === 3), 'global fetch cagrisi (satir 3) ihlal olmali');
});

test('golgeleme: yasak adla yerel tanim tek basina ihlal', () => {
  ihlalVar('golge_yalniz_tanim.mjs', 'ag_erisimi');
});

test('kacis: constructor zinciri, global nesnede hesaplanmis anahtar ve desen', () => {
  for (const v of ['kacis_constructor', 'kacis_constructor_hesap', 'kacis_global_hesap', 'kacis_window_hesap',
    'kacis_self_hesap', 'kacis_global_desen']) ihlalVar(`${v}.mjs`, 'kacis');
});

test('kacis: Image, Worker, SharedWorker, location, Reflect, Proxy', () => {
  for (const v of ['kacis_image', 'kacis_worker', 'kacis_sharedworker', 'kacis_location', 'kacis_reflect',
    'kacis_proxy']) ihlalVar(`${v}.mjs`, 'kacis');
  ihlalVar('kacis_importscripts.mjs', 'ag_erisimi');
});

test('kacis: URL ile yukleyici ve sayfa nesnesine tirmanma', () => {
  for (const v of ['kacis_texture_loader', 'kacis_file_loader', 'kacis_gltf_url', 'kacis_defaultview']) {
    ihlalVar(`${v}.mjs`, 'kacis');
  }
});

test('kacis: with deyimi modulde reddedilir', () => {
  assert.equal(denetle('with (Math) { random(); }', 'serbest').ok, false);
});

test('GLTFLoader.parseAsync (ctx.varlik yolu) temiz', () => {
  const s = denetle(vaka('temiz_gltf_parse.mjs'), 'serbest');
  assert.deepEqual(s.ihlaller, []);
});

test('ag erisimi', () => {
  ihlalVar('ag_erisimi.mjs', 'ag_erisimi');
  ihlalVar('ag_erisimi_ws.mjs', 'ag_erisimi');
});

test('dinamik import ve http import dis_import', () => {
  ihlalVar('dis_import_http.mjs', 'dis_import');
  ihlalVar('dis_import_dinamik.mjs', 'dis_import');
});

test('three/addons allowlist disi import_disi', () => {
  ihlalVar('import_disi.mjs', 'import_disi');
  ihlalVar('import_disi_goreli.mjs', 'import_disi');
});

test('setAnimationLoop zamanlayici', () => {
  ihlalVar('zamanlayici.mjs', 'zamanlayici');
  ihlalVar('zamanlayici_raf.mjs', 'zamanlayici');
  ihlalVar('zamanlayici_clock.mjs', 'zamanlayici');
  ihlalVar('zamanlayici_tsl_time.mjs', 'zamanlayici');
});

test('new Function eval', () => {
  ihlalVar('eval.mjs', 'eval');
  ihlalVar('eval_dogrudan.mjs', 'eval');
});

test('dom disi erisim', () => {
  ihlalVar('dom_disi.mjs', 'dom_disi');
  ihlalVar('dom_disi_depo.mjs', 'dom_disi');
  ihlalVar('dom_disi_parent.mjs', 'dom_disi');
});

test('FilmPass ve TSL saturation look0', () => {
  ihlalVar('look0_filmpass.mjs', 'look0');
  ihlalVar('look0_saturation.mjs', 'look0');
  ihlalVar('look0_tsl_uye.mjs', 'look0');
  ihlalVar('look0_post_disi.mjs', 'look0');
});

test('renderer.toneMapping atamasi look0', () => {
  ihlalVar('look0_tonemapping.mjs', 'look0');
  ihlalVar('look0_colorspace.mjs', 'look0');
});

test('duration literal degil sozlesme', () => {
  ihlalVar('sozlesme_literal_degil.mjs', 'sozlesme');
  ihlalVar('sozlesme_aralik.mjs', 'sozlesme');
  ihlalVar('sozlesme_eksik.mjs', 'sozlesme');
});

test('65537 bayt boyut', () => {
  const temiz = vaka('temiz.mjs');
  const s = denetle(temiz + `\n// ${'x'.repeat(65537 - Buffer.byteLength(temiz) - 4)}`, 'serbest');
  assert.ok(kurallar(s).includes('boyut'));
});

test('ayristirma hatasi', () => {
  const s = denetle('export const duration = ;', 'serbest');
  assert.deepEqual(kurallar(s), ['ayristirma']);
});

test('temiz vaka ve temiz kup.mjs ok', () => {
  assert.deepEqual(denetle(vaka('temiz.mjs'), 'serbest'), { ok: true, ihlaller: [] });
  assert.deepEqual(denetle(readFileSync(join(KOK, 'ornekler', 'kup.mjs'), 'utf8'), 'serbest'), { ok: true, ihlaller: [] });
});

test('yerel ad golgelemesi yanlis alarm vermez', () => {
  const kaynak = 'export const duration = 1;\nexport async function init(ctx) { const top = 3; const parent = {}; }\n'
    + 'export function renderAt(t) { const time = t * 2; return time; }\n';
  assert.deepEqual(denetle(kaynak, 'serbest'), { ok: true, ihlaller: [] });
});

test('set modunda duration istege bagli', () => {
  const kaynak = 'export async function init(ctx) {}\nexport function renderAt(t) {}\n';
  assert.equal(denetle(kaynak, 'set').ok, true);
  assert.equal(denetle(kaynak, 'serbest').ok, false);
});

test('CLI S7 G/C: stdin, JSON, cikis kodlari', () => {
  const betik = join(KOK, 'denetim', 'statik.mjs');
  const calis = (girdi) => spawnSync(process.execPath, [betik, '--mod', 'serbest'], { input: girdi, encoding: 'utf8' });
  const ok = calis(vaka('temiz.mjs'));
  assert.equal(ok.status, 0);
  assert.deepEqual(JSON.parse(ok.stdout), { ok: true, ihlaller: [] });
  const ihlal = calis(vaka('math_random.mjs'));
  assert.equal(ihlal.status, 1);
  assert.equal(JSON.parse(ihlal.stdout).ihlaller[0].kural, 'math_random');
  const bozuk = calis('export const = ;');
  assert.equal(bozuk.status, 2);
  assert.equal(JSON.parse(bozuk.stdout).ihlaller[0].kural, 'ayristirma');
});

test('CLI sembolik bag yolundan cagrilinca da JSON yazar (M8)', () => {
  const kl = mkdtempSync(join(tmpdir(), 'ff-statik-bag-'));
  const bag = join(kl, 'statik.mjs');
  symlinkSync(join(KOK, 'denetim', 'statik.mjs'), bag);
  const r = spawnSync(process.execPath, [bag, '--mod', 'serbest'], { input: vaka('temiz.mjs'), encoding: 'utf8' });
  assert.equal(r.status, 0, r.stderr);
  assert.deepEqual(JSON.parse(r.stdout), { ok: true, ihlaller: [] });
});

test('three icinden Clock importu zamanlayici', () => {
  const kaynak = "import { Clock } from 'three';\nexport const duration = 1;\nexport async function init(ctx) { new Clock(); }\nexport function renderAt(t) {}\n";
  assert.ok(kurallar(denetle(kaynak, 'serbest')).includes('zamanlayici'));
});
