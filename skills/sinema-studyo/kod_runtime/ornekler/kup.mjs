// En kucuk gecerli sahne modulu (S1): donen kup, zemin, anahtar ve gok isigi.
export const duration = 2.0;

let kup = null;

export async function init(ctx) {
  const { THREE, scene, camera } = ctx;
  scene.background = new THREE.Color(0x1d2024);
  const anahtar = new THREE.DirectionalLight(0xffffff, 2.6);
  anahtar.position.set(3, 5, 4);
  anahtar.castShadow = true;
  scene.add(anahtar);
  scene.add(new THREE.HemisphereLight(0xe8eef8, 0x2a2a2a, 0.7));
  kup = new THREE.Mesh(
    new THREE.BoxGeometry(1.2, 1.2, 1.2),
    new THREE.MeshStandardNodeMaterial({ color: 0xcfcfcf, roughness: 0.45, metalness: 0.0 }),
  );
  kup.position.y = 1.0;
  kup.castShadow = true;
  scene.add(kup);
  const zemin = new THREE.Mesh(
    new THREE.PlaneGeometry(20, 20),
    new THREE.MeshStandardNodeMaterial({ color: 0x8a8a8a, roughness: 0.9 }),
  );
  zemin.rotation.x = -Math.PI / 2;
  zemin.receiveShadow = true;
  scene.add(zemin);
  if (!ctx.kameraHost) {
    camera.position.set(0, 2.0, 5.0);
    camera.lookAt(0, 0.8, 0);
  }
}

export function renderAt(t) {
  kup.rotation.set(t * 0.6, t * 1.1, 0);
}
