// Karli vadi arazisi: fbm yukseklik alani, z boyunca uzanan vadi kesiti (orta duz, yanlar dik). Malzeme egime gore
// kar (duz) ile kaya (dik) arasinda karisir; ikisi de notr (beyaz/gri), renk tonu yok.
import { ayarCoz, yerlestir } from './ortak.js';

export const BOYUT = 120;
const SEGMENT = 220;
const VADI_GENISLIK = 6;
const YAMAC = 26;

/** Saf yukseklik (yerel m): vadi tabani ~0, yamaclar x ile yukselir, fbm ayrinti. */
export function yukseklik(gurultu, x, z) {
  const u = Math.max(0, Math.abs(x) - VADI_GENISLIK) / (BOYUT / 2 - VADI_GENISLIK);
  const yamac = Math.pow(u, 1.4) * YAMAC;
  const detay = gurultu.fbm3(x * 0.045, 0.3, z * 0.045, 5) * (2 + u * 9);
  const taban = gurultu.fbm3(x * 0.2, 1.7, z * 0.2, 3) * 0.25;
  return yamac + detay * Math.min(1, u * 3 + 0.15) + taban;
}

/** @param {object} ctx @param {object} [ham] */
export function kur(ctx, ham) {
  const { THREE, TSL } = ctx;
  const a = ayarCoz(ham);
  const geo = new THREE.PlaneGeometry(BOYUT, BOYUT, SEGMENT, SEGMENT);
  geo.rotateX(-Math.PI / 2);
  const p = geo.attributes.position;
  for (let i = 0; i < p.count; i++) p.setY(i, yukseklik(ctx.gurultu, p.getX(i), p.getZ(i)));
  geo.computeVertexNormals();
  const { normalWorld, mix, smoothstep, color, float } = TSL;
  const kar = smoothstep(0.55, 0.8, normalWorld.y);
  const mat = new THREE.MeshStandardNodeMaterial();
  mat.colorNode = mix(color(new THREE.Color(0.32, 0.32, 0.33)), color(new THREE.Color(0.9, 0.9, 0.91)), kar);
  mat.roughnessNode = mix(float(0.9), float(0.75), kar);
  const mesh = new THREE.Mesh(geo, mat);
  mesh.receiveShadow = true;
  mesh.castShadow = true;
  mesh.name = 'ff-arazi';
  const nesne = new THREE.Group();
  nesne.add(mesh);
  yerlestir(nesne, a);
  const h0 = yukseklik(ctx.gurultu, 0, 0) * a.olcek + a.konum[1];
  return { nesne, ekler: [], hedef: [a.konum[0], h0 + 1.5 * a.olcek, a.konum[2] - 20 * a.olcek], zeminYuksekligi: h0 };
}
