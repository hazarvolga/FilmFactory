// Manga / cizgi roman: basamakli (toon) isik, golge bolgesinde ekran tonu (screentone) noktalari, derinlige gore
// incelen siluet murekkebi (ters kabuk: dunya biriminde sabit kalinlik, uzakta ince yakinda kalin) ve fonda odak hiz
// cizgileri. Hepsi malzeme ve geometridir; malzemenin kendi rengi korunur, sahneye ton basilmaz. Ic cizgiler
// ctx.post.kontur ile post zincirine eklenir.
import { arkaPlanIsaretle } from '../../host/bindirme.js';

export const KURALLAR = Object.freeze({ isik_basamaklari: 3, kontur: Object.freeze({ acik: true, kalinlik_px: 1.5 }) });
const GOLGE = 0.36;
const KAGIT = 0.93;
export const KABUK_M = 0.012; // siluet murekkebi kalinligi (dunya m)
const TON_ARALIK_PX = 7; // ekran tonu nokta araligi (ic cozunurluk pikseli)
const HIZ_CIZGISI = 150;

/**
 * Basamak dokusunun texel degerleri (saf). Toon dokusu N.L*0.5+0.5 ile orneklenir: ilk yari (N.L<0) golge,
 * ikinci yari n-1 artan basamak.
 * @param {number} n basamak sayisi (2..6)
 * @returns {number[]} 0..1
 */
export function basamakDegerleri(n) {
  const b = Math.min(6, Math.max(2, Math.round(n)));
  const golge = Array(b - 1).fill(GOLGE);
  const isik = Array.from({ length: b - 1 }, (_, i) => GOLGE + ((1 - GOLGE) * (i + 1)) / (b - 1));
  return [...golge, ...isik];
}

/** Saf ekran tonu nokta yaricapi (hucre birimi, 0..0.5): N.L dustukce noktalar buyur; isikta nokta yok. */
export function tonYaricapi(ndl) {
  const k = Math.min(1, Math.max(0, (0.45 - ndl) / 0.75));
  return 0.48 * Math.sqrt(k);
}

/** NearestFilter tek satirlik basamak dokusu. */
export function basamakDokusu(THREE, n) {
  const d = basamakDegerleri(n);
  const veri = new Uint8Array(d.length * 4);
  d.forEach((v, i) => { const x = Math.round(v * 255); veri.set([x, x, x, 255], i * 4); });
  const doku = new THREE.DataTexture(veri, d.length, 1, THREE.RGBAFormat);
  doku.minFilter = THREE.NearestFilter;
  doku.magFilter = THREE.NearestFilter;
  doku.generateMipmaps = false;
  doku.needsUpdate = true;
  return doku;
}

const RENKLER = ['color', 'emissive'];
const AYNEN = ['colorNode', 'emissiveNode', 'maskNode', 'positionNode', 'map', 'side', 'transparent', 'opacity', 'alphaTest',
  'depthWrite'];

/** Ekran tonu carpani dugumu: anahtar isik yonu L (dunya) ile golgede 45 derece donuk nokta deseni. */
function tonDugumu(TSL, L) {
  const { normalWorld, dot, vec3, vec2, screenCoordinate, fract, length, fwidth, smoothstep, float, max, sqrt, clamp } = TSL;
  const ndl = dot(normalWorld, vec3(...L));
  const k = clamp(float(0.45).sub(ndl).div(0.75), 0, 1);
  const r = sqrt(k).mul(0.48);
  const p = screenCoordinate.xy.div(TON_ARALIK_PX);
  const q = vec2(p.x.add(p.y), p.y.sub(p.x)).mul(0.7071);
  const d = length(fract(q).sub(0.5));
  const aa = max(fwidth(d), 1e-3);
  const nokta = float(1).sub(smoothstep(r.sub(aa), r.add(aa), d));
  return float(1).sub(nokta.mul(0.78));
}

/** Standart malzemeyi ayni gorunur ozelliklerle toon malzemeye cevirir (yeni malzeme; dugumler paylasilir). */
export function toonMalzeme(THREE, kaynak, doku, ton = null, TSL = null) {
  const m = new THREE.MeshToonNodeMaterial({ gradientMap: doku });
  for (const a of RENKLER) if (kaynak[a]?.isColor) m[a] = kaynak[a].clone();
  for (const a of AYNEN) if (kaynak[a] !== undefined && kaynak[a] !== null) m[a] = kaynak[a];
  if (ton && TSL) m.colorNode = (kaynak.colorNode ?? TSL.color(m.color)).mul(ton);
  m.name = `${kaynak.name || 'malzeme'}-toon`;
  return m;
}

function anahtarYonu(scene) {
  let enGuclu = null;
  scene.traverse((o) => { if (o.isDirectionalLight && (!enGuclu || o.intensity > enGuclu.intensity)) enGuclu = o; });
  if (!enGuclu) return [0.5, 0.75, 0.43];
  const d = enGuclu.position.clone().sub(enGuclu.target.position).normalize();
  return [d.x, d.y, d.z];
}

function kabukGerekli(o) {
  return o.isMesh && !o.userData.ffMangaKabuk && o.geometry?.attributes?.normal && o.geometry.type !== 'PlaneGeometry'
    && o.material?.isMeshToonNodeMaterial && !o.material.transparent;
}

/** Ters kabuk: arka yuzleri normal boyunca KABUK_M disari itilmis siyah kopya. Ornekli mesh matrisleri paylasilir. */
function kabukEkle(ctx, o, mat) {
  const { THREE } = ctx;
  const kabuk = o.isInstancedMesh ? new THREE.InstancedMesh(o.geometry, mat, o.count) : new THREE.Mesh(o.geometry, mat);
  if (o.isInstancedMesh) kabuk.instanceMatrix = o.instanceMatrix;
  kabuk.userData.ffMangaKabuk = true;
  kabuk.frustumCulled = false;
  kabuk.name = `${o.name || 'mesh'}-kabuk`;
  o.add(kabuk);
  return kabuk;
}

/**
 * Kabuk malzemesi; kaynak malzemenin erime maskesini (maskNode, ornegin parcaciga_dagilma) ve alfa testini tasir:
 * ozne dagildikca kabuk da erir, yerinde bos siyah siluet kalmaz.
 */
function kabukMalzemesi(ctx, olcek, kaynak) {
  const { THREE, TSL } = ctx;
  const mat = new THREE.MeshBasicNodeMaterial({ color: 0x000000, side: THREE.BackSide });
  mat.positionNode = TSL.positionLocal.add(TSL.normalLocal.mul(KABUK_M / Math.max(1e-4, olcek)));
  mat.maskNode = kaynak?.maskNode ?? null;
  mat.alphaTestNode = kaynak?.alphaTestNode ?? null;
  mat.fog = false;
  return mat;
}

/** Fon: ekran uzayinda odak hiz cizgileri (merkez bos), kagit renginde kure; bindirmede arka plan. */
function hizCizgisiKur(ctx, kagit) {
  const { THREE, TSL } = ctx;
  const { screenUV, vec2, atan, length, fract, floor, hash, smoothstep, abs, float, mix, color, step, fwidth, max } = TSL;
  const p = screenUV.sub(0.5).mul(vec2(ctx.width / ctx.height, 1));
  const a = atan(p.y, p.x).div(Math.PI * 2).add(0.5).mul(HIZ_CIZGISI);
  const sira = floor(a);
  const h1 = hash(sira.add(7)), h2 = hash(sira.add(91));
  const genislik = h1.mul(0.3).add(0.06);
  const f = abs(fract(a).sub(0.5));
  const cizgi = float(1).sub(smoothstep(genislik.mul(0.5), genislik.mul(0.5).add(max(fwidth(a), 1e-3)), f));
  const r0 = h2.mul(0.22).add(0.3);
  const gorunur = step(0.42, h1).mul(smoothstep(r0, r0.add(0.18), length(p)));
  const mat = new THREE.MeshBasicNodeMaterial({ side: THREE.BackSide, depthWrite: false });
  mat.colorNode = mix(color(kagit), color(new THREE.Color(0.04, 0.04, 0.04)), cizgi.mul(gorunur).mul(0.85));
  mat.fog = false;
  const kure = new THREE.Mesh(new THREE.SphereGeometry(900, 32, 16), mat);
  kure.renderOrder = -10;
  kure.frustumCulled = false;
  kure.name = 'ff-manga-hiz-cizgisi';
  return arkaPlanIsaretle(kure);
}

/**
 * Sahnedeki standart malzemeleri toon'a cevirir (golgede ekran tonu), siluet kabuklarini ekler, fona hiz cizgisi
 * koyar ve ic konturu acar.
 * @param {object} ctx @param {object} [sahne] {ozne, atmosfer, donusum, ekran_tonu?:boolean, hiz_cizgisi?:boolean,
 *   kabuk?:boolean}
 */
export function uygula(ctx, sahne = {}) {
  const { THREE, TSL, scene } = ctx;
  const doku = basamakDokusu(THREE, KURALLAR.isik_basamaklari);
  if (!scene.background) scene.background = new THREE.Color(KAGIT, KAGIT, KAGIT * 0.99);
  const ton = sahne.ekran_tonu === false ? null : tonDugumu(TSL, anahtarYonu(scene));
  const cevrilen = new Map();
  scene.traverse((o) => {
    if (!o.isMesh || !o.material?.isMeshStandardNodeMaterial) return;
    if (!cevrilen.has(o.material)) cevrilen.set(o.material, toonMalzeme(THREE, o.material, doku, ton, TSL));
    o.material = cevrilen.get(o.material);
  });
  const kabuklar = [];
  if (sahne.kabuk !== false) {
    const adaylar = [];
    scene.traverse((o) => { if (kabukGerekli(o)) adaylar.push(o); });
    for (const o of adaylar) {
      o.updateMatrixWorld(true);
      kabuklar.push(kabukEkle(ctx, o, kabukMalzemesi(ctx, o.matrixWorld.getMaxScaleOnAxis(), o.material)));
    }
  }
  if (sahne.hiz_cizgisi !== false) {
    const kagit = scene.background?.isColor ? scene.background.clone() : new THREE.Color(KAGIT, KAGIT, KAGIT);
    scene.add(hizCizgisiKur(ctx, kagit));
  }
  // Kagit fonda parlama halesi cizgiyi yumusatir: manga karesinde bloom kapali.
  ctx.post.bloom(null);
  // Ortam ortusu (GTAO) kagit fonda kirli, yumusak gri lekeler birakir; manga golgesi ekran tonu ve duz dusen
  // golgeyle verilir: AO kapali.
  ctx.post.ao(null);
  if (KURALLAR.kontur.acik) ctx.post.kontur({ kalinlik_px: KURALLAR.kontur.kalinlik_px, esik: 0.5 });
  return { ad: 'manga', cevrilen: cevrilen.size, kabuk: kabuklar.length, sahne: Boolean(sahne.ozne), guncelle() {} };
}
