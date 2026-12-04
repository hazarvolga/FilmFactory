// Tohumlu simplex gurultusu (3B, 4B) ve fbm. Yayimlanmis simplex algoritmasinin sifirdan yazimi.
// Permutasyon tablosu mulberry32 ile karilir; ayni tohum ayni alan.
import { mulberry32 } from './prng.js';

const G3 = [
  [1, 1, 0], [-1, 1, 0], [1, -1, 0], [-1, -1, 0], [1, 0, 1], [-1, 0, 1], [1, 0, -1], [-1, 0, -1],
  [0, 1, 1], [0, -1, 1], [0, 1, -1], [0, -1, -1],
];
const G4 = [];
for (const a of [-1, 1]) for (const b of [-1, 1]) for (const c of [-1, 1]) {
  G4.push([0, a, b, c], [a, 0, b, c], [a, b, 0, c], [a, b, c, 0]);
}

const F3 = 1 / 3, K3 = 1 / 6;
const F4 = (Math.sqrt(5) - 1) / 4, K4 = (5 - Math.sqrt(5)) / 20;

function permutasyon(seed) {
  const r = mulberry32(seed);
  const p = new Uint8Array(256);
  for (let i = 0; i < 256; i++) p[i] = i;
  for (let i = 255; i > 0; i--) {
    const j = Math.floor(r() * (i + 1));
    const t = p[i]; p[i] = p[j]; p[j] = t;
  }
  const perm = new Uint8Array(512);
  for (let i = 0; i < 512; i++) perm[i] = p[i & 255];
  return perm;
}

function simplex3Kur(perm) {
  return function simplex3(x, y, z) {
    const s = (x + y + z) * F3;
    const i = Math.floor(x + s), j = Math.floor(y + s), k = Math.floor(z + s);
    const t = (i + j + k) * K3;
    const x0 = x - (i - t), y0 = y - (j - t), z0 = z - (k - t);
    let i1, j1, k1, i2, j2, k2;
    if (x0 >= y0) {
      if (y0 >= z0) { i1 = 1; j1 = 0; k1 = 0; i2 = 1; j2 = 1; k2 = 0; }
      else if (x0 >= z0) { i1 = 1; j1 = 0; k1 = 0; i2 = 1; j2 = 0; k2 = 1; }
      else { i1 = 0; j1 = 0; k1 = 1; i2 = 1; j2 = 0; k2 = 1; }
    } else if (y0 < z0) { i1 = 0; j1 = 0; k1 = 1; i2 = 0; j2 = 1; k2 = 1; }
    else if (x0 < z0) { i1 = 0; j1 = 1; k1 = 0; i2 = 0; j2 = 1; k2 = 1; }
    else { i1 = 0; j1 = 1; k1 = 0; i2 = 1; j2 = 1; k2 = 0; }
    const ks = [
      [x0, y0, z0, 0, 0, 0],
      [x0 - i1 + K3, y0 - j1 + K3, z0 - k1 + K3, i1, j1, k1],
      [x0 - i2 + 2 * K3, y0 - j2 + 2 * K3, z0 - k2 + 2 * K3, i2, j2, k2],
      [x0 - 1 + 3 * K3, y0 - 1 + 3 * K3, z0 - 1 + 3 * K3, 1, 1, 1],
    ];
    const ii = i & 255, jj = j & 255, kk = k & 255;
    let n = 0;
    for (const [dx, dy, dz, a, b, c] of ks) {
      let tt = 0.6 - dx * dx - dy * dy - dz * dz;
      if (tt <= 0) continue;
      const g = G3[perm[ii + a + perm[jj + b + perm[kk + c]]] % 12];
      tt *= tt;
      n += tt * tt * (g[0] * dx + g[1] * dy + g[2] * dz);
    }
    return 32 * n;
  };
}

function simplex4Kur(perm) {
  return function simplex4(x, y, z, w) {
    const s = (x + y + z + w) * F4;
    const i = Math.floor(x + s), j = Math.floor(y + s), k = Math.floor(z + s), l = Math.floor(w + s);
    const t = (i + j + k + l) * K4;
    const d0 = [x - (i - t), y - (j - t), z - (k - t), w - (l - t)];
    // Kose sirasi: bilesenleri buyukten kucuge siralayarak (rank) belirlenir.
    const rank = [0, 0, 0, 0];
    for (let a = 0; a < 4; a++) for (let b = a + 1; b < 4; b++) {
      if (d0[a] > d0[b]) rank[a]++; else rank[b]++;
    }
    const ii = i & 255, jj = j & 255, kk = k & 255, ll = l & 255;
    let n = 0;
    for (let c = 0; c < 5; c++) {
      // c. kosenin ofseti: rank >= 4 - c olan eksenler 1.
      const o = rank.map((r) => (c === 0 ? 0 : r >= 4 - c ? 1 : 0));
      const dx = d0[0] - o[0] + c * K4, dy = d0[1] - o[1] + c * K4;
      const dz = d0[2] - o[2] + c * K4, dw = d0[3] - o[3] + c * K4;
      let tt = 0.6 - dx * dx - dy * dy - dz * dz - dw * dw;
      if (tt <= 0) continue;
      const g = G4[perm[ii + o[0] + perm[jj + o[1] + perm[kk + o[2] + perm[ll + o[3]]]]] % 32];
      tt *= tt;
      n += tt * tt * (g[0] * dx + g[1] * dy + g[2] * dz + g[3] * dw);
    }
    return 27 * n;
  };
}

/**
 * @param {number} seed
 * @returns {{simplex3:(x:number,y:number,z:number)=>number, simplex4:(x:number,y:number,z:number,w:number)=>number,
 *   fbm3:(x:number,y:number,z:number,oktav?:number)=>number}}
 */
export function gurultuKur(seed) {
  const perm = permutasyon(seed >>> 0);
  const simplex3 = simplex3Kur(perm);
  const simplex4 = simplex4Kur(perm);
  function fbm3(x, y, z, oktav = 4) {
    let toplam = 0, genlik = 0.5, frekans = 1, norm = 0;
    for (let o = 0; o < oktav; o++) {
      toplam += genlik * simplex3(x * frekans, y * frekans, z * frekans);
      norm += genlik;
      genlik *= 0.5;
      frekans *= 2.03;
    }
    return toplam / norm;
  }
  return Object.freeze({ simplex3, simplex4, fbm3 });
}
