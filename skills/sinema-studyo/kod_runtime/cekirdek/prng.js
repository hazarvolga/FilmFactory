// Tohumlu rastgelelik. Sahnede rastgele olan her sey buradan gelir (Math.random yasak).
// mulberry32: 32 bit durumlu, hizli, tekrarlanabilir. Alt akis tohumu: fnv1a32(seed + ":" + ad).

/**
 * @param {number} seed 32 bit tamsayi tohum
 * @returns {() => number} [0, 1) araliginda sayi ureten fonksiyon
 */
export function mulberry32(seed) {
  let a = seed | 0;
  return function rand() {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/**
 * FNV-1a 32 bit karma (UTF-16 kod birimleri uzerinden, yalniz ASCII adlar icin kararli).
 * @param {string} s
 * @returns {number} isaretsiz 32 bit
 */
export function fnv1a32(s) {
  let h = 0x811c9dc5;
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 0x01000193);
  }
  return h >>> 0;
}

/**
 * Bagimsiz adli akis: ayni (seed, ad) hep ayni diziyi verir, farkli adlar birbirini etkilemez.
 * @param {number} seed
 * @param {string} ad
 * @returns {() => number}
 */
export function akis(seed, ad) {
  return mulberry32(fnv1a32(`${seed}:${ad}`));
}

/** [a, b) araliginda sayi. */
export function aralikta(rand, a, b) {
  return a + (b - a) * rand();
}
