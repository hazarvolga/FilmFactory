// Bulut ustu: acik gok ve gunes parlamasi, kameranin altinda dort katmanli bulut denizi. Her katman fraktal gurultulu
// yatay duzlemdir; ust yuz gunese dogru gurultu farkiyla aydinlanir (ucuz hacim izlenimi), katmanlar farkli olcek ve
// hizla kayar (paralaks). En ust katmanda yumusak bulut kumeleri hacim verir. Zaman yalniz uniform'dan.
import { ayarCoz, gokKur, sisKur, isikla, topla, arkaPlanIsaretle, zamanUniform } from './ortak.js';
import { kur as alan } from './parcacik_alani.js';
import { anahtarYonu } from '../isik/isik.js';

export const VARSAYILAN = { yogunluk: 0.6, ruzgar: [0.4, 0, 0] };
const GUNES_DERECE = [30, 25];
const KATMANLAR = Object.freeze([
  { y: -14, olcek: 0.018, hiz: 0.5, esik: 0.38, golge: 0x8f9aab, isik: 0xc9d2de, op: 1.0 },
  { y: -10, olcek: 0.026, hiz: 0.8, esik: 0.44, golge: 0x9ea9b8, isik: 0xe3e8ef, op: 0.95 },
  { y: -7.5, olcek: 0.035, hiz: 1.1, esik: 0.5, golge: 0xa9b3c1, isik: 0xf4f6f9, op: 0.9 },
  { y: -5.5, olcek: 0.05, hiz: 1.5, esik: 0.56, golge: 0xb7c0cc, isik: 0xffffff, op: 0.8 },
]);

function bulutKatmani(ctx, k, i, { m, ruzgar, yogunluk, zaman, gunesYon, isikRengi, tohum }) {
  const { THREE, TSL } = ctx;
  const { positionWorld, vec3, float, smoothstep, mix, color, mx_fractal_noise_float, clamp, length } = TSL;
  const geo = new THREE.PlaneGeometry(900, 900, 1, 1);
  geo.rotateX(-Math.PI / 2);
  const mat = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false });
  const kay = vec3(zaman.mul(ruzgar[0] * k.hiz), 0, zaman.mul(ruzgar[2] * k.hiz));
  const p = positionWorld.add(kay).mul(k.olcek);
  const gurultu = (q) => mx_fractal_noise_float(vec3(q.x, q.z, tohum + i * 7.31), 5, 2.0, 0.5, 1.0).mul(0.5).add(0.5);
  const n = gurultu(p);
  const ng = gurultu(p.add(vec3(gunesYon[0], 0, gunesYon[2]).mul(0.06)));
  const esik = k.esik - 0.12 * yogunluk;
  const kapsam = smoothstep(esik, esik + 0.22, n);
  const aydin = clamp(n.sub(ng).mul(9).add(0.55), 0, 1);
  const uzak = smoothstep(420, 200, length(positionWorld.xz.sub(vec3(m[0], 0, m[2]).xz)));
  mat.colorNode = mix(color(isikla(THREE, k.golge, isikRengi)), color(isikla(THREE, k.isik, isikRengi)), aydin);
  mat.opacityNode = float(k.op).mul(kapsam).mul(uzak);
  const mesh = new THREE.Mesh(geo, mat);
  mesh.name = `ff-bulut-katman-${i}`;
  mesh.position.set(m[0], m[1] + k.y, m[2]);
  mesh.renderOrder = -5 + i;
  mesh.frustumCulled = false;
  return { nesne: arkaPlanIsaretle(mesh) };
}

export function kur(ctx, hamAyar) {
  const a = ayarCoz(hamAyar, VARSAYILAN);
  const { THREE, scene } = ctx;
  const m = a.merkez;
  const ufuk = isikla(THREE, 0xc3d3e6, a.isik_rengi);
  scene.background = ufuk.clone();
  sisKur(ctx, ufuk, 0.0035, { taban: m[1] - 6, dusus: 0.05 });
  const gunesYon = anahtarYonu(GUNES_DERECE);
  const gok = { nesne: gokKur(ctx, { ust: 0x2a5ba8, ufuk: 0xc3d3e6, alt: 0xd5dde6, isikRengi: a.isik_rengi,
    gunes: { yon: gunesYon, guc: 1.2, renk: 0xfff4e0 } }) };
  const zaman = zamanUniform(ctx);
  const tohum = (ctx.seed % 997) * 0.173;
  const ortak = { m, ruzgar: a.ruzgar, yogunluk: a.yogunluk, zaman, gunesYon, isikRengi: a.isik_rengi, tohum };
  const katmanlar = KATMANLAR.map((k, i) => bulutKatmani(ctx, k, i, ortak));
  const kume = alan(ctx, 'bulut_kume', {
    sayi: Math.round(120 + 260 * a.yogunluk), kutu: [160, 1.5, 120], merkez: [m[0], m[1] - 5, m[2] - 40],
    ruzgar: a.ruzgar.map((v) => v * 1.5), dusus: 0, hizSapma: 0.15, gurultuGenlik: 2, gurultuFrekans: 0.05,
  }, { boyut: 9, boyutSapma: 0.45, renk: isikla(THREE, 0xf2f5f9, a.isik_rengi), opaklik: 0.35, yumusaklik: 1, golge: 0.4 });
  arkaPlanIsaretle(kume.nesne);
  const sonuc = topla(ctx, 'bulut_ustu', [gok, ...katmanlar, kume, { guncelle: (t) => { zaman.value = t; } }], {
    isik_onerisi: { isik_rengi: '#fff6e8', carpan: 1.1, anahtar_derece: GUNES_DERECE, sicaklik_k: 5800 },
  });
  scene.add(sonuc.nesne);
  return sonuc;
}
