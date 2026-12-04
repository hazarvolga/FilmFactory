// Stil paketleri kaydi: her paket `stiller/<id>/malzeme.js` icinde `uygula(ctx, sahne)` disa aktarir; istege bagli
// `donusumEk(ad)` donusum kurulmadan once ayara eklenecek alanlari verir. sahne: {ozne, atmosfer, donusum, donusumAd}.
// Stil yalniz malzeme, isik ve cizgi (kontur) ekler; renk derecelendirmesi yapmaz.
import * as manga from './manga/malzeme.js';
import * as hologram from './hologram/malzeme.js';

export const KAYIT = Object.freeze({ manga, hologram });
export const ADLAR = Object.freeze(Object.keys(KAYIT));

function bul(id) {
  const m = KAYIT[id];
  if (!m) throw new Error(`bilinmeyen stil: ${id} (gecerli: ${ADLAR.join(', ')})`);
  return m;
}

/** @param {object} ctx @param {string|null} id @param {object} sahne */
export function uygula(ctx, id, sahne = {}) {
  if (!id) return null;
  return bul(id).uygula(ctx, sahne);
}

/** Stilin donusum ayarina ekleri (yoksa bos nesne). */
export function donusumEk(id, ad) {
  if (!id) return {};
  const m = bul(id);
  return typeof m.donusumEk === 'function' ? m.donusumEk(ad) : {};
}
