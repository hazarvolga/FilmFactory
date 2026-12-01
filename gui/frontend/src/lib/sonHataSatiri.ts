const BITTI_SATIRI = /^\[bitti\b/;

/** Son anlamlı günlük satırı: "[bitti · cikis=…]" atlanır, baştaki "HATA: " ayıklanır. */
export function sonHataSatiri(satirlar: string[]): string | null {
  const son = [...satirlar].reverse().map((l) => l.trim()).find((l) => l && !BITTI_SATIRI.test(l));
  return son ? son.replace(/^HATA:\s*/, '') || null : null;
}
