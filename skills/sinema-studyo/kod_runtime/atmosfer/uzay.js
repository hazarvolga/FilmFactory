// Uzay: siyah fon, tohumlu yildiz alani (uc derinlik katmani, parlaklik dagilimi), yavas suruklenme (paralaks).
import { ayarCoz, topla } from './ortak.js';
import { kur as alan } from './parcacik_alani.js';

export const VARSAYILAN = { yogunluk: 0.5, ruzgar: [0, 0, 0.2] };

export function kur(ctx, hamAyar) {
  const a = ayarCoz(hamAyar, VARSAYILAN);
  const { THREE, scene } = ctx;
  const m = a.merkez;
  scene.background = new THREE.Color(0x000000);
  scene.fog = null;
  const katman = (ad, sayi, kutu, uz, boyut, parlak) => alan(ctx, ad, {
    sayi: Math.round(sayi * (0.5 + a.yogunluk)), kutu, merkez: [m[0], m[1], m[2] - uz], ruzgar: a.ruzgar,
  }, { boyut, boyutSapma: 0.7, renk: new THREE.Color(parlak, parlak, parlak * 1.05), opaklik: 1, sis: false, yumusaklik: 0.7 });
  const yakin = katman('uzay_yakin', 600, [60, 40, 60], 10, 0.06, 2.5);
  const orta = katman('uzay_orta', 2500, [300, 200, 200], 120, 0.35, 1.6);
  const uzak = katman('uzay_uzak', 5000, [1600, 1000, 300], 700, 1.6, 1.2);
  const sonuc = topla(ctx, 'uzay', [yakin, orta, uzak], {
    isik_onerisi: { isik_rengi: '#ffffff', carpan: 1.0, ortam_guc: 0.1, anahtar_derece: [60, 15] },
  });
  scene.add(sonuc.nesne);
  return sonuc;
}
