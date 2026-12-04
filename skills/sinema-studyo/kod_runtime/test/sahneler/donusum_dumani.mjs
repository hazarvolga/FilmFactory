// Render dumani: ctx.set.donusum adli donusum, notr gri kure uzerinde; koyu notr zemin, bloom.
export const duration = 2.0;

let don = null;

export async function init(ctx) {
  const { THREE, scene, camera, parca, set } = ctx;
  const ad = set?.donusum ?? 'akan_malzeme';
  parca.isik.kur({ anahtar_derece: [35, 40], anahtar_guc: 1, dolgu_orani: 0.3, arka_isik: true, hedef: [0, 0.8, 0], ortam_guc: 0.6 });
  scene.background = new THREE.Color(0.04, 0.04, 0.045);
  const zemin = new THREE.Mesh(new THREE.PlaneGeometry(20, 20), new THREE.MeshStandardNodeMaterial({ color: 0x3a3a3a, roughness: 0.9 }));
  zemin.rotation.x = -Math.PI / 2;
  zemin.receiveShadow = true;
  const hedef = new THREE.Group();
  const kure = new THREE.Mesh(new THREE.SphereGeometry(0.6, 64, 32), new THREE.MeshStandardNodeMaterial({ color: 0xb8b8b8, roughness: 0.5 }));
  kure.position.set(0, 1.0, 0);
  kure.castShadow = true;
  hedef.add(kure);
  scene.add(zemin, hedef);
  hedef.updateMatrixWorld(true);
  don = parca.donusum.kur(ad, hedef, { baslangic_s: 0.1, bitis_s: 1.9, parca_sayisi: 4000 });
  ctx.post.bloom({ esik: 0.9, guc: 0.5, yaricap: 0.4 });
  camera.position.set(0.4, 1.4, 4.2);
  camera.lookAt(0, 1.0, 0);
}

export function renderAt(t) {
  don.guncelle(t);
}
