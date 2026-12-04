// Kup izgarasi: N^3 ornekli, pah kirilmis (RoundedBox) kupler; boyutlari tohumlu cesitli, malzeme ornek basina
// metal ya da mat (ornek indeksinin hash'i, belirlenimci). Merkezde parlak bir cekirdek (emissive + nokta isik):
// kupler kapaliyken araliklardan sizar, patlamada acilir. `userData.ffParcalar.mesh` patlama/dagilma donusumlerine
// parca olarak verilir; `userData.ffCekirdek.parlaklik(k)` donusumun cekirdegi guclendirmesi icindir.
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { ayarCoz, golgeli, hedefNoktasi, yerlestir } from './ortak.js';

export const KENAR = 6;
const BOY = 0.2;
const ARALIK = 0.235;
export const METAL_ORANI = 0.4;
const CEKIRDEK_R = 0.11;
const CEKIRDEK_ISIK = 6;
const CEKIRDEK_ISIMA = 9;

/** i. kupun yerel merkezi (saf). */
export function kupMerkezi(i, n = KENAR) {
  const x = i % n, y = Math.floor(i / n) % n, z = Math.floor(i / (n * n));
  const o = ((n - 1) * ARALIK) / 2;
  return [x * ARALIK - o, y * ARALIK + BOY / 2, z * ARALIK - o];
}

/** Saf boyut carpani: u in [0,1) -> 0.5 .. 1.12 (cogu tam boy, bir kismi kucuk kirik parca). */
export function boyutCarpani(u) {
  return u < 0.3 ? 0.5 + u * 1.2 : 0.9 + (u - 0.3) * 0.31;
}

function malzeme(ctx) {
  const { THREE, TSL } = ctx;
  const { hash, instanceIndex, step, mix, float, color } = TSL;
  const metal = step(float(1 - METAL_ORANI), hash(instanceIndex.add(17)));
  const ince = hash(instanceIndex.add(311)).mul(0.08);
  const mat = new THREE.MeshStandardNodeMaterial({ color: new THREE.Color(0.72, 0.72, 0.72), roughness: 0.6 });
  mat.colorNode = mix(color(new THREE.Color(0.6, 0.6, 0.6)).add(ince), color(new THREE.Color(0.88, 0.88, 0.88)), metal);
  mat.metalnessNode = metal;
  mat.roughnessNode = mix(float(0.78), float(0.2).add(ince), metal);
  mat.name = 'ff-kup';
  return mat;
}

function cekirdekKur(ctx, merkez) {
  const { THREE, TSL } = ctx;
  const guc = TSL.uniform(1);
  const mat = new THREE.MeshBasicNodeMaterial();
  mat.colorNode = TSL.color(new THREE.Color(1, 1, 1)).mul(guc.mul(CEKIRDEK_ISIMA));
  const kure = new THREE.Mesh(new THREE.IcosahedronGeometry(CEKIRDEK_R, 3), mat);
  const isik = new THREE.PointLight(0xffffff, CEKIRDEK_ISIK, 0, 2);
  const grup = new THREE.Group();
  grup.add(kure, isik);
  grup.position.set(...merkez);
  grup.name = 'ff-kup-cekirdek';
  return {
    grup,
    parlaklik(k) {
      guc.value = k;
      isik.intensity = CEKIRDEK_ISIK * k;
    },
  };
}

/** @param {object} ctx @param {object} [ham] */
export function kur(ctx, ham) {
  const { THREE } = ctx;
  const a = ayarCoz(ham);
  const n = KENAR ** 3;
  const mesh = golgeli(new THREE.InstancedMesh(new RoundedBoxGeometry(BOY, BOY, BOY, 2, BOY * 0.12), malzeme(ctx), n));
  const mx = new THREE.Matrix4(), q = new THREE.Quaternion(), s = new THREE.Vector3(), p = new THREE.Vector3();
  const r = ctx.prng('ozne:kup_izgara:boyut');
  for (let i = 0; i < n; i++) {
    const b = boyutCarpani(r());
    mx.compose(p.set(...kupMerkezi(i)), q, s.set(b, b, b));
    mesh.setMatrixAt(i, mx);
  }
  mesh.instanceMatrix.needsUpdate = true;
  mesh.name = 'ff-kup-izgara';
  const cekirdek = cekirdekKur(ctx, [0, ((KENAR - 1) * ARALIK) / 2 + BOY / 2, 0]);
  cekirdek.parlaklik(0.35);
  const nesne = new THREE.Group();
  nesne.add(mesh, cekirdek.grup);
  nesne.userData.ffParcalar = { mesh };
  nesne.userData.ffCekirdek = { parlaklik: cekirdek.parlaklik };
  yerlestir(nesne, a);
  return { nesne, ekler: [], hedef: hedefNoktasi(ctx, mesh, 0.5) };
}
