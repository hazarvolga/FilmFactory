// Kup izgarasi: N^3 ornekli kup; `userData.ffParcalar.mesh` patlama/dagilma donusumlerine parca olarak verilir.
import { ayarCoz, golgeli, hedefNoktasi, kil, yerlestir } from './ortak.js';

export const KENAR = 6;
const BOY = 0.2;
const ARALIK = 0.235;

/** i. kupun yerel merkezi (saf). */
export function kupMerkezi(i, n = KENAR) {
  const x = i % n, y = Math.floor(i / n) % n, z = Math.floor(i / (n * n));
  const o = ((n - 1) * ARALIK) / 2;
  return [x * ARALIK - o, y * ARALIK + BOY / 2, z * ARALIK - o];
}

/** @param {object} ctx @param {object} [ham] */
export function kur(ctx, ham) {
  const { THREE } = ctx;
  const a = ayarCoz(ham);
  const n = KENAR ** 3;
  const mesh = golgeli(new THREE.InstancedMesh(new THREE.BoxGeometry(BOY, BOY, BOY), kil(ctx, 0.75, 0.45), n));
  const mx = new THREE.Matrix4();
  for (let i = 0; i < n; i++) {
    mx.makeTranslation(...kupMerkezi(i));
    mesh.setMatrixAt(i, mx);
  }
  mesh.instanceMatrix.needsUpdate = true;
  mesh.name = 'ff-kup-izgara';
  const nesne = new THREE.Group();
  nesne.add(mesh);
  nesne.userData.ffParcalar = { mesh };
  yerlestir(nesne, a);
  return { nesne, ekler: [], hedef: hedefNoktasi(ctx, nesne, 0.5) };
}
