// Hologram ornegi 2: heykel nokta bulutu, ust acidan yavas yaklasma; uzay atmosferi karanlik fonu korur.
export const duration = 3.0;

let atm = null;
let bulut = null;
let stil = null;
let kam = null;
let kamera = null;

export async function init(ctx) {
  const { parca } = ctx;
  atm = parca.atmosfer.kur('uzay', { yogunluk: 0.3 });
  const ozne = await parca.ozne.kur({ tur: 'prosedurel', ad: 'heykel', olcek: 1, konum: [0, 0, 0] });
  bulut = parca.donusum.kur('nokta_bulutu', ozne.nesne, { baslangic_s: 0.2, bitis_s: 2.0, yon: 'yukari', parca_sayisi: 30000,
    renk: [0.12, 0.62, 0.95], boyut: 0.004 });
  stil = parca.stil.uygula('hologram', { ozne, donusum: bulut });
  if (!ctx.kameraHost) {
    kamera = ctx.camera;
    kam = parca.kamera.yol({ hareket: 'push_in', lens_mm: 45, baslangic_mesafe: 5.5, bitis_mesafe: 4.2, yukselme_derece: 16 },
      ozne.hedef);
  }
}

export function renderAt(t) {
  if (kam) kam.uygula(kamera, t, duration);
  atm.guncelle(t);
  bulut.guncelle(t);
  stil.guncelle(t);
}
