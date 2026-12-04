// Bake dumani: bake(ctx) tohumlu Float32Array dondurur; render kipinde ctx.bake'ten okur.
export const duration = 1.0;

export function bake(ctx) {
  const r = ctx.prng('bake');
  const veri = new Float32Array(64);
  for (let i = 0; i < veri.length; i++) veri[i] = r();
  return veri;
}

let kup = null;

export function init(ctx) {
  const { THREE, scene, camera, bake: b } = ctx;
  const ilk = b ? new Float32Array(b)[0] : 0.5;
  kup = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshStandardNodeMaterial({ color: 0xaaaaaa }));
  kup.rotation.y = ilk * Math.PI;
  scene.add(kup, new THREE.HemisphereLight(0xffffff, 0x444444, 2));
  camera.position.set(0, 1.2, 3);
  camera.lookAt(0, 0, 0);
}

export function renderAt(t) {
  kup.rotation.x = t * 0.5;
}
