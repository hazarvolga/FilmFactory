// Donusumlerin ortak yardimcilari: ayar cozumu, hedef agaci, tohumlu yuzey ornekleme, yon vektoru, sinir kutusu.
import { MeshSurfaceSampler } from 'three/addons/math/MeshSurfaceSampler.js';

const sinirla = (x, a, b) => Math.min(b, Math.max(a, x));

export const YONLER = Object.freeze({
  asagi: [0, -1, 0], yukari: [0, 1, 0], sol: [-1, 0, 0], sag: [1, 0, 0], ileri: [0, 0, -1], geri: [0, 0, 1],
});

/** @param {object} ham @param {object} varsayilan */
export function ayarCoz(ham = {}, varsayilan = {}) {
  const a = { ...varsayilan, ...Object.fromEntries(Object.entries(ham || {}).filter(([, v]) => v !== undefined && v !== null)) };
  const baslangic = Math.max(0, Number(a.baslangic_s ?? 0));
  const bitis = Math.max(baslangic, Number(a.bitis_s ?? baslangic + 1));
  return {
    ...a,
    baslangic_s: baslangic,
    bitis_s: bitis,
    parca_sayisi: Math.round(sinirla(Number(a.parca_sayisi ?? 5000), 100, 200000)),
  };
}

/** Hedef altindaki ornekli olmayan Mesh'ler (gorunur). */
export function meshler(hedef) {
  const liste = [];
  hedef.updateMatrixWorld(true);
  hedef.traverse((n) => { if (n.isMesh && !n.isInstancedMesh && n.geometry?.attributes?.position) liste.push(n); });
  return liste;
}

function alan(mesh) {
  const g = mesh.geometry, p = g.attributes.position, idx = g.index;
  const n = idx ? idx.count : p.count;
  let toplam = 0;
  const a = [0, 0, 0], b = [0, 0, 0], c = [0, 0, 0];
  const oku = (i, v) => { v[0] = p.getX(i); v[1] = p.getY(i); v[2] = p.getZ(i); };
  for (let i = 0; i + 2 < n; i += 3) {
    oku(idx ? idx.getX(i) : i, a); oku(idx ? idx.getX(i + 1) : i + 1, b); oku(idx ? idx.getX(i + 2) : i + 2, c);
    const u = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], v = [c[0] - a[0], c[1] - a[1], c[2] - a[2]];
    toplam += 0.5 * Math.hypot(u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]);
  }
  const s = mesh.matrixWorld.getMaxScaleOnAxis();
  return toplam * s * s;
}

/**
 * Hedefin yuzeyinden n tohumlu nokta (dunya uzayi). Meshler alanla orantili paylasilir.
 * @returns {{sayi:number, konum:Float32Array, normal:Float32Array}}
 */
export function yuzeyOrnekle(ctx, hedef, n, ad) {
  const { THREE } = ctx;
  const liste = meshler(hedef);
  if (!liste.length) throw new Error('donusum hedefinde orneklenecek mesh yok');
  const alanlar = liste.map(alan);
  const toplam = alanlar.reduce((x, y) => x + y, 0) || 1;
  const konum = new Float32Array(n * 3), normal = new Float32Array(n * 3);
  const rand = ctx.prng(`donusum:${ad}:ornek`);
  const p = new THREE.Vector3(), nn = new THREE.Vector3(), nm = new THREE.Matrix3();
  let k = 0;
  liste.forEach((mesh, mi) => {
    const pay = mi === liste.length - 1 ? n - k : Math.round((n * alanlar[mi]) / toplam);
    if (pay <= 0) return;
    const ornekleyici = new MeshSurfaceSampler(mesh).setRandomGenerator(rand).build();
    nm.getNormalMatrix(mesh.matrixWorld);
    for (let i = 0; i < pay && k < n; i++, k++) {
      ornekleyici.sample(p, nn);
      p.applyMatrix4(mesh.matrixWorld);
      nn.applyMatrix3(nm).normalize();
      konum.set([p.x, p.y, p.z], k * 3);
      normal.set([nn.x, nn.y, nn.z], k * 3);
    }
  });
  return { sayi: n, konum, normal };
}

/** Dunya sinir kutusu: {min, max, merkez, boyut} dizileri. */
export function sinirKutusu(ctx, hedef) {
  const kutu = new ctx.THREE.Box3().setFromObject(hedef);
  const min = kutu.min.toArray(), max = kutu.max.toArray();
  return { min, max, merkez: min.map((v, i) => (v + max[i]) / 2), boyut: max.map((v, i) => v - min[i]) };
}

/** Noktanin yon ekseninde 0 (ilk) .. 1 (son) sirasi. yon "asagi" ise ustteki noktalar once. */
export function siraKur(kutu, yon) {
  const d = YONLER[yon] ?? YONLER.asagi;
  const izdus = (x, y, z) => d[0] * x + d[1] * y + d[2] * z;
  const koseler = [];
  for (const x of [kutu.min[0], kutu.max[0]]) for (const y of [kutu.min[1], kutu.max[1]]) {
    for (const z of [kutu.min[2], kutu.max[2]]) koseler.push(izdus(x, y, z));
  }
  const enk = Math.min(...koseler), enb = Math.max(...koseler);
  return (x, y, z) => (enb > enk ? (izdus(x, y, z) - enk) / (enb - enk) : 0);
}
