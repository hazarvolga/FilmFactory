// Ozne dumanlari icin S4 tarifleri (tarif kipi): sis atmosferi, orbit kamera, donusum yok.
export const OZNE_KAMERA = { heykel: [5, 25], kup_izgara: [5, 20], karahindiba: [1.8, 10], arazi: [30, 10], kedi_siluet: [2.2, 15] };

export function ozneTarifi(ad) {
  const [m, yuk] = OZNE_KAMERA[ad];
  return {
    surum: 1, katman: '3b', set_id: null, sure_s: 1, seed: 42,
    atmosfer: { ad: 'sis', yogunluk: 0.3, ruzgar: [0, 0, 0] },
    ozne: { tur: 'prosedurel', ad, glb_id: null, olcek: 1, konum: [0, 0, 0] },
    donusum: { ad: 'yok', baslangic_s: 0, bitis_s: null, malzeme: 'altin', yon: 'asagi', parca_sayisi: 20000 },
    kamera: { hareket: 'orbit', lens_mm: 50, baslangic_mesafe: m, bitis_mesafe: m, yukselme_derece: yuk,
      dof: { acik: false, f_stop: 2.8, odak_m: 4.5 }, rack_focus: null, salinim: 0 },
    isik: { anahtar_derece: [35, 40], anahtar_guc: 1, dolgu_orani: 0.3, arka_isik: true },
    stil: null, zaman: { baslangic_s: 0 },
  };
}
