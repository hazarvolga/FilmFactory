// Kedi silueti: oturan kedi, basit hacimlerden (govde, gogus, bas, kulaklar, bacaklar, kuyruk). Hologram ve nokta
// bulutu icin okunur bir siluet; notr kil malzemesi.
import { ayarCoz, golgeli, hedefNoktasi, kil, yerlestir } from './ortak.js';

function parca(ctx, geo, mat, [x, y, z], [sx, sy, sz] = [1, 1, 1], [rx, ry, rz] = [0, 0, 0]) {
  const m = golgeli(new ctx.THREE.Mesh(geo, mat));
  m.position.set(x, y, z);
  m.scale.set(sx, sy, sz);
  m.rotation.set(rx, ry, rz);
  return m;
}

/** @param {object} ctx @param {object} [ham] */
export function kur(ctx, ham) {
  const { THREE } = ctx;
  const a = ayarCoz(ham);
  const mat = kil(ctx, 0.7, 0.6);
  const kure = new THREE.SphereGeometry(1, 40, 24);
  const nesne = new THREE.Group();
  nesne.add(
    parca(ctx, kure, mat, [0, 0.2, -0.05], [0.22, 0.2, 0.28]),
    parca(ctx, kure, mat, [0, 0.36, 0.08], [0.16, 0.22, 0.15], [-0.35, 0, 0]),
    parca(ctx, kure, mat, [0, 0.6, 0.14], [0.13, 0.115, 0.12]),
    parca(ctx, kure, mat, [0, 0.575, 0.245], [0.05, 0.04, 0.045]),
    parca(ctx, new THREE.ConeGeometry(0.045, 0.1, 16), mat, [-0.075, 0.71, 0.13], [1, 1, 0.6], [0, 0, 0.25]),
    parca(ctx, new THREE.ConeGeometry(0.045, 0.1, 16), mat, [0.075, 0.71, 0.13], [1, 1, 0.6], [0, 0, -0.25]),
    parca(ctx, new THREE.CylinderGeometry(0.035, 0.03, 0.3, 12), mat, [-0.07, 0.15, 0.17]),
    parca(ctx, new THREE.CylinderGeometry(0.035, 0.03, 0.3, 12), mat, [0.07, 0.15, 0.17]),
    parca(ctx, kure, mat, [-0.12, 0.06, -0.08], [0.08, 0.06, 0.14]),
    parca(ctx, kure, mat, [0.12, 0.06, -0.08], [0.08, 0.06, 0.14]),
  );
  const kuyruk = new THREE.CatmullRomCurve3([new THREE.Vector3(0.05, 0.06, -0.3), new THREE.Vector3(0.22, 0.03, -0.25),
    new THREE.Vector3(0.3, 0.02, -0.05), new THREE.Vector3(0.24, 0.03, 0.12)]);
  nesne.add(golgeli(new THREE.Mesh(new THREE.TubeGeometry(kuyruk, 32, 0.028, 10), mat)));
  yerlestir(nesne, a);
  return { nesne, ekler: [], hedef: hedefNoktasi(ctx, nesne, 0.5) };
}
