// Render dumani: isik temeli + bloom + DOF. Onde net kure, arkada bulanik parlak kureler.
export const duration = 1.0;

let kure = null;

export async function init(ctx) {
  const { THREE, scene, camera, parca, post } = ctx;
  scene.background = new THREE.Color(0x15171a);
  parca.isik.kur({ anahtar_derece: [35, 40], anahtar_guc: 1.0, dolgu_orani: 0.3, arka_isik: true, hedef: [0, 0.6, 0] });
  kure = new THREE.Mesh(new THREE.SphereGeometry(0.6, 48, 24),
    new THREE.MeshStandardNodeMaterial({ color: 0xd9b24a, metalness: 1.0, roughness: 0.3 }));
  kure.position.set(0, 0.6, 0);
  kure.castShadow = true;
  scene.add(kure);
  const r = ctx.prng('isiklar');
  for (let i = 0; i < 12; i++) {
    const p = new THREE.Mesh(new THREE.SphereGeometry(0.12, 16, 8),
      new THREE.MeshBasicNodeMaterial({ color: new THREE.Color(4, 4, 4) }));
    p.position.set(-4 + r() * 8, 0.3 + r() * 2.5, -6 - r() * 6);
    scene.add(p);
  }
  const zemin = new THREE.Mesh(new THREE.PlaneGeometry(40, 40), new THREE.MeshStandardNodeMaterial({ color: 0x777777, roughness: 0.85 }));
  zemin.rotation.x = -Math.PI / 2;
  zemin.receiveShadow = true;
  scene.add(zemin);
  camera.position.set(0, 1.0, 3.2);
  camera.lookAt(0, 0.6, 0);
  post.bloom({ esik: 0.9, guc: 0.6, yaricap: 0.4 });
  post.dof({ odak_m: 3.2, f_stop: 1.8, lens_mm: 50 });
}

export function renderAt(t) {
  kure.rotation.y = t;
}
