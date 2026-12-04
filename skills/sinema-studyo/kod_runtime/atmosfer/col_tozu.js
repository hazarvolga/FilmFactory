// Col tozu: kum tepeli zemin (init'te tohumlu gurultuyle), sicak pus, yataya akan toz.
import { ayarCoz, gokKur, sisKur, isikla, topla, arkaPlanIsaretle } from './ortak.js';
import { kur as alan, katmanliKur } from './parcacik_alani.js';
import { anahtarYonu } from '../isik/isik.js';

const GUNES_DERECE = [40, 55];

export const VARSAYILAN = { yogunluk: 0.5, ruzgar: [2.0, 0.1, 0.3] };

function kumTepeleri(ctx, m, isikRengi) {
  const { THREE, gurultu } = ctx;
  const geo = new THREE.PlaneGeometry(240, 240, 200, 200);
  geo.rotateX(-Math.PI / 2);
  const p = geo.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i), z = p.getZ(i);
    const sirt = Math.abs(gurultu.simplex3(x * 0.02, 0, z * 0.035));
    const h = (1 - sirt) * 3.2 + gurultu.fbm3(x * 0.06, 1.3, z * 0.06, 3) * 0.6;
    const yakin = Math.min(1, Math.hypot(x, z + 4) / 14);
    p.setY(i, h * yakin);
  }
  geo.computeVertexNormals();
  const mat = new THREE.MeshStandardNodeMaterial({ color: isikla(THREE, 0xc9a273, isikRengi), roughness: 0.95 });
  const mesh = new THREE.Mesh(geo, mat);
  mesh.position.set(m[0], m[1], m[2] - 30);
  mesh.receiveShadow = true;
  return { nesne: arkaPlanIsaretle(mesh) };
}

export function kur(ctx, hamAyar) {
  const a = ayarCoz(hamAyar, VARSAYILAN);
  const { THREE, scene } = ctx;
  const m = a.merkez;
  const pus = isikla(THREE, 0xd8b98f, a.isik_rengi);
  scene.background = pus.clone();
  sisKur(ctx, pus, 0.012 + 0.04 * a.yogunluk, { taban: m[1], dusus: 0.1 });
  const gok = { nesne: gokKur(ctx, { ust: 0x9fb0bf, ufuk: 0xe0c49c, alt: 0xc9a273, isikRengi: a.isik_rengi,
    gunes: { yon: anahtarYonu(GUNES_DERECE), guc: 1.4, renk: 0xfff0d8 } }) };
  const toz = katmanliKur(ctx, 'col_toz', {
    sayi: Math.round(1500 + 5000 * a.yogunluk), kutu: [30, 4, 30], merkez: [m[0], m[1] + 1.5, m[2] - 4],
    ruzgar: a.ruzgar.map((v) => v * 1.6), dusus: 0.05, hizSapma: 0.4, gurultuGenlik: 0.5, gurultuFrekans: 0.6,
  }, { boyut: 0.025, boyutSapma: 0.6, renk: isikla(THREE, 0xe8cfa6, a.isik_rengi), opaklik: 0.7 });
  const perde = alan(ctx, 'col_perde', {
    sayi: Math.round(40 + 80 * a.yogunluk), kutu: [60, 3, 50], merkez: [m[0], m[1] + 1.2, m[2] - 12],
    ruzgar: a.ruzgar.map((v) => v * 1.2), dusus: 0, hizSapma: 0.3, gurultuGenlik: 1, gurultuFrekans: 0.1,
  }, { boyut: 8, boyutSapma: 0.4, renk: pus, opaklik: 0.12 * a.yogunluk + 0.04, yumusaklik: 1, sis: false });
  const sonuc = topla(ctx, 'col_tozu', [gok, kumTepeleri(ctx, m, a.isik_rengi), toz, perde], {
    isik_onerisi: { isik_rengi: '#fff0d8', carpan: 1.2, anahtar_derece: GUNES_DERECE, sicaklik_k: 5000 },
  });
  scene.add(sonuc.nesne);
  return sonuc;
}
