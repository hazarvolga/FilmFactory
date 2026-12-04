// Render dumani: plan kamerasi host'ta (cfg.kamera). Derinlikte siralanmis notr gri sutunlar; modul kameraya dokunmaz.
export const duration = 2.0;

export function init(ctx) {
  const { THREE, scene, parca } = ctx;
  parca.isik.kur({ anahtar_derece: [35, 40], anahtar_guc: 1, dolgu_orani: 0.3, arka_isik: true, hedef: [0, 0.9, 0], ortam_guc: 0.7 });
  scene.background = new THREE.Color(0.05, 0.05, 0.055);
  const zemin = new THREE.Mesh(new THREE.PlaneGeometry(40, 40), new THREE.MeshStandardNodeMaterial({ color: 0x404040, roughness: 0.9 }));
  zemin.rotation.x = -Math.PI / 2;
  zemin.receiveShadow = true;
  scene.add(zemin);
  const mat = new THREE.MeshStandardNodeMaterial({ color: 0xb4b4b4, roughness: 0.55 });
  for (let i = 0; i < 7; i++) {
    const s = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.18, 1.8, 24), mat);
    s.position.set((i % 2 ? 1 : -1) * 0.9, 0.9, 3 - i * 1.6);
    s.castShadow = true;
    scene.add(s);
  }
  const kure = new THREE.Mesh(new THREE.SphereGeometry(0.45, 48, 24), mat);
  kure.position.set(0, 0.9, 0);
  kure.castShadow = true;
  scene.add(kure);
}

export function renderAt() {}
