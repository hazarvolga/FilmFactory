// Kar firtinasi: yogun ustel sis, gri gok, iki katman kar (yakin iri, uzak ince), ruzgar + titresim.
import { ayarCoz, gokKur, sisKur, isikla, topla, zeminKur } from './ortak.js';
import { kur as alan } from './parcacik_alani.js';

export const VARSAYILAN = { yogunluk: 0.7, ruzgar: [1.0, 0, 0.2] };

export function kur(ctx, hamAyar) {
  const a = ayarCoz(hamAyar, VARSAYILAN);
  const { THREE, scene } = ctx;
  const sisRengi = isikla(THREE, 0xb9c0c8, a.isik_rengi);
  scene.background = sisRengi.clone();
  sisKur(ctx, sisRengi, 0.02 + 0.09 * a.yogunluk);
  const gok = { nesne: gokKur(ctx, { ust: 0xa9b1ba, ufuk: 0xc4cad1, alt: 0xb6bcc3, isikRengi: a.isik_rengi }) };
  const ruzgar = a.ruzgar.map((v) => v * 2.2);
  const m = a.merkez;
  const zemin = { nesne: zeminKur(ctx, { renk: 0xe9edf2, boyut: 300, puruz: 0.9, y: m[1] }) };
  const yakin = alan(ctx, 'kar_yakin', {
    sayi: Math.round(1500 + 6000 * a.yogunluk), kutu: [14, 9, 14], merkez: [m[0], m[1] + 3.5, m[2]],
    ruzgar, dusus: 1.4, hizSapma: 0.35, gurultuGenlik: 0.6, gurultuFrekans: 0.7,
  }, { boyut: 0.035, boyutSapma: 0.5, renk: new THREE.Color(1, 1, 1), opaklik: 0.95 });
  const uzak = alan(ctx, 'kar_uzak', {
    sayi: Math.round(3000 + 12000 * a.yogunluk), kutu: [60, 20, 60], merkez: [m[0], m[1] + 8, m[2] - 10],
    ruzgar, dusus: 1.1, hizSapma: 0.3, gurultuGenlik: 0.8, gurultuFrekans: 0.4,
  }, { boyut: 0.05, boyutSapma: 0.4, renk: new THREE.Color(1, 1, 1), opaklik: 0.8 });
  const sonuc = topla(ctx, 'kar_firtinasi', [gok, zemin, yakin, uzak], {
    konumlar: (t) => yakin.konumlar(t),
    isik_onerisi: { isik_rengi: '#e6ecf5', carpan: 0.7 },
  });
  scene.add(sonuc.nesne);
  return sonuc;
}
