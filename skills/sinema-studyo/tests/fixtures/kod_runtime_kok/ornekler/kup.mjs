// En kucuk gecerli sahne modulu (sahte kok; gercegi kod_runtime/ornekler/kup.mjs).
export const duration = 2.0;

let kup;

export async function init(ctx) {
  const { THREE, scene } = ctx;
  kup = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshStandardMaterial({ roughness: 0.4 }));
  scene.add(kup);
  scene.add(new THREE.DirectionalLight(0xffffff, 2.0));
}

export function renderAt(t) {
  kup.rotation.y = t * 0.8;
}
