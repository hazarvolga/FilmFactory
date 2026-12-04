// Nokta bulutu: hedef yuzeyinden init'te tohumlu N nokta, toplamali parlak diskler. Noktalar sira + rastgele esikle
// [baslangic, bitis] araliginda belirir; normal boyunca kucuk, t'ye bagli titresim. Hedef mesh varsayilan gizlenir.
// Not: iskeletli GLB icin noktalar baglama pozundan orneklenir (deri agirligiyla tasima ertelendi).
import { aralik, egri } from '../cekirdek/zaman.js';
import { ayarCoz, meshler, sinirKutusu, siraKur, yuzeyOrnekle } from './ortak.js';
import { diskBulutu } from '../atmosfer/parcacik_alani.js';

export const VARSAYILAN = { baslangic_s: 0, bitis_s: 2, parca_sayisi: 20000, yon: 'yukari', titresim: 0.012,
  mesh_gizle: true, renk: [1.4, 1.6, 1.8], boyut: 0.006 };

/** Saf durum: genel ilerleme. */
export function durum(ayar, t) {
  const a = ayarCoz(ayar, VARSAYILAN);
  return { p: aralik(t, a.baslangic_s, a.bitis_s) };
}

/** Saf gorunurluk: i. noktanin 0..1 belirme miktari. */
export function belirme(esikler, p, cikti) {
  const o = cikti ?? new Float32Array(esikler.length);
  for (let i = 0; i < esikler.length; i++) o[i] = egri.cikis(aralik(p, esikler[i] * 0.8, esikler[i] * 0.8 + 0.2));
  return o;
}

/** @param {object} ctx @param {object} hedef @param {object} [hamAyar] */
export function kur(ctx, hedef, hamAyar) {
  const a = ayarCoz(hamAyar, VARSAYILAN);
  const { THREE } = ctx;
  const kutu = sinirKutusu(ctx, hedef);
  const ornek = yuzeyOrnekle(ctx, hedef, a.parca_sayisi, 'nokta_bulutu');
  const n = ornek.sayi;
  const siraF = siraKur(kutu, a.yon === 'yukari' ? 'yukari' : a.yon);
  const r = ctx.prng('donusum:nokta_bulutu:esik');
  const esik = new Float32Array(n), faz = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    const x = ornek.konum[i * 3], y = ornek.konum[i * 3 + 1], z = ornek.konum[i * 3 + 2];
    esik[i] = Math.min(1, siraF(x, y, z) * 0.75 + r() * 0.25);
    faz[i] = r() * 100;
  }
  const olcek = Math.max(...kutu.boyut);
  const bulut = diskBulutu(ctx, n, {
    boyut: a.boyut * olcek, boyutSapma: 0.45, renk: new THREE.Color(...a.renk), opaklik: 0.9, toplamali: true,
    rand: ctx.prng('donusum:nokta_bulutu:boyut'),
  });
  if (a.mesh_gizle) for (const m of meshler(hedef)) m.visible = false;
  const konum = new Float32Array(n * 3), boyut = new Float32Array(n), gor = new Float32Array(n);
  const tit = a.titresim * olcek;
  return {
    nesne: bulut.mesh,
    ornek,
    durum: (t) => durum(a, t),
    guncelle(t) {
      const { p } = durum(a, t);
      belirme(esik, p, gor);
      for (let i = 0; i < n; i++) {
        const s = Math.sin(t * 3.1 + faz[i]) * tit;
        konum[i * 3] = ornek.konum[i * 3] + ornek.normal[i * 3] * s;
        konum[i * 3 + 1] = ornek.konum[i * 3 + 1] + ornek.normal[i * 3 + 1] * s;
        konum[i * 3 + 2] = ornek.konum[i * 3 + 2] + ornek.normal[i * 3 + 2] * s;
        boyut[i] = bulut.taban[i] * gor[i];
      }
      bulut.merkezYaz(konum);
      bulut.boyutYaz(boyut);
    },
  };
}
