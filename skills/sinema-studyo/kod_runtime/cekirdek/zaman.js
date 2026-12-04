// Zaman yardimcilari. Her deger yalniz t'nin saf fonksiyonudur; dis animasyon kutuphanesi yok.

const sinirla = (x) => (x < 0 ? 0 : x > 1 ? 1 : x);

/** Yumusatma egrileri: p in [0,1] -> [0,1], uclarda 0 ve 1. */
export const egri = Object.freeze({
  lineer: (p) => sinirla(p),
  giris: (p) => { const x = sinirla(p); return x * x * x; },
  cikis: (p) => { const x = 1 - sinirla(p); return 1 - x * x * x; },
  girisCikis: (p) => {
    const x = sinirla(p);
    return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
  },
  // Hafif asmali yay: sonunda kucuk bir salinimla oturur.
  yay: (p) => {
    const x = sinirla(p);
    if (x === 0 || x === 1) return x;
    return 1 - Math.exp(-6 * x) * Math.cos(x * Math.PI * 2.5) * (1 - x) - x * Math.exp(-6);
  },
});

/**
 * t'nin [a, b] icindeki ilerlemesi, 0..1 ile sinirli. a == b ise t >= a icin 1.
 * @param {number} t @param {number} a @param {number} b
 */
export function aralik(t, a, b) {
  if (b <= a) return t >= a ? 1 : 0;
  return sinirla((t - a) / (b - a));
}

/** Dogrusal ara deger. */
export function lerp(a, b, p) {
  return a + (b - a) * p;
}

/** Yumusak esik (GLSL smoothstep). */
export function yumusakEsik(a, b, x) {
  const p = sinirla((x - a) / (b - a));
  return p * p * (3 - 2 * p);
}
