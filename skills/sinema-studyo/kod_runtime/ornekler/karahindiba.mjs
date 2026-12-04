// Few-shot ornek: ruzgarda dagilan karahindiba. Kutuphane: ozne karahindiba (uc bitki: biri onde, ikisi arkada alan
// derinliginde flu), donusum parcaciga_dagilma (tohumlar semsiye yukari donerek suzulur), atmosfer sis, 50 mm hafif
// alt aci, sig alan derinligi. Tohumlar plan boyunca kademeli kopar; ucus uzun ve yavas, tohumlar kadrajda kalir.
// Plan kamerasi host'taysa (ctx.kameraHost) kameraya dokunulmaz.
export const duration = 4.0;

let atm = null;
let don = null;
let kam = null;
let kamera = null;

export async function init(ctx) {
  const { parca } = ctx;
  atm = parca.atmosfer.kur('sis', { yogunluk: 0.25, ruzgar: [0.4, 0, 0.1] });
  const ozne = await parca.ozne.kur({ tur: 'prosedurel', ad: 'karahindiba', olcek: 1, konum: [0, 0, 0] });
  await parca.ozne.kur({ tur: 'prosedurel', ad: 'karahindiba', olcek: 1.3, konum: [-1.5, 0, -3.2] });
  await parca.ozne.kur({ tur: 'prosedurel', ad: 'karahindiba', olcek: 1.1, konum: [1.3, 0, -4.6] });
  const o = atm.isik_onerisi;
  parca.isik.kur({ anahtar_derece: [-40, 28], anahtar_guc: o.carpan, isik_rengi: o.isik_rengi, sicaklik_k: o.sicaklik_k,
    ortam_guc: o.ortam_guc, dolgu_orani: 0.35, arka_isik: true, hedef: ozne.hedef });
  don = parca.donusum.kur('parcaciga_dagilma', ozne.nesne, { baslangic_s: 0.2, bitis_s: 7.0, yon: 'yukari',
    ruzgar: [0.3, 0.1, -0.05], mesafe: 0.45, gecikme_payi: 0.5 });
  if (!ctx.kameraHost) {
    kamera = ctx.camera;
    kam = parca.kamera.yol({ hareket: 'push_in', lens_mm: 50, baslangic_mesafe: 2.4, bitis_mesafe: 2.0,
      yukselme_derece: -5, dof: { acik: true, f_stop: 2.8, odak_m: 2.2 } }, ozne.hedef);
  }
  ctx.post.bloom({ esik: 0.95, guc: 0.3, yaricap: 0.4 });
}

export function renderAt(t) {
  if (kam) kam.uygula(kamera, t, duration);
  atm.guncelle(t);
  don.guncelle(t);
}
