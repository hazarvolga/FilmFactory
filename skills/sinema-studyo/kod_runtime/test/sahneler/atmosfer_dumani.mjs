// Render dumani: ctx.set.atmosfer adli atmosfer + notr gri olcek nesnesi (kure ve kaide). Kamera yavas ilerler.
export const duration = 2.0;

let atm = null;
let kamera = null;

export async function init(ctx) {
  const { THREE, scene, camera, parca, set } = ctx;
  const ad = set?.atmosfer ?? 'sis';
  atm = parca.atmosfer.kur(ad, { yogunluk: 0.6 });
  const o = atm.isik_onerisi ?? {};
  parca.isik.kur({ anahtar_derece: o.anahtar_derece ?? [35, 40], anahtar_guc: o.carpan ?? 1, isik_rengi: o.isik_rengi, ortam_guc: o.ortam_guc,
    dolgu_orani: 0.3, arka_isik: true, hedef: [0, 0.8, 0] });
  const kure = new THREE.Mesh(new THREE.SphereGeometry(0.5, 48, 24),
    new THREE.MeshStandardNodeMaterial({ color: 0xb0b0b0, roughness: 0.5 }));
  kure.position.set(0, 1.3, 0);
  kure.castShadow = true;
  const kaide = new THREE.Mesh(new THREE.BoxGeometry(0.8, 0.8, 0.8),
    new THREE.MeshStandardNodeMaterial({ color: 0x8c8c8c, roughness: 0.8 }));
  kaide.position.set(0, 0.4, 0);
  kaide.castShadow = true;
  kaide.receiveShadow = true;
  scene.add(kure, kaide);
  ctx.post.bloom({ esik: 0.9, guc: 0.5, yaricap: 0.4 });
  kamera = camera;
}

export function renderAt(t) {
  kamera.position.set(0.6, 1.6, 5.5 - t * 0.4);
  kamera.lookAt(0, 1.1, 0);
  atm.guncelle(t);
}
