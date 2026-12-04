// Donusum kaydi: kur(ctx, ad, hedef, ayar) -> {nesne, guncelle(t), durum(t)}. "yok" bos donusumdur.
import * as akan_malzeme from './akan_malzeme.js';
import * as parcaciga_dagilma from './parcaciga_dagilma.js';
import * as patlama_toplanma from './patlama_toplanma.js';
import * as nokta_bulutu from './nokta_bulutu.js';

export const KAYIT = Object.freeze({ akan_malzeme, parcaciga_dagilma, patlama_toplanma, nokta_bulutu });
export const ADLAR = Object.freeze([...Object.keys(KAYIT), 'yok']);

/**
 * @param {object} ctx @param {string} ad @param {object} hedef @param {object} [ayar]
 */
export function kur(ctx, ad, hedef, ayar = {}) {
  if (ad === 'yok' || ad == null) return { nesne: null, guncelle() {}, durum: () => ({ p: 0 }) };
  const m = KAYIT[ad];
  if (!m) throw new Error(`bilinmeyen donusum: ${ad} (gecerli: ${ADLAR.join(', ')})`);
  if (!hedef) throw new Error(`donusum ${ad} icin hedef nesne gerekli`);
  const sonuc = m.kur(ctx, hedef, ayar);
  if (sonuc.nesne) ctx.scene.add(sonuc.nesne);
  return sonuc;
}
