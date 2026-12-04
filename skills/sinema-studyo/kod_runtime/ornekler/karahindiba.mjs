// Few-shot ornek: ruzgarda dagilan karahindiba. Kutuphane: ozne karahindiba, donusum parcaciga_dagilma, atmosfer sis,
// 50 mm yakin plan, sig alan derinligi. Plan kamerasi host'taysa (ctx.kameraHost) kameraya dokunulmaz.
export const duration = 4.0;

let atm = null;
let don = null;
let kam = null;
let kamera = null;

export async function init(ctx) {
  const { parca } = ctx;
  atm = parca.atmosfer.kur('sis', { yogunluk: 0.25, ruzgar: [0.4, 0, 0.1] });
  const ozne = await parca.ozne.kur({ tur: 'prosedurel', ad: 'karahindiba', olcek: 1, konum: [0, 0, 0] });
  const o = atm.isik_onerisi;
  parca.isik.kur({ anahtar_derece: [-40, 28], anahtar_guc: o.carpan, isik_rengi: o.isik_rengi, dolgu_orani: 0.35,
    arka_isik: true, hedef: ozne.hedef });
  don = parca.donusum.kur('parcaciga_dagilma', ozne.nesne, { baslangic_s: 0.6, bitis_s: 3.8, yon: 'yukari',
    ruzgar: [0.6, 0.25, -0.1], mesafe: 0.7 });
  if (!ctx.kameraHost) {
    kamera = ctx.camera;
    kam = parca.kamera.yol({ hareket: 'push_in', lens_mm: 50, baslangic_mesafe: 2.4, bitis_mesafe: 2.0,
      yukselme_derece: 3, dof: { acik: true, f_stop: 2.8, odak_m: 2.2 } }, ozne.hedef);
  }
  ctx.post.bloom({ esik: 0.95, guc: 0.3, yaricap: 0.4 });
}

export function renderAt(t) {
  if (kam) kam.uygula(kamera, t, duration);
  atm.guncelle(t);
  don.guncelle(t);
}
