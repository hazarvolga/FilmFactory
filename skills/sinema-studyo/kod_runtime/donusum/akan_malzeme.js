// Akan malzeme: hedefin yuzeyi mat beyazdan metale (altin/gumus/bakir) akar. Maske = yon sirasi + gurultu; esik
// p = aralik(t, baslangic, bitis) ile ilerler. Ilerleme cephesinde ince yanan kenar (emissive, bloom'a girer).
import { aralik } from '../cekirdek/zaman.js';
import { ayarCoz, meshler, sinirKutusu, YONLER } from './ortak.js';

export const VARSAYILAN = { baslangic_s: 0.5, bitis_s: 3.5, malzeme: 'altin', yon: 'asagi' };
// Metal yansima renkleri (F0, dogrusal): fiziksel malzeme sabiti, renk derecelendirmesi degil.
export const METALLER = Object.freeze({
  altin: [1.0, 0.766, 0.336], gumus: [0.972, 0.96, 0.915], bakir: [0.955, 0.638, 0.538],
});
const KENAR = 0.06;
const GURULTU = 0.22;

/** Saf durum: p ilerleme, esik maske uzayindaki cephe. */
export function durum(ayar, t) {
  const a = ayarCoz(ayar, VARSAYILAN);
  const p = aralik(t, a.baslangic_s, a.bitis_s);
  return { p, esik: -GURULTU - KENAR + p * (1 + 2 * (GURULTU + KENAR)) };
}

function malzemeKur(ctx, kutu, a, esikU) {
  const { THREE, TSL } = ctx;
  const { positionWorld, vec3, float, mix, smoothstep, abs, mx_noise_float, color } = TSL;
  const d = YONLER[a.yon] ?? YONLER.asagi;
  const r = ctx.prng('donusum:akan_malzeme:gurultu');
  const ofset = vec3(r() * 100, r() * 100, r() * 100);
  const koseler = [];
  for (const x of [kutu.min[0], kutu.max[0]]) for (const y of [kutu.min[1], kutu.max[1]]) {
    for (const z of [kutu.min[2], kutu.max[2]]) koseler.push(d[0] * x + d[1] * y + d[2] * z);
  }
  const enk = Math.min(...koseler), enb = Math.max(...koseler);
  const sira = positionWorld.dot(vec3(...d)).sub(enk).div(Math.max(1e-4, enb - enk));
  const olcek = 3 / Math.max(0.2, Math.max(...kutu.boyut));
  const g = mx_noise_float(positionWorld.mul(olcek).add(ofset)).mul(GURULTU);
  const v = sira.add(g);
  const m = float(1).sub(smoothstep(esikU.sub(KENAR * 0.35), esikU, v));
  const metal = color(new THREE.Color(...(METALLER[a.malzeme] ?? METALLER.altin)));
  const mat = new THREE.MeshStandardNodeMaterial();
  mat.colorNode = mix(color(new THREE.Color(0.82, 0.82, 0.8)), metal, m);
  mat.metalnessNode = m;
  mat.roughnessNode = mix(float(0.62), float(0.22), m);
  const kenar = float(1).sub(smoothstep(0, KENAR, abs(v.sub(esikU)))).mul(smoothstep(0.001, 0.02, esikU.add(0.1)));
  mat.emissiveNode = metal.mul(kenar.mul(2.5));
  return mat;
}

/**
 * @param {object} ctx
 * @param {object} hedef ozne nesnesi (Object3D)
 * @param {object} [hamAyar]
 */
export function kur(ctx, hedef, hamAyar) {
  const a = ayarCoz(hamAyar, VARSAYILAN);
  const kutu = sinirKutusu(ctx, hedef);
  const esikU = ctx.TSL.uniform(durum(a, 0).esik);
  const mat = malzemeKur(ctx, kutu, a, esikU);
  for (const mesh of meshler(hedef)) mesh.material = mat;
  return {
    nesne: null,
    durum: (t) => durum(a, t),
    guncelle(t) { esikU.value = durum(a, t).esik; },
  };
}
