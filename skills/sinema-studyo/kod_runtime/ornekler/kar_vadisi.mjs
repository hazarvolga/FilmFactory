// Few-shot ornek: karli vadide alcak ucus. Kutuphane: ozne arazi, atmosfer kar_firtinasi (hafif), kamera fly_through,
// 28 mm genis aci. Kar zemini vadi tabaninin altina alinir (merkez y=-1); hafif sis.
export const duration = 6.0;

let atm = null;
let kam = null;
let kamera = null;

export async function init(ctx) {
  const { parca } = ctx;
  const vadi = await parca.ozne.kur({ tur: 'prosedurel', ad: 'arazi', olcek: 1, konum: [0, 0, 0] });
  atm = parca.atmosfer.kur('kar_firtinasi', { yogunluk: 0.06, ruzgar: [0.6, 0, 0.3], merkez: [0, -1, -15] });
  const o = atm.isik_onerisi;
  parca.isik.kur({ anahtar_derece: [30, 22], anahtar_guc: o.carpan, isik_rengi: o.isik_rengi, dolgu_orani: 0.4,
    arka_isik: false, hedef: vadi.hedef, golge_alani: 40 });
  if (!ctx.kameraHost) {
    kamera = ctx.camera;
    kam = parca.kamera.yol({ hareket: 'fly_through', lens_mm: 28, baslangic_mesafe: 30, bitis_mesafe: 30,
      yukselme_derece: 8, salinim: 0.15 }, vadi.hedef);
  }
}

export function renderAt(t) {
  if (kam) kam.uygula(kamera, t, duration);
  atm.guncelle(t);
}
