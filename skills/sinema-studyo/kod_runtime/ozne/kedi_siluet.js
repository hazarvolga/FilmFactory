// Kedi silueti: oturan kedi, yumusak birlesimli SDF ilkellerinden tek kapali yuzey (yuzey aglari). Sivri kulaklar,
// yanaklar, gogus, on bacaklar, arka kalca, onde kivrilan kuyruk. Nokta bulutu bu tek yuzeyden ornekler (ic nokta
// yok). Yuz +z yonune bakar; taban y=0. Notr kil malzemesi.
import { elipsoid, konikKapsul, kure, scikar, smin, yuzeyAgi, agGeometri } from './sdf.js';
import { ayarCoz, golgeli, hedefNoktasi, kil, yerlestir } from './ortak.js';

export const YUKSEKLIK = 0.72;
export const KUTU = Object.freeze({ min: [-0.32, -0.02, -0.34], max: [0.32, 0.74, 0.3] });
const HUCRE = 0.0075;

// Kuyruk: arkadan saga kivrilip on patilerin onune gelen egri (kapsul zinciri).
const KUYRUK = [[0.0, 0.05, -0.24], [0.13, 0.03, -0.25], [0.23, 0.025, -0.15], [0.25, 0.022, -0.02], [0.2, 0.02, 0.1],
  [0.1, 0.02, 0.17], [0.02, 0.022, 0.2]];

function govde(x, y, z) {
  let d = elipsoid(x, y, z, [0, 0.16, -0.07], [0.165, 0.16, 0.19]);
  d = smin(d, konikKapsul(x, y, z, [0, 0.17, -0.06], [0, 0.4, 0.07], 0.14, 0.095), 0.06);
  d = smin(d, elipsoid(x, y, z, [0, 0.29, 0.085], [0.095, 0.13, 0.085]), 0.05);
  for (const s of [-1, 1]) d = smin(d, elipsoid(x, y, z, [s * 0.105, 0.115, -0.06], [0.075, 0.105, 0.14]), 0.04);
  return d;
}

function bacaklar(x, y, z) {
  let d = Infinity;
  for (const s of [-1, 1]) {
    d = smin(d, konikKapsul(x, y, z, [s * 0.048, 0.27, 0.115], [s * 0.05, 0.035, 0.14], 0.034, 0.024), 0.02);
    d = smin(d, elipsoid(x, y, z, [s * 0.05, 0.02, 0.16], [0.03, 0.02, 0.042]), 0.02);
    d = smin(d, elipsoid(x, y, z, [s * 0.11, 0.02, 0.05], [0.032, 0.02, 0.06]), 0.02);
  }
  return d;
}

function bas(x, y, z) {
  let d = elipsoid(x, y, z, [0, 0.535, 0.11], [0.1, 0.088, 0.09]);
  for (const s of [-1, 1]) d = smin(d, elipsoid(x, y, z, [s * 0.048, 0.507, 0.145], [0.058, 0.048, 0.052]), 0.03);
  d = smin(d, elipsoid(x, y, z, [0, 0.497, 0.188], [0.04, 0.03, 0.03]), 0.02);
  d = smin(d, kure(x, y, z, [0, 0.513, 0.21], 0.011), 0.01);
  for (const s of [-1, 1]) {
    // Kulak: tabanda genis, ucta sivri; on-arka yonde basik (z ekseni 2.2 kat sikistirilmis uzay).
    const zc = 0.1 + (z - 0.1) * 2.2;
    d = smin(d, konikKapsul(x, y, zc, [s * 0.056, 0.585, 0.1], [s * 0.088, 0.695, 0.085], 0.04, 0.004) / 2.2, 0.012);
    // Goz cukuru: hafif oyuk, nokta bulutunda yuz okunur.
    d = scikar(d, kure(x, y, z, [s * 0.04, 0.548, 0.19], 0.017), 0.01);
  }
  return d;
}

function kuyruk(x, y, z) {
  let d = Infinity;
  for (let i = 0; i + 1 < KUYRUK.length; i++) {
    const r1 = 0.026 - i * 0.0016, r2 = 0.026 - (i + 1) * 0.0016;
    d = smin(d, konikKapsul(x, y, z, KUYRUK[i], KUYRUK[i + 1], r1, r2), 0.012);
  }
  return d;
}

/** Saf kedi SDF'i (yerel m, iceride negatif). */
export function kediSdf(x, y, z) {
  let d = smin(govde(x, y, z), bas(x, y, z), 0.035);
  d = smin(d, bacaklar(x, y, z), 0.025);
  d = smin(d, kuyruk(x, y, z), 0.02);
  return Math.max(d, -y);
}

/** Kedi agi (saf, init basina bir kez): {konum, normal, indeks}. */
export function kediAgi(hucre = HUCRE) {
  return yuzeyAgi(kediSdf, KUTU.min, KUTU.max, hucre);
}

/** @param {object} ctx @param {object} [ham] */
export function kur(ctx, ham) {
  const { THREE } = ctx;
  const a = ayarCoz(ham);
  const mesh = golgeli(new THREE.Mesh(agGeometri(THREE, kediAgi()), kil(ctx, 0.7, 0.6)));
  mesh.name = 'ff-kedi';
  const nesne = new THREE.Group();
  nesne.add(mesh);
  yerlestir(nesne, a);
  return { nesne, ekler: [], hedef: hedefNoktasi(ctx, nesne, 0.55) };
}
