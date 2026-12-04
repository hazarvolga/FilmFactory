// Manga ornegi 2: patlayan kup izgarasi, kisa el kamerasi; toon isik ve kontur.
export const duration = 3.0;

let don = null;
let kam = null;
let kamera = null;

export async function init(ctx) {
  const { THREE, scene, parca } = ctx;
  scene.background = new THREE.Color(0.93, 0.93, 0.92);
  const zemin = new THREE.Mesh(new THREE.PlaneGeometry(30, 30), new THREE.MeshStandardNodeMaterial({ color: 0x8c8c8c, roughness: 0.9 }));
  zemin.rotation.x = -Math.PI / 2;
  zemin.receiveShadow = true;
  scene.add(zemin);
  const kupler = await parca.ozne.kur({ tur: 'prosedurel', ad: 'kup_izgara', olcek: 1, konum: [0, 0, 0] });
  parca.isik.kur({ anahtar_derece: [35, 40], anahtar_guc: 1.2, dolgu_orani: 0.15, arka_isik: true, hedef: kupler.hedef });
  don = parca.donusum.kur('patlama_toplanma', kupler.nesne, { baslangic_s: 0.3, bitis_s: 2.8, yon: 'disari', mesafe: 1.3 });
  parca.stil.uygula('manga', { ozne: kupler });
  if (!ctx.kameraHost) {
    kamera = ctx.camera;
    kam = parca.kamera.yol({ hareket: 'el_kamerasi', lens_mm: 35, baslangic_mesafe: 5, bitis_mesafe: 5, yukselme_derece: 10,
      salinim: 0.4 }, kupler.hedef);
  }
}

export function renderAt(t) {
  if (kam) kam.uygula(kamera, t, duration);
  don.guncelle(t);
}
