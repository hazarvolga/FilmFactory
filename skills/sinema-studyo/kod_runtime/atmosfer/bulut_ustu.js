// Bulut ustu: acik gok, kameranin altinda katmanli yumusak bulut kumeleri (ust yuzu aydinlik), ruzgarla kayar.
import { ayarCoz, gokKur, sisKur, isikla, topla, arkaPlanIsaretle } from './ortak.js';
import { kur as alan } from './parcacik_alani.js';

export const VARSAYILAN = { yogunluk: 0.6, ruzgar: [0.4, 0, 0] };

export function kur(ctx, hamAyar) {
  const a = ayarCoz(hamAyar, VARSAYILAN);
  const { THREE, scene } = ctx;
  const m = a.merkez;
  const ufuk = isikla(THREE, 0xb9cde3, a.isik_rengi);
  scene.background = ufuk.clone();
  sisKur(ctx, ufuk, 0.0025);
  const gok = { nesne: gokKur(ctx, { ust: 0x2f64b0, ufuk: 0xb9cde3, alt: 0xd5dde6, isikRengi: a.isik_rengi }) };
  const sayi = Math.round(220 + 500 * a.yogunluk);
  const katmanlar = [
    { ad: 'bulut_alt', y: -9, kalinlik: 3, renk: 0xaab4c2, boyut: 16, op: 0.45 },
    { ad: 'bulut_orta', y: -6.5, kalinlik: 2.5, renk: 0xd3d9e1, boyut: 13, op: 0.5 },
    { ad: 'bulut_ust', y: -4.8, kalinlik: 1.5, renk: 0xeef1f5, boyut: 10, op: 0.55 },
  ].map((k) => alan(ctx, k.ad, {
    sayi, kutu: [160, k.kalinlik, 160], merkez: [m[0], m[1] + k.y, m[2] - 40],
    ruzgar: a.ruzgar.map((v) => v * 3), dusus: 0, hizSapma: 0.15, gurultuGenlik: 2, gurultuFrekans: 0.05,
  }, { boyut: k.boyut, boyutSapma: 0.45, renk: isikla(THREE, k.renk, a.isik_rengi), opaklik: k.op, yumusaklik: 1, golge: 0.45 }));
  // Bulut altligi kadrajin altini doldurur: bindirmede arka plandir.
  for (const k of katmanlar) arkaPlanIsaretle(k.nesne);
  const sonuc = topla(ctx, 'bulut_ustu', [gok, ...katmanlar], {
    isik_onerisi: { isik_rengi: '#fff6e8', carpan: 1.1, anahtar_derece: [30, 25] },
  });
  scene.add(sonuc.nesne);
  return sonuc;
}
