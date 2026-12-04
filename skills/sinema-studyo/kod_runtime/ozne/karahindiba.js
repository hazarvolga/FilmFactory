// Karahindiba: kavisli sap, kucuk cicek tablasi ve fibonacci kure uzerinde ornekli tohumlar (ince sap + semsiye).
// Tohumlar `userData.ffParcalar.mesh`: parcaciga_dagilma onlari ruzgarla ucurur.
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { ayarCoz, golgeli, hedefNoktasi, kil, yerlestir } from './ortak.js';

export const TOHUM = 320;
const BAS_Y = 1.05;
const BAS_R = 0.035;
const ALTIN_ACI = Math.PI * (3 - Math.sqrt(5));

/** i. tohumun birim yonu (fibonacci kure, saf). */
export function tohumYonu(i, n = TOHUM) {
  const y = 1 - (2 * (i + 0.5)) / n;
  const r = Math.sqrt(Math.max(0, 1 - y * y));
  const a = i * ALTIN_ACI;
  return [Math.cos(a) * r, y, Math.sin(a) * r];
}

function tohumGeo(THREE) {
  const sap = new THREE.CylinderGeometry(0.0012, 0.0012, 0.11, 4, 1, true);
  sap.translate(0, 0.055, 0);
  const semsiye = new THREE.ConeGeometry(0.032, 0.018, 10, 1, true);
  semsiye.rotateX(Math.PI);
  semsiye.translate(0, 0.118, 0);
  const g = mergeGeometries([sap, semsiye]);
  sap.dispose();
  semsiye.dispose();
  return g;
}

function sapKur(ctx) {
  const { THREE } = ctx;
  const egri = new THREE.CatmullRomCurve3([new THREE.Vector3(0, 0, 0), new THREE.Vector3(0.03, 0.35, 0),
    new THREE.Vector3(0.02, 0.75, 0.01), new THREE.Vector3(0, BAS_Y, 0)]);
  return golgeli(new THREE.Mesh(new THREE.TubeGeometry(egri, 48, 0.008, 8), kil(ctx, 0.45, 0.7)));
}

/** @param {object} ctx @param {object} [ham] */
export function kur(ctx, ham) {
  const { THREE } = ctx;
  const a = ayarCoz(ham);
  const nesne = new THREE.Group();
  const sap = sapKur(ctx);
  const tabla = golgeli(new THREE.Mesh(new THREE.SphereGeometry(BAS_R, 24, 12), kil(ctx, 0.55, 0.8)));
  tabla.position.y = BAS_Y;
  const mat = new THREE.MeshStandardNodeMaterial({ color: new THREE.Color(0.92, 0.92, 0.9), roughness: 0.85, side: THREE.DoubleSide });
  const tohum = new THREE.InstancedMesh(tohumGeo(THREE), mat, TOHUM);
  tohum.castShadow = true;
  const mx = new THREE.Matrix4(), q = new THREE.Quaternion(), y = new THREE.Vector3(0, 1, 0), d = new THREE.Vector3();
  const r = ctx.prng('ozne:karahindiba');
  for (let i = 0; i < TOHUM; i++) {
    d.set(...tohumYonu(i)).normalize();
    q.setFromUnitVectors(y, d);
    const s = 0.85 + r() * 0.3;
    mx.compose(new THREE.Vector3(d.x * BAS_R, BAS_Y + d.y * BAS_R, d.z * BAS_R), q, new THREE.Vector3(s, s, s));
    tohum.setMatrixAt(i, mx);
  }
  tohum.instanceMatrix.needsUpdate = true;
  tohum.name = 'ff-karahindiba-tohum';
  nesne.add(sap, tabla, tohum);
  nesne.userData.ffParcalar = { mesh: tohum };
  yerlestir(nesne, a);
  return { nesne, ekler: [], hedef: hedefNoktasi(ctx, tohum, 0.5) };
}
