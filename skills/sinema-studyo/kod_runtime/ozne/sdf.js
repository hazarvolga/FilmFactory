// SDF (isaretli uzaklik, iceride negatif) yapi taslari ve yuzey aglari (surface nets). Organik prosedurel ozneler
// (kedi gibi) yumusak birlesimli ilkel sekillerden tek, kapali bir yuzey olarak kurulur. Saf: three gerektirmez.

/** Yumusak birlesim (polinom smin); k=0 ise min. */
export function smin(a, b, k) {
  if (k <= 0) return Math.min(a, b);
  const h = Math.max(k - Math.abs(a - b), 0) / k;
  return Math.min(a, b) - h * h * k * 0.25;
}

/** Yumusak cikarma: a'dan b'yi oyar. */
export function scikar(a, b, k) {
  return -smin(-a, b, k);
}

/** Kure. c merkez, r yaricap. */
export function kure(x, y, z, c, r) {
  return Math.hypot(x - c[0], y - c[1], z - c[2]) - r;
}

/** Elipsoid (yaklasik uzaklik, iq). r yari eksenler. */
export function elipsoid(x, y, z, c, r) {
  const ax = (x - c[0]) / r[0], ay = (y - c[1]) / r[1], az = (z - c[2]) / r[2];
  const k0 = Math.hypot(ax, ay, az);
  const k1 = Math.hypot(ax / r[0], ay / r[1], az / r[2]);
  return k1 > 1e-9 ? (k0 * (k0 - 1)) / k1 : -Math.min(r[0], r[1], r[2]);
}

/**
 * Sivrilen kapsul: a'da r1, b'de r2 yaricap (yaklasik). Kulak ucu, bacak, kuyruk boğumları icin.
 * @param {number[]} a @param {number[]} b
 */
export function konikKapsul(x, y, z, a, b, r1, r2) {
  const bx = b[0] - a[0], by = b[1] - a[1], bz = b[2] - a[2];
  const px = x - a[0], py = y - a[1], pz = z - a[2];
  const l2 = bx * bx + by * by + bz * bz || 1e-9;
  const h = Math.min(1, Math.max(0, (px * bx + py * by + pz * bz) / l2));
  return Math.hypot(px - bx * h, py - by * h, pz - bz * h) - (r1 + (r2 - r1) * h);
}

/** Kenarlari yuvarlatilmis kutu. c merkez, b yari boyut, r yuvarlama. */
export function yuvarlakKutu(x, y, z, c, b, r) {
  const qx = Math.abs(x - c[0]) - b[0] + r, qy = Math.abs(y - c[1]) - b[1] + r, qz = Math.abs(z - c[2]) - b[2] + r;
  return Math.hypot(Math.max(qx, 0), Math.max(qy, 0), Math.max(qz, 0)) + Math.min(Math.max(qx, qy, qz), 0) - r;
}

// Kup koseleri: bit0 x, bit1 y, bit2 z. 12 kenar, her biri tek bitte ayrisan iki kose.
const KENARLAR = [];
for (let a = 0; a < 8; a++) for (const bit of [1, 2, 4]) if (!(a & bit)) KENARLAR.push([a, a | bit]);

const BLOK = 4;

// Izgara degerleri. Kaba blok taramasi: blok merkezi yuzeyden yeterince uzaksa (SDF egimi <= 1 varsayimi, 2 kat pay)
// blogun tepeleri merkez degeriyle doldurulur; yalniz isareti onemlidir, cunku bu tepeler hicbir isaret degisen
// hucreye degmez. Yakin bloklar tam hesaplanir ve paylasilan tepelerde her zaman tam deger kalir.
function izgaraDoldur(sdf, min, n, hucre, kaba = true) {
  const [vx, vy, vz] = [n[0] + 1, n[1] + 1, n[2] + 1];
  const d = new Float32Array(vx * vy * vz).fill(NaN);
  const tam = new Uint8Array(d.length);
  const yariKosegen = (Math.sqrt(3) * BLOK * hucre) / 2;
  for (let bk = 0; bk < n[2]; bk += BLOK) for (let bj = 0; bj < n[1]; bj += BLOK) for (let bi = 0; bi < n[0]; bi += BLOK) {
    const ek = [Math.min(BLOK, n[0] - bi), Math.min(BLOK, n[1] - bj), Math.min(BLOK, n[2] - bk)];
    const m = sdf(min[0] + (bi + ek[0] / 2) * hucre, min[1] + (bj + ek[1] / 2) * hucre, min[2] + (bk + ek[2] / 2) * hucre);
    const uzak = kaba && Math.abs(m) > 2 * (yariKosegen + 2 * hucre);
    for (let k = bk; k <= bk + ek[2]; k++) for (let j = bj; j <= bj + ek[1]; j++) for (let i = bi; i <= bi + ek[0]; i++) {
      const o = i + vx * (j + vy * k);
      if (tam[o]) continue;
      if (uzak) {
        if (Number.isNaN(d[o])) d[o] = m;
      } else {
        d[o] = sdf(min[0] + i * hucre, min[1] + j * hucre, min[2] + k * hucre);
        tam[o] = 1;
      }
    }
  }
  return d;
}

function tepeKur(d, min, n, hucre) {
  const vx = n[0] + 1, vxy = vx * (n[1] + 1);
  const hucreTepe = new Int32Array(n[0] * n[1] * n[2]).fill(-1);
  const konum = [];
  const k8 = new Float64Array(8);
  for (let k = 0; k < n[2]; k++) for (let j = 0; j < n[1]; j++) for (let i = 0; i < n[0]; i++) {
    let maske = 0;
    for (let c = 0; c < 8; c++) {
      k8[c] = d[(i + (c & 1)) + vx * (j + ((c >> 1) & 1)) + vxy * (k + ((c >> 2) & 1))];
      if (k8[c] < 0) maske |= 1 << c;
    }
    if (maske === 0 || maske === 255) continue;
    let sx = 0, sy = 0, sz = 0, say = 0;
    for (const [a, b] of KENARLAR) {
      if ((k8[a] < 0) === (k8[b] < 0)) continue;
      const u = k8[a] / (k8[a] - k8[b]);
      sx += (a & 1) + (((b & 1) - (a & 1)) * u);
      sy += ((a >> 1) & 1) + ((((b >> 1) & 1) - ((a >> 1) & 1)) * u);
      sz += ((a >> 2) & 1) + ((((b >> 2) & 1) - ((a >> 2) & 1)) * u);
      say++;
    }
    hucreTepe[i + n[0] * (j + n[1] * k)] = konum.length / 3;
    konum.push(min[0] + (i + sx / say) * hucre, min[1] + (j + sy / say) * hucre, min[2] + (k + sz / say) * hucre);
  }
  return { hucreTepe, konum };
}

function yuzleriKur(d, n, hucreTepe) {
  const vx = n[0] + 1, vxy = vx * (n[1] + 1);
  const h = (i, j, k) => hucreTepe[i + n[0] * (j + n[1] * k)];
  const indeks = [];
  const dortlu = (ic, a, b, c, e) => {
    if (a < 0 || b < 0 || c < 0 || e < 0) return;
    if (ic) indeks.push(a, b, c, a, c, e); else indeks.push(a, c, b, a, e, c);
  };
  for (let k = 0; k <= n[2]; k++) for (let j = 0; j <= n[1]; j++) for (let i = 0; i <= n[0]; i++) {
    const v0 = d[i + vx * j + vxy * k] < 0;
    if (i < n[0] && j > 0 && k > 0 && j < n[1] && k < n[2] && v0 !== (d[i + 1 + vx * j + vxy * k] < 0)) {
      dortlu(v0, h(i, j - 1, k - 1), h(i, j, k - 1), h(i, j, k), h(i, j - 1, k));
    }
    if (j < n[1] && i > 0 && k > 0 && i < n[0] && k < n[2] && v0 !== (d[i + vx * (j + 1) + vxy * k] < 0)) {
      dortlu(v0, h(i - 1, j, k - 1), h(i - 1, j, k), h(i, j, k), h(i, j, k - 1));
    }
    if (k < n[2] && i > 0 && j > 0 && i < n[0] && j < n[1] && v0 !== (d[i + vx * j + vxy * (k + 1)] < 0)) {
      dortlu(v0, h(i - 1, j - 1, k), h(i, j - 1, k), h(i, j, k), h(i - 1, j, k));
    }
  }
  return indeks;
}

/**
 * Yuzey aglari: SDF'nin sifir kumesini kutu icinde ucgen aga cevirir. Normal SDF egiminden (merkezi fark).
 * Kutu sinirlari disarida (pozitif) kalmalidir; ag kapali ve belirlenimcidir.
 * @param {(x:number,y:number,z:number)=>number} sdf
 * @param {number[]} min @param {number[]} max @param {number} hucre
 * @param {{kaba?:boolean}} [secenek] kaba blok taramasi (varsayilan acik; sonuc ayni, daha hizli)
 * @returns {{konum:Float32Array, normal:Float32Array, indeks:Uint32Array}}
 */
export function yuzeyAgi(sdf, min, max, hucre, { kaba = true } = {}) {
  const n = [0, 1, 2].map((e) => Math.max(2, Math.ceil((max[e] - min[e]) / hucre)));
  const d = izgaraDoldur(sdf, min, n, hucre, kaba);
  const { hucreTepe, konum } = tepeKur(d, min, n, hucre);
  const indeks = yuzleriKur(d, n, hucreTepe);
  const normal = new Float32Array(konum.length);
  const e = hucre * 0.5;
  for (let v = 0; v < konum.length; v += 3) {
    const [x, y, z] = [konum[v], konum[v + 1], konum[v + 2]];
    const gx = sdf(x + e, y, z) - sdf(x - e, y, z), gy = sdf(x, y + e, z) - sdf(x, y - e, z);
    const gz = sdf(x, y, z + e) - sdf(x, y, z - e);
    const l = Math.hypot(gx, gy, gz) || 1;
    normal[v] = gx / l; normal[v + 1] = gy / l; normal[v + 2] = gz / l;
  }
  return { konum: new Float32Array(konum), normal, indeks: new Uint32Array(indeks) };
}

/** Ag -> BufferGeometry. */
export function agGeometri(THREE, ag) {
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(ag.konum, 3));
  geo.setAttribute('normal', new THREE.BufferAttribute(ag.normal, 3));
  geo.setIndex(new THREE.BufferAttribute(ag.indeks, 1));
  geo.computeBoundingBox();
  geo.computeBoundingSphere();
  return geo;
}
