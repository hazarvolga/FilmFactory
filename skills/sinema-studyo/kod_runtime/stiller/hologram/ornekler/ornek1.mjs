// Hologram ornegi 1: kedi silueti nokta bulutu olarak asagidan yukari belirir; yavas orbit, neon izgara zemin.
export const duration = 3.0;

let bulut = null;
let stil = null;
let kam = null;
let kamera = null;

export async function init(ctx) {
  const { parca } = ctx;
  const ozne = await parca.ozne.kur({ tur: 'prosedurel', ad: 'kedi_siluet', olcek: 1.6, konum: [0, 0, 0] });
  bulut = parca.donusum.kur('nokta_bulutu', ozne.nesne, { baslangic_s: 0, bitis_s: 1.6, yon: 'yukari', parca_sayisi: 24000,
    renk: [0.12, 0.62, 0.95], boyut: 0.0045 });
  stil = parca.stil.uygula('hologram', { ozne, donusum: bulut });
  if (!ctx.kameraHost) {
    kamera = ctx.camera;
    kam = parca.kamera.yol({ hareket: 'orbit', lens_mm: 40, baslangic_mesafe: 3.4, bitis_mesafe: 3.4, yukselme_derece: 14 },
      ozne.hedef);
  }
}

export function renderAt(t) {
  if (kam) kam.uygula(kamera, t, duration);
  bulut.guncelle(t);
  stil.guncelle(t);
}
