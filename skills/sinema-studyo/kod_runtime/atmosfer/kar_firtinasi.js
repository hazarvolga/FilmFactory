// Kar firtinasi: yogun yukseklik sisi, dusuk kontrastli beyaz ortam, uc derinlik katmani kar (on iri ve odak disi,
// orta, arka ince). Kar ruzgarla egilir ve hizina gore uzar (analitik hareket izi: hiz * 1/(2 fps)).
import { ayarCoz, gokKur, sisKur, isikla, topla, zeminKur } from './ortak.js';
import { katmanliKur } from './parcacik_alani.js';

export const VARSAYILAN = { yogunluk: 0.7, ruzgar: [1.0, 0, 0.2] };
const FIRTINA_YON = [1, 0, 0.25];

/**
 * Firtina ruzgari (saf): ruzgar VERILMEMISSE (null/undefined) firtinanin kendi esintisi kullanilir, yogunlukla artar.
 * Acikca verilen ruzgar (zayif ya da [0,0,0] dahil) aynen korunur: [0,0,0] dik kar demektir.
 * @param {number[]|null|undefined} ruzgar @param {number} yogunluk
 */
export function firtinaRuzgari(ruzgar, yogunluk) {
  if (Array.isArray(ruzgar)) return [...ruzgar];
  const g = 0.7 + 1.1 * yogunluk;
  return FIRTINA_YON.map((v) => v * g);
}

export function kur(ctx, hamAyar) {
  const a = ayarCoz(hamAyar, VARSAYILAN);
  const verilen = Array.isArray(hamAyar?.ruzgar) && hamAyar.ruzgar.length === 3;
  const { THREE, scene } = ctx;
  const sisRengi = isikla(THREE, 0xc4cad1, a.isik_rengi);
  const m = a.merkez;
  scene.background = sisRengi.clone();
  sisKur(ctx, sisRengi, 0.02 + 0.09 * a.yogunluk, { taban: m[1], dusus: 0.08 });
  const gok = { nesne: gokKur(ctx, { ust: 0xaeb6bf, ufuk: 0xc4cad1, alt: 0xbcc2c9, isikRengi: a.isik_rengi }) };
  const ruzgar = firtinaRuzgari(verilen ? a.ruzgar : null, a.yogunluk).map((v) => v * 2.2);
  const zemin = { nesne: zeminKur(ctx, { renk: 0xe9edf2, boyut: 300, puruz: 0.9, y: m[1] }) };
  const kar = katmanliKur(ctx, 'kar', {
    sayi: Math.round(4500 + 18000 * a.yogunluk), kutu: [16, 10, 14], merkez: [m[0], m[1] + 4, m[2]],
    ruzgar, dusus: 1.4, hizSapma: 0.35, gurultuGenlik: 0.5, gurultuFrekans: 0.7,
  }, { boyut: 0.03, boyutSapma: 0.5, renk: new THREE.Color(1, 1, 1), opaklik: 0.95, iz: true });
  const sonuc = topla(ctx, 'kar_firtinasi', [gok, zemin, kar], {
    konumlar: (t) => kar.konumlar(t),
    isik_onerisi: { isik_rengi: '#e6ecf5', carpan: 0.7, sicaklik_k: 7000 },
  });
  scene.add(sonuc.nesne);
  return sonuc;
}
