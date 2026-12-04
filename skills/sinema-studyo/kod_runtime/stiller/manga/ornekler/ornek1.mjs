// Manga ornegi 1: kagit fonda heykel, alt acidan yavas yaklasma; uc basamakli isik ve murekkep konturu.
export const duration = 3.0;

let kam = null;
let kamera = null;

export async function init(ctx) {
  const { THREE, scene, parca } = ctx;
  scene.background = new THREE.Color(0.93, 0.93, 0.92);
  const zemin = new THREE.Mesh(new THREE.PlaneGeometry(30, 30), new THREE.MeshStandardNodeMaterial({ color: 0x9a9a9a, roughness: 0.9 }));
  zemin.rotation.x = -Math.PI / 2;
  zemin.receiveShadow = true;
  scene.add(zemin);
  const heykel = await parca.ozne.kur({ tur: 'prosedurel', ad: 'heykel', olcek: 1, konum: [0, 0, 0] });
  parca.isik.kur({ anahtar_derece: [40, 35], anahtar_guc: 1.2, dolgu_orani: 0.15, arka_isik: true, hedef: heykel.hedef,
    isik_rengi: '#f4f1ea' });
  parca.stil.uygula('manga', { ozne: heykel });
  if (!ctx.kameraHost) {
    kamera = ctx.camera;
    kam = parca.kamera.yol({ hareket: 'push_in', lens_mm: 40, baslangic_mesafe: 5.5, bitis_mesafe: 4.2, yukselme_derece: -4 },
      heykel.hedef);
  }
}

export function renderAt(t) {
  if (kam) kam.uygula(kamera, t, duration);
}
