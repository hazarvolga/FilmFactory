// ctx.parca ad alani: kutuphane fonksiyonlarini ctx'e baglar. Plan kamerasi host'taysa kamera yolu da buradan.
import { isikKur } from '../isik/isik.js';
import * as atmosfer from '../atmosfer/index.js';
import * as donusum from '../donusum/index.js';
import { yol as kameraYolu } from '../kamera/kamera.js';
import * as ozne from '../ozne/index.js';
import * as stiller from '../stiller/index.js';
import { gurultuKur } from '../cekirdek/gurultu.js';

/** @param {object} ctx */
export function parcaKur(ctx) {
  return {
    isik: Object.freeze({ kur: (tarif) => isikKur(ctx, tarif) }),
    atmosfer: Object.freeze({ kur: (ad, ayar) => atmosfer.kur(ctx, ad, ayar) }),
    donusum: Object.freeze({ kur: (ad, hedef, ayar) => donusum.kur(ctx, ad, hedef, ayar) }),
    ozne: Object.freeze({ kur: (tarif) => ozne.kur(ctx, tarif) }),
    stil: Object.freeze({ uygula: (id, sahne) => stiller.uygula(ctx, id, sahne) }),
    kamera: Object.freeze({ yol: (tarif, hedef) => kameraYolu(tarif, hedef, { gurultu: ctx.gurultu, post: ctx.post }) }),
  };
}

/** Plan kamerasi host'ta (serbest set modulu): cfg.kamera S4 kamera tarifi; istege bagli `hedef` [x,y,z]. */
export function kameraYoluKur(kamera, seed, post) {
  if (!kamera) return null;
  return kameraYolu(kamera, kamera.hedef ?? [0, 0.9, 0], { gurultu: gurultuKur(seed), post });
}
