// Sualti: mesafeyle sogurma (yesil-mavi ustel sis), kumda t ile kayan prosedurel kostik deseni, yukselen kabarcik
// ve asili parcaciklar. Kostik desen hucre gurultusundendir, zaman uniform'u t'ye bagli.
import { ayarCoz, gokKur, sisKur, isikla, topla, zamanUniform, arkaPlanIsaretle } from './ortak.js';
import { kur as alan, katmanliKur } from './parcacik_alani.js';
import { huzmeKur } from './huzme.js';

export const VARSAYILAN = { yogunluk: 0.5, ruzgar: [0.1, 0.3, 0] };

function kostikZemin(ctx, m, zaman, isikRengi) {
  const { THREE, TSL } = ctx;
  const { positionWorld, vec3, mx_worley_noise_float, pow, float, color } = TSL;
  const geo = new THREE.PlaneGeometry(160, 160, 1, 1);
  geo.rotateX(-Math.PI / 2);
  const mat = new THREE.MeshStandardNodeMaterial({ roughness: 0.95, metalness: 0 });
  const p = positionWorld.xz.mul(0.9);
  const k1 = mx_worley_noise_float(vec3(p.x, p.y, zaman.mul(0.55)));
  const k2 = mx_worley_noise_float(vec3(p.x.mul(1.7).add(3.1), p.y.mul(1.7), zaman.mul(0.8).add(5)));
  const kostik = pow(float(1).sub(k1), 6).add(pow(float(1).sub(k2), 8).mul(0.6));
  mat.colorNode = color(isikla(THREE, 0xb8a98a, isikRengi));
  mat.emissiveNode = color(isikla(THREE, 0x9fe6e0, isikRengi)).mul(kostik.mul(0.9));
  const mesh = new THREE.Mesh(geo, mat);
  mesh.position.set(m[0], m[1], m[2]);
  mesh.receiveShadow = true;
  return { nesne: arkaPlanIsaretle(mesh) };
}

export function kur(ctx, hamAyar) {
  const a = ayarCoz(hamAyar, VARSAYILAN);
  const { THREE, scene } = ctx;
  const m = a.merkez;
  const suRengi = isikla(THREE, 0x0f4f5c, a.isik_rengi);
  scene.background = suRengi.clone();
  sisKur(ctx, suRengi, 0.06 + 0.1 * a.yogunluk, { taban: m[1] + 8, dusus: -0.06 });
  const zaman = zamanUniform(ctx);
  const gok = { nesne: gokKur(ctx, { ust: 0x3aa3ad, ufuk: 0x0f4f5c, alt: 0x082f37, isikRengi: a.isik_rengi }) };
  const kabarcik = alan(ctx, 'sualti_kabarcik', {
    sayi: Math.round(120 + 300 * a.yogunluk), kutu: [10, 8, 10], merkez: [m[0], m[1] + 4, m[2] - 1],
    ruzgar: [a.ruzgar[0] * 0.3, 0, a.ruzgar[2] * 0.3], dusus: -0.9, hizSapma: 0.5, gurultuGenlik: 0.25, gurultuFrekans: 0.9,
  }, { boyut: 0.05, boyutSapma: 0.6, renk: new THREE.Color(1.4, 1.6, 1.6), opaklik: 0.55, yumusaklik: 0.35 });
  const huzme = huzmeKur(ctx, { yon: [0.15, 1, 0.1], sayi: 10, alan: [20, 18], merkez: [m[0], m[1], m[2] + 1], boy: 16,
    renk: 0xcff6f2, isik_rengi: a.isik_rengi, opaklik: 0.05 + 0.06 * a.yogunluk, zaman, taban: m[1] });
  const asili = katmanliKur(ctx, 'sualti_asili', {
    sayi: Math.round(1600 + 3500 * a.yogunluk), kutu: [20, 10, 14], merkez: [m[0], m[1] + 4, m[2] - 2],
    ruzgar: a.ruzgar.map((v) => v * 0.25), dusus: 0.02, hizSapma: 0.6, gurultuGenlik: 0.5, gurultuFrekans: 0.2,
  }, { boyut: 0.018, boyutSapma: 0.5, renk: new THREE.Color(0.8, 1.0, 0.95), opaklik: 0.6 });
  const parcalar = [gok, kostikZemin(ctx, m, zaman, a.isik_rengi), huzme, kabarcik, asili,
    { guncelle: (t) => { zaman.value = t; } }];
  const sonuc = topla(ctx, 'sualti', parcalar, {
    isik_onerisi: { isik_rengi: '#bfeff0', carpan: 0.7, ortam_guc: 0.4, anahtar_derece: [10, 75] },
  });
  scene.add(sonuc.nesne);
  return sonuc;
}
