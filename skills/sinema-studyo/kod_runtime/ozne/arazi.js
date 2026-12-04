// Karli vadi arazisi: z boyunca uzanan vadi kesiti. Yukseklik katmanli: genis yamac + keskin sirtli (ridged) dag
// gurultusu + fbm ayrinti; taban hafif dalgali kar. Malzeme egime gore kar (duz) ile kaya (dik) arasinda gurultuyle
// kirilarak karisir; kayada yatay tabakalanma. Arkada uc uzak sirt katmani (siluet), her biri uzakligiyla hava
// perspektifinde sise erir. Butun renkler notr (beyaz/gri), renk tonu yok.
import { arkaPlanIsaretle } from '../host/bindirme.js';
import { ayarCoz, yerlestir } from './ortak.js';

export const BOYUT = 120;
const SEGMENT = 240;
const VADI_GENISLIK = 6;
const YAMAC = 24;
// Uzak sirtlar: z (yerel m), yukseklik (m), hava perspektifi katsayisi (1/m).
export const SIRTLAR = Object.freeze([[-78, 20, 0.012], [-104, 30, 0.016], [-136, 44, 0.02]]);

/** Saf ridged (keskin sirtli) gurultu, [0,1]: 1-|n| karesi, oktavlar onceki oktavla agirliklanir. */
export function sirtli(gurultu, x, z, oktav = 5) {
  let f = 1, genlik = 0.5, toplam = 0, agirlik = 1, norm = 0;
  for (let i = 0; i < oktav; i++) {
    let n = 1 - Math.abs(gurultu.simplex3(x * f, 0.37 + i * 7.31, z * f));
    n *= n * agirlik;
    agirlik = Math.min(1, Math.max(0, n * 1.8));
    toplam += n * genlik;
    norm += genlik;
    f *= 2.03;
    genlik *= 0.5;
  }
  return toplam / norm;
}

/** Saf yukseklik (yerel m): vadi tabani ~0, yamaclar x ile yukselir, sirtli dag + fbm ayrinti. */
export function yukseklik(gurultu, x, z) {
  const u = Math.max(0, Math.abs(x) - VADI_GENISLIK) / (BOYUT / 2 - VADI_GENISLIK);
  const yamac = Math.pow(u, 1.35) * YAMAC;
  const dag = sirtli(gurultu, x * 0.022, z * 0.022, 5) * (4 + u * 16) * Math.min(1, u * 2.5);
  const detay = gurultu.fbm3(x * 0.06, 0.3, z * 0.06, 4) * (0.6 + u * 3);
  const taban = gurultu.fbm3(x * 0.12, 1.7, z * 0.12, 3) * 0.35;
  return yamac + dag + detay * Math.min(1, u * 3 + 0.2) + taban;
}

/** Saf uzak sirt profili (yerel m): x boyunca sirtli tepe hatti, 0..h. */
export function sirtProfili(gurultu, x, katman, h) {
  const s = sirtli(gurultu, x * 0.012 + katman * 13.7, katman * 3.1, 4);
  return h * (0.35 + 0.65 * s);
}

function malzeme(ctx, haze = null) {
  const { THREE, TSL } = ctx;
  const { normalWorld, positionWorld, mix, smoothstep, color, float, mx_noise_float, mx_fractal_noise_float, sin,
    cameraPosition, distance, exp, clamp } = TSL;
  const n1 = mx_noise_float(positionWorld.mul(0.12));
  const n2 = mx_fractal_noise_float(positionWorld.mul(0.55), 3, 2.0, 0.5, 1.0);
  const yukari = normalWorld.y.add(n2.mul(0.06)).add(clamp(positionWorld.y.sub(8).div(40), 0, 1).mul(0.08));
  const esik = n1.mul(0.1).add(0.72);
  const kar = smoothstep(esik, esik.add(0.1), yukari);
  const tabaka = sin(positionWorld.y.mul(1.9).add(n1.mul(3.5))).mul(0.035);
  const kaya = color(new THREE.Color(0.24, 0.24, 0.245)).add(tabaka).add(n2.mul(0.06));
  const karRenk = color(new THREE.Color(0.9, 0.9, 0.91)).sub(n2.mul(0.02));
  const mat = new THREE.MeshStandardNodeMaterial();
  let renk = mix(kaya, karRenk, kar);
  if (haze) {
    // Uzak sirt: sahne sisi (ustel kare) bu uzaklikta hepsini yutar; kendi yumusak hava perspektifiyle sise erir.
    const pay = float(1).sub(exp(distance(positionWorld, cameraPosition).mul(-haze.k)));
    renk = mix(renk, color(haze.renk), clamp(pay, 0, 0.97));
    mat.fog = false;
  }
  mat.colorNode = renk;
  mat.roughnessNode = mix(float(0.92), float(0.8), kar);
  return mat;
}

function sirtKur(ctx, katman, [z, h, k]) {
  const { THREE, scene } = ctx;
  const geo = new THREE.PlaneGeometry(BOYUT * 2.6, 40, 220, 8);
  geo.rotateX(-Math.PI / 2);
  const p = geo.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i), dz = p.getZ(i);
    const tepe = sirtProfili(ctx.gurultu, x, katman, h);
    const dus = Math.max(0, 1 - Math.abs(dz) / 20);
    p.setY(i, tepe * Math.pow(dus, 0.8) - 2 + ctx.gurultu.fbm3(x * 0.05, katman, dz * 0.05, 3) * 1.5 * dus);
  }
  geo.computeVertexNormals();
  const sis = scene.fog?.color ?? null;
  const mesh = new THREE.Mesh(geo, malzeme(ctx, sis ? { k, renk: sis.clone() } : null));
  mesh.position.z = z;
  mesh.name = `ff-arazi-sirt-${katman}`;
  return arkaPlanIsaretle(mesh);
}

/** @param {object} ctx @param {object} [ham] */
export function kur(ctx, ham) {
  const { THREE } = ctx;
  const a = ayarCoz(ham);
  const geo = new THREE.PlaneGeometry(BOYUT, BOYUT, SEGMENT, SEGMENT);
  geo.rotateX(-Math.PI / 2);
  const p = geo.attributes.position;
  for (let i = 0; i < p.count; i++) p.setY(i, yukseklik(ctx.gurultu, p.getX(i), p.getZ(i)));
  geo.computeVertexNormals();
  const mesh = new THREE.Mesh(geo, malzeme(ctx));
  mesh.receiveShadow = true;
  mesh.castShadow = true;
  mesh.name = 'ff-arazi';
  const nesne = new THREE.Group();
  nesne.add(mesh, ...SIRTLAR.map((s, i) => sirtKur(ctx, i, s)));
  yerlestir(nesne, a);
  const h0 = yukseklik(ctx.gurultu, 0, 0) * a.olcek + a.konum[1];
  return { nesne, ekler: [], hedef: [a.konum[0], h0 + 1.5 * a.olcek, a.konum[2] - 20 * a.olcek], zeminYuksekligi: h0 };
}
