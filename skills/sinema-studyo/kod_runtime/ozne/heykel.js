// Heykel: klasik amfora (mermer). Torna profili yalniz baslangic: alt govdede yivler (oyuk), omuzda dalgali kabartma
// kusagi ve iki boncuk halka, agiz dudagi, iki kulp, tohumlu gurultu yer degistirme. Ayri kaide: kare taban, silmeli
// tambur, ust tabla. Donusumler yalniz govdeyi (nesne) hedefler; kaide sahnede kalir.
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { mergeVertices } from 'three/addons/utils/BufferGeometryUtils.js';
import { ayarCoz, golgeli, hedefNoktasi, mermer, yerlestir } from './ortak.js';

// Profil (yaricap, yukseklik) m: ayak, govde, omuz, boyun, dudak, ic agiz.
const PROFIL = [[0.0, 0], [0.19, 0], [0.2, 0.025], [0.17, 0.05], [0.11, 0.08], [0.095, 0.13], [0.13, 0.2], [0.21, 0.32],
  [0.28, 0.47], [0.32, 0.62], [0.33, 0.74], [0.31, 0.87], [0.26, 0.98], [0.18, 1.07], [0.125, 1.14], [0.112, 1.25],
  [0.125, 1.33], [0.175, 1.38], [0.19, 1.41], [0.17, 1.44], [0.12, 1.43], [0.1, 1.38], [0.0, 1.34]];
export const KAIDE_Y = 0.9;
const YIV_SAYISI = 22;
const KABARTMA_DALGA = 18;

/** Profil noktalarini yumusak egriden Vector2 dizisine cevirir (saf, n nokta). */
export function profil(THREE, n = 140) {
  const egri = new THREE.SplineCurve(PROFIL.map(([r, y]) => new THREE.Vector2(r, y)));
  return egri.getSpacedPoints(n - 1).map((v) => new THREE.Vector2(Math.max(0, v.x), v.y));
}

const pencere = (y, a, b, w) => Math.min(1, Math.max(0, (y - a) / w)) * Math.min(1, Math.max(0, (b - y) / w));

/**
 * Saf yuzey yaricap carpani: yivler (alt govde), kabartma kusagi ve boncuk halkalar (omuz). theta radyan, y m.
 * @returns {number} r carpani (1 = profil)
 */
export function yuzeyCarpani(theta, y) {
  const yiv = pencere(y, 0.24, 0.66, 0.06) * (0.5 + 0.5 * Math.cos(theta * YIV_SAYISI));
  const kusak = pencere(y, 0.8, 0.94, 0.012);
  const dalga = 0.5 + 0.5 * Math.sin(theta * KABARTMA_DALGA + Math.sin((y - 0.8) * 45) * 1.6);
  const boncuk = Math.exp(-(((y - 0.78) / 0.008) ** 2)) + Math.exp(-(((y - 0.96) / 0.008) ** 2));
  return 1 - 0.035 * yiv + 0.022 * kusak * dalga + 0.018 * boncuk;
}

function govdeGeo(THREE, gurultu) {
  let geo = new THREE.LatheGeometry(profil(THREE), 192);
  geo.deleteAttribute('uv');
  geo.deleteAttribute('normal');
  geo = mergeVertices(geo, 1e-5);
  const p = geo.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i), y = p.getY(i), z = p.getZ(i);
    const r = Math.hypot(x, z);
    if (r < 1e-4) continue;
    const g = yuzeyCarpani(Math.atan2(z, x), y) * (1 + gurultu.fbm3(x * 6, y * 6, z * 6, 3) * 0.008);
    p.setXYZ(i, x * g, y, z * g);
  }
  geo.computeVertexNormals();
  return geo;
}

function kulpKur(ctx, aci, mat) {
  const { THREE } = ctx;
  const c = Math.cos(aci), s = Math.sin(aci);
  const nokta = (r, y) => new THREE.Vector3(r * c, y, r * s);
  const egri = new THREE.CatmullRomCurve3([nokta(0.255, 0.95), nokta(0.36, 1.02), nokta(0.385, 1.16), nokta(0.3, 1.27),
    nokta(0.13, 1.28)]);
  return golgeli(new THREE.Mesh(new THREE.TubeGeometry(egri, 64, 0.022, 12), mat));
}

function kaideKur(ctx, mat) {
  const { THREE } = ctx;
  const kaide = new THREE.Group();
  const taban = golgeli(new THREE.Mesh(new RoundedBoxGeometry(0.8, 0.12, 0.8, 3, 0.012), mat));
  taban.position.y = 0.06;
  const tambur = new THREE.LatheGeometry([[0.36, 0.12], [0.36, 0.15], [0.33, 0.17], [0.3, 0.2], [0.29, 0.7], [0.31, 0.73],
    [0.34, 0.75], [0.34, 0.78]].map(([r, y]) => new THREE.Vector2(r, y)), 96);
  const ust = golgeli(new THREE.Mesh(new RoundedBoxGeometry(0.72, 0.12, 0.72, 3, 0.012), mat));
  ust.position.y = 0.84;
  kaide.add(taban, golgeli(new THREE.Mesh(tambur, mat)), ust);
  return kaide;
}

/** @param {object} ctx @param {object} [ham] */
export function kur(ctx, ham) {
  const { THREE } = ctx;
  const a = ayarCoz(ham);
  const tas = mermer(ctx, { olcek: 1.4, puruz: 0.3 });
  const govde = golgeli(new THREE.Mesh(govdeGeo(THREE, ctx.gurultu), tas));
  govde.name = 'ff-heykel';
  const nesne = new THREE.Group();
  nesne.add(govde, kulpKur(ctx, 0, tas), kulpKur(ctx, Math.PI, tas));
  nesne.children.forEach((m) => { m.position.y = KAIDE_Y; });
  const kaide = kaideKur(ctx, mermer(ctx, { olcek: 1.1, puruz: 0.38 }));
  yerlestir(nesne, a);
  yerlestir(kaide, a);
  return { nesne, ekler: [kaide], hedef: hedefNoktasi(ctx, nesne, 0.5) };
}
