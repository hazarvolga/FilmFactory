// Few-shot ornek: patlayip geri toplanan kup izgarasi. Kutuphane: ozne kup_izgara, donusum patlama_toplanma (disari),
// kamera orbit, 35 mm. Atmosfer yok: notr koyu fon ve gri zemin modulun kendisinde. Kupler acildikca merkezdeki
// parlak cekirdek gorunur ve guclenir (donusum surer); bloom yalniz cekirdek ve parlak metal yansimalarini tutar.
export const duration = 4.0;

let don = null;
let kam = null;
let kamera = null;

export async function init(ctx) {
  const { THREE, scene, parca } = ctx;
  scene.background = new THREE.Color(0.035, 0.035, 0.04);
  const zemin = new THREE.Mesh(new THREE.PlaneGeometry(30, 30), new THREE.MeshStandardNodeMaterial({ color: 0x3c3c3c, roughness: 0.85 }));
  zemin.rotation.x = -Math.PI / 2;
  zemin.receiveShadow = true;
  scene.add(zemin);
  const kupler = await parca.ozne.kur({ tur: 'prosedurel', ad: 'kup_izgara', olcek: 1, konum: [0, 0, 0] });
  parca.isik.kur({ anahtar_derece: [40, 45], anahtar_guc: 0.7, dolgu_orani: 0.2, arka_isik: true, hedef: kupler.hedef,
    ortam_guc: 0.45 });
  don = parca.donusum.kur('patlama_toplanma', kupler.nesne, { baslangic_s: 0.4, bitis_s: 3.6, yon: 'disari', mesafe: 1.6 });
  ctx.post.bloom({ esik: 0.9, guc: 0.7, yaricap: 0.5 });
  if (!ctx.kameraHost) {
    kamera = ctx.camera;
    kam = parca.kamera.yol({ hareket: 'orbit', lens_mm: 35, baslangic_mesafe: 6, bitis_mesafe: 6, yukselme_derece: 14 },
      kupler.hedef);
  }
}

export function renderAt(t) {
  if (kam) kam.uygula(kamera, t, duration);
  don.guncelle(t);
}
