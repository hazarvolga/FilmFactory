// Karahindiba: kavisli sap, cukurlu yuvarlak tabla ve fibonacci kure uzerinde tohumlar. Her tohum: kucuk ig bicimli
// meyve, ince uzun gaga (sap) ve ucunda semsiye (pappus) lifleri. Lifler sig, acik bir koni uzerinde prosedurel
// cizgilerdir (fwidth ile kenar yumusatilmis; alt piksel kalinlikta titremez). Tohum govdesi ve semsiye iki ayri ornekli
// mesh'tir, ayni matrisleri paylasir: `userData.ffParcalar = {mesh, esler:[semsiye], suzulme:true}`. Donusumler
// mesh'i surer ve matrisleri eslere kopyalar; suzulme bayragi tohumlari semsiye yukari, donerek suzdurur.
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { ayarCoz, golgeli, hedefNoktasi, kil, yerlestir } from './ortak.js';

export const TOHUM = 320;
export const LIF = 20;
const BAS_Y = 1.05;
const BAS_R = 0.035;
const GAGA = 0.1;
const SEMSIYE_R = 0.036;
const ALTIN_ACI = Math.PI * (3 - Math.sqrt(5));

/** i. tohumun birim yonu (fibonacci kure, saf). */
export function tohumYonu(i, n = TOHUM) {
  const y = 1 - (2 * (i + 0.5)) / n;
  const r = Math.sqrt(Math.max(0, 1 - y * y));
  const a = i * ALTIN_ACI;
  return [Math.cos(a) * r, y, Math.sin(a) * r];
}

/**
 * Lif deseni (saf): u cevre orani (0..1), w cizgi yari genisligi (lif birimi) -> 0..1 kaplama. Shader ayni bicimi
 * fwidth'li yazar; bu fonksiyon test ve belge icindir.
 */
export function lifKaplama(u, w = 0.06) {
  const f = (((u * LIF) % 1) + 1) % 1;
  return Math.max(0, 1 - Math.min(f, 1 - f) / w);
}

function govdeGeo(THREE) {
  const meyve = new THREE.LatheGeometry([[0, 0], [0.0032, 0.004], [0.0036, 0.011], [0.0018, 0.017], [0.0006, 0.019]]
    .map(([r, y]) => new THREE.Vector2(r, y)), 6);
  const gaga = new THREE.CylinderGeometry(0.0005, 0.0006, GAGA, 3, 1, true);
  gaga.translate(0, 0.019 + GAGA / 2, 0);
  for (const g of [meyve, gaga]) g.deleteAttribute('uv');
  const g = mergeGeometries([meyve, gaga]);
  meyve.dispose();
  gaga.dispose();
  return g;
}

function semsiyeGeo(THREE) {
  // Ucu gaganin ucunda, agzi disari bakan sig koni (pappus); ucta kucuk bir tutam.
  const g = new THREE.ConeGeometry(SEMSIYE_R, 0.016, 48, 1, true);
  g.rotateX(Math.PI);
  g.translate(0, 0.019 + GAGA + 0.008, 0);
  return g;
}

function semsiyeMalzeme(ctx) {
  const { THREE, TSL } = ctx;
  const { uv, fract, min, fwidth, smoothstep, float, max } = TSL;
  const a = uv().x.mul(LIF);
  const f = fract(a);
  const uzak = min(f, float(1).sub(f));
  const genislik = max(fwidth(a).mul(0.9), 0.035);
  const cizgi = float(1).sub(smoothstep(genislik.mul(0.4), genislik, uzak));
  // Kenara dogru lif uclari incelir ve hafif seyrelir (uv.y: 0 agiz kenari, 1 uc).
  const uc = smoothstep(0.0, 0.25, uv().y);
  const mat = new THREE.MeshStandardNodeMaterial({ color: new THREE.Color(0.95, 0.95, 0.93), roughness: 0.7,
    side: THREE.DoubleSide, transparent: true, depthWrite: false });
  mat.opacityNode = cizgi.mul(uc.mul(0.35).add(0.6));
  mat.name = 'ff-karahindiba-semsiye';
  return mat;
}

function sapKur(ctx) {
  const { THREE } = ctx;
  const egri = new THREE.CatmullRomCurve3([new THREE.Vector3(0, 0, 0), new THREE.Vector3(0.03, 0.35, 0),
    new THREE.Vector3(0.02, 0.75, 0.01), new THREE.Vector3(0, BAS_Y - BAS_R * 0.6, 0)]);
  return golgeli(new THREE.Mesh(new THREE.TubeGeometry(egri, 64, 0.008, 10), kil(ctx, 0.45, 0.7)));
}

function tablaKur(ctx) {
  const { THREE, TSL } = ctx;
  const mat = kil(ctx, 0.58, 0.85);
  // Tohum yuvalari: hucresel gurultuyle cukurlu yuzey (yalniz deger farki, ton yok).
  const cukur = TSL.mx_worley_noise_float(TSL.positionLocal.mul(260));
  mat.colorNode = TSL.color(new THREE.Color(0.58, 0.58, 0.56)).mul(TSL.smoothstep(0.0, 0.5, cukur).mul(0.45).add(0.55));
  const tabla = golgeli(new THREE.Mesh(new THREE.SphereGeometry(BAS_R, 32, 16), mat));
  tabla.position.y = BAS_Y;
  return tabla;
}

/** @param {object} ctx @param {object} [ham] */
export function kur(ctx, ham) {
  const { THREE } = ctx;
  const a = ayarCoz(ham);
  const nesne = new THREE.Group();
  const tohum = new THREE.InstancedMesh(govdeGeo(THREE), kil(ctx, 0.5, 0.75), TOHUM);
  const semsiye = new THREE.InstancedMesh(semsiyeGeo(THREE), semsiyeMalzeme(ctx), TOHUM);
  tohum.castShadow = true;
  semsiye.renderOrder = 1;
  const mx = new THREE.Matrix4(), q = new THREE.Quaternion(), y = new THREE.Vector3(0, 1, 0), d = new THREE.Vector3();
  const r = ctx.prng('ozne:karahindiba');
  for (let i = 0; i < TOHUM; i++) {
    d.set(...tohumYonu(i)).normalize();
    q.setFromUnitVectors(y, d);
    const s = 0.85 + r() * 0.3;
    mx.compose(new THREE.Vector3(d.x * BAS_R * 0.92, BAS_Y + d.y * BAS_R * 0.92, d.z * BAS_R * 0.92), q,
      new THREE.Vector3(s, s, s));
    tohum.setMatrixAt(i, mx);
    semsiye.setMatrixAt(i, mx);
  }
  tohum.instanceMatrix.needsUpdate = true;
  semsiye.instanceMatrix.needsUpdate = true;
  tohum.name = 'ff-karahindiba-tohum';
  semsiye.name = 'ff-karahindiba-semsiye';
  nesne.add(sapKur(ctx), tablaKur(ctx), tohum, semsiye);
  nesne.userData.ffParcalar = { mesh: tohum, esler: [semsiye], suzulme: true };
  yerlestir(nesne, a);
  return { nesne, ekler: [], hedef: hedefNoktasi(ctx, tohum, 0.5) };
}
