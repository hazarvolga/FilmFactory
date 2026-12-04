// Atmosfer kaydi: kur(ctx, ad, ayar) -> {nesne, guncelle(t), isik_onerisi}. "yok" bos atmosferdir.
import * as sis from './sis.js';
import * as kar_firtinasi from './kar_firtinasi.js';
import * as orman_isigi from './orman_isigi.js';
import * as sualti from './sualti.js';
import * as gece_okyanus from './gece_okyanus.js';
import * as bulut_ustu from './bulut_ustu.js';
import * as col_tozu from './col_tozu.js';
import * as gece_sehir from './gece_sehir.js';
import * as uzay from './uzay.js';

export const KAYIT = Object.freeze({
  sis, kar_firtinasi, orman_isigi, sualti, gece_okyanus, bulut_ustu, col_tozu, gece_sehir, uzay,
});

export const ADLAR = Object.freeze([...Object.keys(KAYIT), 'yok']);

/**
 * @param {object} ctx
 * @param {string} ad
 * @param {object} [ayar]
 */
export function kur(ctx, ad, ayar = {}) {
  if (ad === 'yok' || ad == null) return { nesne: null, guncelle() {}, isik_onerisi: null };
  const m = KAYIT[ad];
  if (!m) throw new Error(`bilinmeyen atmosfer: ${ad} (gecerli: ${ADLAR.join(', ')})`);
  return m.kur(ctx, ayar);
}
