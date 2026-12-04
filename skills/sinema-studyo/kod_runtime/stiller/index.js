// Stil paketleri kaydi: her paket `stiller/<id>/malzeme.js` icinde `uygula(ctx, sahne)` disa aktarir.
// sahne: {ozne, atmosfer, donusum}. Stil yalniz malzeme ve cizgi (kontur) ekler; renk derecelendirmesi yapmaz.
export const KAYIT = Object.freeze({});
export const ADLAR = Object.freeze(Object.keys(KAYIT));

/** @param {object} ctx @param {string|null} id @param {object} sahne */
export function uygula(ctx, id, sahne) {
  if (!id) return null;
  const m = KAYIT[id];
  if (!m) throw new Error(`bilinmeyen stil: ${id} (gecerli: ${ADLAR.join(', ') || 'yok'})`);
  return m.uygula(ctx, sahne);
}
