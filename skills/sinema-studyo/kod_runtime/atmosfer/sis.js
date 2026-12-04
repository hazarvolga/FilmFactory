// Sis: ustel sis + yavas suruklenen yumusak sis kumeleri (buyuk saydam diskler).
import { ayarCoz, gokKur, sisKur, isikla, topla, zeminKur } from './ortak.js';
import { kur as alan } from './parcacik_alani.js';

export const VARSAYILAN = { yogunluk: 0.5, ruzgar: [0.3, 0, 0.1] };

export function kur(ctx, hamAyar) {
  const a = ayarCoz(hamAyar, VARSAYILAN);
  const { THREE, scene } = ctx;
  const sisRengi = isikla(THREE, 0xc9cdd2, a.isik_rengi);
  scene.background = sisRengi.clone();
  sisKur(ctx, sisRengi, 0.015 + 0.1 * a.yogunluk);
  const gok = { nesne: gokKur(ctx, { ust: 0xbfc4ca, ufuk: 0xcfd3d7, alt: 0xc6cace, isikRengi: a.isik_rengi }) };
  const m = a.merkez;
  const zemin = { nesne: zeminKur(ctx, { renk: 0x8f9396, boyut: 300, puruz: 0.9, y: m[1] }) };
  const kumeler = alan(ctx, 'sis_kume', {
    sayi: Math.round(60 + 140 * a.yogunluk), kutu: [50, 3, 50], merkez: [m[0], m[1] + 1.0, m[2] - 5],
    ruzgar: a.ruzgar, dusus: 0, hizSapma: 0.5, gurultuGenlik: 1.5, gurultuFrekans: 0.08,
  }, { boyut: 7, boyutSapma: 0.4, renk: sisRengi, opaklik: 0.07 + 0.08 * a.yogunluk, yumusaklik: 1, sis: false });
  const sonuc = topla(ctx, 'sis', [gok, zemin, kumeler], { isik_onerisi: { isik_rengi: '#f2f2f2', carpan: 0.75 } });
  scene.add(sonuc.nesne);
  return sonuc;
}
