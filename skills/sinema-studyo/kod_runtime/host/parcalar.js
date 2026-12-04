// ctx.parca ad alani: kutuphane fonksiyonlarini ctx'e baglar. Plan kamerasi host'taysa kamera yolu da buradan.
import { isikKur } from '../isik/isik.js';

/** @param {object} ctx */
export function parcaKur(ctx) {
  return {
    isik: Object.freeze({ kur: (tarif) => isikKur(ctx, tarif) }),
  };
}

/** Plan kamerasi host'ta: Gorev 2.4'te kamera/kamera.js ile. */
export function kameraYoluKur() {
  return null;
}
