// Gece sehir: tohumlu bina blogu (instanced kutu), dunya konumundan isikli pencere izgarasi, sokak isiklari, pus.
import { ayarCoz, gokKur, sisKur, isikla, topla, zeminKur } from './ortak.js';
import { kur as alan, katmanliKur } from './parcacik_alani.js';

export const VARSAYILAN = { yogunluk: 0.5, ruzgar: [0.2, 0, 0] };

function binalar(ctx, m, isikRengi) {
  const { THREE, TSL } = ctx;
  const { positionWorld, normalWorld, floor, fract, step, hash, abs, vec3, float, color, mix } = TSL;
  const r = ctx.prng('atmosfer:sehir:bina');
  const sayi = 260;
  const geo = new THREE.BoxGeometry(1, 1, 1);
  geo.translate(0, 0.5, 0);
  const mat = new THREE.MeshStandardNodeMaterial({ color: 0x1a1d24, roughness: 0.7, metalness: 0.1 });
  // Pencere izgarasi: kat 3.2 m, aralik 2.4 m; yalniz yan yuzlerde; hash ile yanan pencereler.
  const yan = float(1).sub(abs(normalWorld.y));
  const eksen = mix(positionWorld.z, positionWorld.x, abs(normalWorld.z));
  const hucre = vec3(floor(eksen.div(2.4)), floor(positionWorld.y.div(3.2)), floor(positionWorld.x.add(positionWorld.z).mul(0.07)));
  const icinde = step(0.25, fract(eksen.div(2.4))).mul(step(fract(eksen.div(2.4)), 0.8))
    .mul(step(0.3, fract(positionWorld.y.div(3.2)))).mul(step(fract(positionWorld.y.div(3.2)), 0.85));
  const yanik = step(0.62, hash(hucre.x.mul(17.3).add(hucre.y.mul(91.7)).add(hucre.z.mul(7.1))));
  const ton = mix(color(isikla(THREE, 0xffc88a, isikRengi)), color(isikla(THREE, 0xdfe8ff, isikRengi)),
    step(0.5, hash(hucre.y.mul(3.3).add(hucre.x))));
  mat.emissiveNode = ton.mul(yan.mul(icinde).mul(yanik).mul(2.2));
  const mesh = new THREE.InstancedMesh(geo, mat, sayi);
  const mx = new THREE.Matrix4(), q = new THREE.Quaternion(), s = new THREE.Vector3(), p = new THREE.Vector3();
  let i = 0;
  for (let gx = -8; gx <= 8 && i < sayi; gx++) {
    for (let gz = 1; gz <= 16 && i < sayi; gz++) {
      if (Math.abs(gx) < 1) continue;
      const w = 4 + r() * 6, d = 4 + r() * 6, h = 8 + r() ** 2 * 70;
      p.set(m[0] + gx * 13, m[1], m[2] - gz * 13);
      s.set(w, h, d);
      mx.compose(p, q, s);
      mesh.setMatrixAt(i++, mx);
    }
  }
  mesh.count = i;
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  return { nesne: mesh };
}

export function kur(ctx, hamAyar) {
  const a = ayarCoz(hamAyar, VARSAYILAN);
  const { THREE, scene } = ctx;
  const m = a.merkez;
  const pus = isikla(THREE, 0x141a26, a.isik_rengi);
  scene.background = pus.clone();
  sisKur(ctx, pus, 0.006 + 0.012 * a.yogunluk, { taban: m[1], dusus: 0.04 });
  const gok = { nesne: gokKur(ctx, { ust: 0x05070c, ufuk: 0x2a2630, alt: 0x141a26, isikRengi: a.isik_rengi }) };
  const zemin = { nesne: zeminKur(ctx, { renk: 0x16181c, boyut: 400, puruz: 0.35, y: m[1] }) };
  const lambalar = alan(ctx, 'sehir_lamba', {
    sayi: 160, kutu: [8, 0.01, 200], merkez: [m[0], m[1] + 5, m[2] - 100], ruzgar: [0, 0, 0],
  }, { boyut: 0.5, boyutSapma: 0.2, renk: isikla(THREE, 0xffb66b, a.isik_rengi).multiplyScalar(4), opaklik: 1, toplamali: true });
  const pusParca = katmanliKur(ctx, 'sehir_pus', {
    sayi: Math.round(600 + 1500 * a.yogunluk), kutu: [30, 12, 40], merkez: [m[0], m[1] + 6, m[2] - 15],
    ruzgar: a.ruzgar, dusus: 0.02, hizSapma: 0.5, gurultuGenlik: 0.6, gurultuFrekans: 0.2,
  }, { boyut: 0.03, boyutSapma: 0.5, renk: new THREE.Color(1.2, 1.1, 1.0), opaklik: 0.5 });
  const sonuc = topla(ctx, 'gece_sehir', [gok, zemin, binalar(ctx, m, a.isik_rengi), lambalar, pusParca], {
    isik_onerisi: { isik_rengi: '#9fb4ff', carpan: 0.3, ortam_guc: 0.15, anahtar_derece: [-40, 35] },
  });
  scene.add(sonuc.nesne);
  return sonuc;
}
