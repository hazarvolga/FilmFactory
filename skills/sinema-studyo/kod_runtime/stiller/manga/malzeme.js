// Manga / cizgi roman: basamakli (toon) isik ve murekkep konturu. Isik basamaklari golge/yari ton/isik bolgeleridir;
// malzemenin kendi rengi korunur, sahneye ton basilmaz. Kontur ctx.post.kontur ile post zincirine eklenir.
export const KURALLAR = Object.freeze({ isik_basamaklari: 3, kontur: Object.freeze({ acik: true, kalinlik_px: 1.5 }) });
const GOLGE = 0.16;
const KAGIT = 0.93;

/**
 * Basamak dokusunun texel degerleri (saf). Toon dokusu N.L*0.5+0.5 ile orneklenir: ilk yari (N.L<0) golge,
 * ikinci yari n-1 artan basamak.
 * @param {number} n basamak sayisi (2..6)
 * @returns {number[]} 0..1
 */
export function basamakDegerleri(n) {
  const b = Math.min(6, Math.max(2, Math.round(n)));
  const golge = Array(b - 1).fill(GOLGE);
  const isik = Array.from({ length: b - 1 }, (_, i) => GOLGE + ((1 - GOLGE) * (i + 1)) / (b - 1));
  return [...golge, ...isik];
}

/** NearestFilter tek satirlik basamak dokusu. */
export function basamakDokusu(THREE, n) {
  const d = basamakDegerleri(n);
  const veri = new Uint8Array(d.length * 4);
  d.forEach((v, i) => { const x = Math.round(v * 255); veri.set([x, x, x, 255], i * 4); });
  const doku = new THREE.DataTexture(veri, d.length, 1, THREE.RGBAFormat);
  doku.minFilter = THREE.NearestFilter;
  doku.magFilter = THREE.NearestFilter;
  doku.generateMipmaps = false;
  doku.needsUpdate = true;
  return doku;
}

const RENKLER = ['color', 'emissive'];
const AYNEN = ['colorNode', 'emissiveNode', 'maskNode', 'positionNode', 'map', 'side', 'transparent', 'opacity', 'alphaTest',
  'depthWrite'];

/** Standart malzemeyi ayni gorunur ozelliklerle toon malzemeye cevirir (yeni malzeme; dugumler paylasilir). */
export function toonMalzeme(THREE, kaynak, doku) {
  const m = new THREE.MeshToonNodeMaterial({ gradientMap: doku });
  for (const a of RENKLER) if (kaynak[a]?.isColor) m[a] = kaynak[a].clone();
  for (const a of AYNEN) if (kaynak[a] !== undefined && kaynak[a] !== null) m[a] = kaynak[a];
  m.name = `${kaynak.name || 'malzeme'}-toon`;
  return m;
}

/**
 * Sahnedeki standart malzemeleri toon'a cevirir, konturu acar.
 * @param {object} ctx @param {object} [sahne] {ozne, atmosfer, donusum}
 */
export function uygula(ctx, sahne = {}) {
  const { THREE, scene } = ctx;
  const doku = basamakDokusu(THREE, KURALLAR.isik_basamaklari);
  if (!scene.background) scene.background = new THREE.Color(KAGIT, KAGIT, KAGIT * 0.99);
  const cevrilen = new Map();
  scene.traverse((o) => {
    if (!o.isMesh || !o.material?.isMeshStandardNodeMaterial) return;
    if (!cevrilen.has(o.material)) cevrilen.set(o.material, toonMalzeme(THREE, o.material, doku));
    o.material = cevrilen.get(o.material);
  });
  // Kagit fonda parlama halesi cizgiyi yumusatir: manga karesinde bloom kapali.
  ctx.post.bloom(null);
  if (KURALLAR.kontur.acik) ctx.post.kontur({ kalinlik_px: KURALLAR.kontur.kalinlik_px, esik: 0.5 });
  return { ad: 'manga', cevrilen: cevrilen.size, sahne: Boolean(sahne.ozne), guncelle() {} };
}
