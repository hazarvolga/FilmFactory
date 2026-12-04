// Isik temeli: renk sicakligi, prosedurel ortam haritasi (three esitdortgen kurali), anahtar/dolgu/arka dengesi.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import * as isik from '../isik/isik.js';
import { sahteCtx } from './_ctx.mjs';

const parlaklik = (c) => 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];

test('kelvinRengi: 6500 K notr, dusuk sicak, yuksek soguk; en buyuk bilesen 1', () => {
  const n = isik.kelvinRengi(6500);
  assert.ok(Math.abs(n[0] - n[2]) < 0.08, `${n}`);
  const s = isik.kelvinRengi(3000);
  assert.ok(s[0] > s[1] && s[1] > s[2], `${s}`);
  const g = isik.kelvinRengi(10000);
  assert.ok(g[2] > g[0], `${g}`);
  for (const c of [n, s, g]) assert.ok(Math.abs(Math.max(...c) - 1) < 1e-9);
  assert.deepEqual(isik.kelvinRengi(500), isik.kelvinRengi(1000), 'alt sinir 1000 K');
});

test('esitdortgen yon: three equirectUV kurali (u=atan2(z,x)/2pi+.5, v=asin(y)/pi+.5) ile gidis-donus', () => {
  const W = 64, H = 32;
  for (const [x, y] of [[0, 0], [10, 5], [40, 20], [63, 31]]) {
    const d = isik.pikselYonu(x, y, W, H);
    const u = Math.atan2(d[2], d[0]) / (2 * Math.PI) + 0.5;
    const v = Math.asin(d[1]) / Math.PI + 0.5;
    assert.ok(Math.abs(u * W - (x + 0.5)) < 1e-6 && Math.abs(v * H - (y + 0.5)) < 1e-6, `${x},${y}`);
  }
  assert.ok(isik.pikselYonu(0, H - 1, W, H)[1] > 0.99, 'son satir yukari bakar');
});

function enParlak(veri, W, H) {
  let en = -1, ex = 0, ey = 0;
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    const i = (y * W + x) * 4;
    const p = parlaklik([veri[i], veri[i + 1], veri[i + 2]]);
    if (p > en) { en = p; ex = x; ey = y; }
  }
  return { en, yon: isik.pikselYonu(ex, ey, W, H) };
}

test('ortam pikselleri: en parlak nokta anahtar yonunde, gok yukarida zeminden acik', () => {
  const W = 128, H = 64;
  const yon = isik.anahtarYonu([35, 40]);
  const v = isik.ortamPikselleri(W, H, { yon, guc: 1 });
  const { yon: d } = enParlak(v, W, H);
  assert.ok(d[0] * yon[0] + d[1] * yon[1] + d[2] * yon[2] > 0.9, `${d}`);
  const satir = (y) => { let t = 0; for (let x = 0; x < W; x++) t += v[(y * W + x) * 4 + 1]; return t / W; };
  assert.ok(satir(H - 6) > satir(4), 'ust (gok) alt (zemin) satirdan parlak');
});

test('ortam pikselleri gok renklerini izler (dis mekan), guc ile olceklenir', () => {
  const W = 64, H = 32;
  const yon = isik.anahtarYonu([35, 40]);
  const gok = { ust: [0.1, 0.2, 0.6], ufuk: [0.5, 0.55, 0.6], alt: [0.2, 0.15, 0.1] };
  const v = isik.ortamPikselleri(W, H, { yon, guc: 1, gok });
  const i = ((H - 1) * W + 3) * 4;
  assert.ok(v[i + 2] > v[i] * 2, 'tepe mavi');
  const yari = isik.ortamPikselleri(W, H, { yon, guc: 0.5, gok });
  assert.ok(Math.abs(yari[i + 2] - v[i + 2] * 0.5) < 1e-6);
});

test('isikKur: arka isik kenar parlamasi icin anahtar kadar guclu ve alcak, dolgu zayif, golge yumusak', async () => {
  const ctx = await sahteCtx();
  const k = isik.isikKur(ctx, { anahtar_derece: [35, 40], anahtar_guc: 1, dolgu_orani: 0.3, arka_isik: true });
  assert.ok(k.arka.intensity >= k.anahtar.intensity * 0.9, 'arka >= ~anahtar');
  assert.ok(k.dolgu.intensity < k.anahtar.intensity * 0.5);
  const ay = k.arka.position.clone().sub(k.arka.target.position).normalize();
  assert.ok(ay.y < Math.sin((30 * Math.PI) / 180), 'arka isik alcak aci');
  assert.ok(ay.z < 0, 'arka isik ozne arkasinda (-z)');
  assert.ok(k.anahtar.shadow.radius >= 3, 'yumusak golge yaricapi');
  assert.ok(ctx.scene.environment, 'ortam haritasi kurulu');
});

test('isikKur: sicaklik_k yalniz isik rengini degistirir; atmosfer gok renkleri dolguya ve yarim kureye gecer', async () => {
  const ctx = await sahteCtx();
  const k = isik.isikKur(ctx, { sicaklik_k: 3200 });
  assert.ok(k.anahtar.color.r > k.anahtar.color.b * 1.3, 'sicak anahtar');
  const ctx2 = await sahteCtx();
  ctx2.scene.userData.ffGok = { ust: [0.1, 0.2, 0.7], ufuk: [0.5, 0.5, 0.5], alt: [0.3, 0.2, 0.1] };
  const k2 = isik.isikKur(ctx2, {});
  assert.ok(k2.dolgu.color.b > k2.dolgu.color.r, 'dolgu goge dogru maviye kayar');
  assert.ok(k2.yarimKure.color.b > k2.yarimKure.color.r && k2.yarimKure.groundColor.r > k2.yarimKure.groundColor.b);
});

test('isikTarifi bilinmeyen alanlari korur, null degerleri varsayilanla doldurur', () => {
  const t = isik.isikTarifi({ golge_yumusaklik: null, arka_guc: 1.4 });
  assert.equal(t.arka_guc, 1.4);
  assert.equal(typeof t.golge_yumusaklik, 'number');
});
