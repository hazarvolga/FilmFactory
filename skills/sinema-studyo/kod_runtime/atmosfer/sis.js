// Sis: zeminde yogun, yukari incelen yukseklik sisi + yavas suruklenen yumusak sis kumeleri + katmanli ince nem.
import { ayarCoz, gokKur, sisKur, isikla, topla, zeminKur } from './ortak.js';
import { kur as alan, katmanliKur } from './parcacik_alani.js';

export const VARSAYILAN = { yogunluk: 0.5, ruzgar: [0.3, 0, 0.1] };

export function kur(ctx, hamAyar) {
  const a = ayarCoz(hamAyar, VARSAYILAN);
  const { THREE, scene } = ctx;
  const sisRengi = isikla(THREE, 0xc9cdd2, a.isik_rengi);
  scene.background = sisRengi.clone();
  const m = a.merkez;
  sisKur(ctx, sisRengi, 0.015 + 0.1 * a.yogunluk, { taban: m[1], dusus: 0.18 });
  const gok = { nesne: gokKur(ctx, { ust: 0xa9b3be, ufuk: 0xcfd3d7, alt: 0xc6cace, isikRengi: a.isik_rengi }) };
  const zemin = { nesne: zeminKur(ctx, { renk: 0x8f9396, boyut: 300, puruz: 0.9, y: m[1] }) };
  const kumeler = alan(ctx, 'sis_kume', {
    sayi: Math.round(60 + 140 * a.yogunluk), kutu: [50, 3, 50], merkez: [m[0], m[1] + 1.0, m[2] - 5],
    ruzgar: a.ruzgar, dusus: 0, hizSapma: 0.5, gurultuGenlik: 1.5, gurultuFrekans: 0.08,
  }, { boyut: 7, boyutSapma: 0.4, renk: sisRengi, opaklik: 0.07 + 0.08 * a.yogunluk, yumusaklik: 1, sis: false });
  const nem = katmanliKur(ctx, 'sis_nem', {
    sayi: Math.round(500 + 1500 * a.yogunluk), kutu: [14, 5, 12], merkez: [m[0], m[1] + 2, m[2] - 2],
    ruzgar: a.ruzgar, dusus: 0.02, hizSapma: 0.5, gurultuGenlik: 0.4, gurultuFrekans: 0.2,
  }, { boyut: 0.012, boyutSapma: 0.5, renk: new THREE.Color(1.1, 1.1, 1.1), opaklik: 0.45 });
  // Isik dengesi (yalniz isik siddeti ve rengi, LOOK=0): sis rengindeki ortam haritasi oznenin golge tarafini fonla
  // ayni parlakliga dolduruyordu (duz, acik kare). Ortam 0.5'e iner, anahtar 0.8; hafif sicak anahtar (6000 K) soguk
  // sis fonundan ayrisir.
  const isik_onerisi = { isik_rengi: '#ffffff', carpan: 0.8, ortam_guc: 0.5, sicaklik_k: 6000 };
  const sonuc = topla(ctx, 'sis', [gok, zemin, kumeler, nem], { isik_onerisi });
  scene.add(sonuc.nesne);
  return sonuc;
}
