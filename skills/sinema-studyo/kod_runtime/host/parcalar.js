// ctx.parca ad alani: kutuphane fonksiyonlarini ctx'e baglar. Plan kamerasi host'taysa kamera yolu da buradan.
import { isikKur } from '../isik/isik.js';
import * as atmosfer from '../atmosfer/index.js';
import * as donusum from '../donusum/index.js';

/** @param {object} ctx */
export function parcaKur(ctx) {
  return {
    isik: Object.freeze({ kur: (tarif) => isikKur(ctx, tarif) }),
    atmosfer: Object.freeze({ kur: (ad, ayar) => atmosfer.kur(ctx, ad, ayar) }),
    donusum: Object.freeze({ kur: (ad, hedef, ayar) => donusum.kur(ctx, ad, hedef, ayar) }),
  };
}

/** Plan kamerasi host'ta: Gorev 2.4'te kamera/kamera.js ile. */
export function kameraYoluKur() {
  return null;
}
