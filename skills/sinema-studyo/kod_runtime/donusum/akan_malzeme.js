// Akan malzeme: hedefin yuzeyi beyaz mermerden (prosedurel damar) metale (altin/gumus/bakir) akar. Maske = yon sirasi + gurultu; esik
// p = aralik(t, baslangic, bitis) ile ilerler. Ilerleme cephesinde ince yanan kenar (emissive, bloom'a girer).
import { aralik } from '../cekirdek/zaman.js';
import { ayarCoz, meshler, sinirKutusu, YONLER } from './ortak.js';
import { mermerDugumu } from '../ozne/ortak.js';

export const VARSAYILAN = { baslangic_s: 0.5, bitis_s: 3.5, malzeme: 'altin', yon: 'asagi' };
// Metal yansima renkleri (F0, dogrusal): fiziksel malzeme sabiti, renk derecelendirmesi degil.
export const METALLER = Object.freeze({
  altin: [1.0, 0.766, 0.336], gumus: [0.972, 0.96, 0.915], bakir: [0.955, 0.638, 0.538],
});
const KENAR = 0.05;
const GURULTU = 0.45;
const CIZGI = 0.012; // cephedeki parlak cizginin yari genisligi (maske uzayi)
const KABARIK_M = 0.0035; // akan katmanin yuzeyden kabarikligi (yerel m)

/** Saf durum: p ilerleme, esik maske uzayindaki cephe. */
export function durum(ayar, t) {
  const a = ayarCoz(ayar, VARSAYILAN);
  const p = aralik(t, a.baslangic_s, a.bitis_s);
  return { p, esik: -GURULTU - KENAR + p * (1 + 2 * (GURULTU + KENAR)) };
}

// Maske: yon sirasi + akisa boyuna uzatilmis gurultu (parmaklar: bazi kollar ileri akar) + ince ayrinti.
function maskeKur(ctx, kutu, a) {
  const { TSL } = ctx;
  const { positionWorld, vec3, mx_noise_float } = TSL;
  const d = YONLER[a.yon] ?? YONLER.asagi;
  const r = ctx.prng('donusum:akan_malzeme:gurultu');
  const ofset = vec3(r() * 100, r() * 100, r() * 100), ofset2 = vec3(r() * 100, r() * 100, r() * 100);
  const koseler = [];
  for (const x of [kutu.min[0], kutu.max[0]]) for (const y of [kutu.min[1], kutu.max[1]]) {
    for (const z of [kutu.min[2], kutu.max[2]]) koseler.push(d[0] * x + d[1] * y + d[2] * z);
  }
  const enk = Math.min(...koseler), enb = Math.max(...koseler);
  const dv = vec3(...d);
  const boy = positionWorld.dot(dv);
  const dik = positionWorld.sub(dv.mul(boy));
  const olcek = 3 / Math.max(0.2, Math.max(...kutu.boyut));
  const sira = boy.sub(enk).div(Math.max(1e-4, enb - enk));
  const parmak = mx_noise_float(dik.mul(olcek * 4.5).add(dv.mul(boy.mul(olcek * 0.35))).add(ofset));
  const ayrinti = mx_noise_float(positionWorld.mul(olcek * 2).add(ofset2));
  return { v: sira.add(parmak.mul(GURULTU * 0.85)).add(ayrinti.mul(GURULTU * 0.15)), dik, boy, olcek };
}

function malzemeKur(ctx, kutu, a, esikU) {
  const { THREE, TSL } = ctx;
  const { float, mix, smoothstep, abs, mx_noise_float, color, positionLocal, normalLocal } = TSL;
  const { v, dik, boy, olcek } = maskeKur(ctx, kutu, a);
  const m = float(1).sub(smoothstep(esikU.sub(KENAR * 0.3), esikU, v));
  const metal = color(new THREE.Color(...(METALLER[a.malzeme] ?? METALLER.altin)));
  const tas = mermerDugumu(ctx, positionLocal, 1.4);
  const mat = new THREE.MeshStandardNodeMaterial();
  mat.colorNode = mix(tas.renk, metal, m);
  mat.metalnessNode = m;
  // Anizotropi izlenimi: akis yonunde uzayan cizgili puruzluluk (parlama akis boyunca uzar).
  const cizgi = abs(mx_noise_float(dik.mul(olcek * 18).add(boy.mul(olcek * 0.9))));
  mat.roughnessNode = mix(float(0.32).add(tas.damar.mul(0.15)), float(0.1).add(cizgi.mul(0.16)), m);
  const fark = abs(v.sub(esikU));
  const kenar = float(1).sub(smoothstep(0, CIZGI, fark)).mul(smoothstep(0.001, 0.02, esikU.add(0.1)));
  mat.emissiveNode = metal.mul(kenar.mul(4.5));
  // Akan katman yuzeyden hafif kabarik; cephenin hemen arkasinda damla boncugu.
  const boncuk = smoothstep(0, KENAR * 0.5, esikU.sub(v)).mul(float(1).sub(smoothstep(KENAR * 0.5, KENAR * 1.6, esikU.sub(v))));
  mat.positionNode = positionLocal.add(normalLocal.mul(m.mul(KABARIK_M).add(boncuk.mul(KABARIK_M * 0.8))));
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
