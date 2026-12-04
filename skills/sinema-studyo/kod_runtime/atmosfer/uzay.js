// Uzay: siyah fon, soluk nebula kubbesi (yon uzayinda fraktal gurultu, tohumlu kayma), renk sicakligina gore
// renklenen dort katmanli yildiz alani (sicak, beyaz, mavi-beyaz ve az sayida parlak yildiz), yavas suruklenme.
// Nebula gokun fiziksel isigidir (kaynak), goruntuye basilan ton degildir; bindirmede fon olarak gizlenir.
import { ayarCoz, topla, arkaPlanIsaretle } from './ortak.js';
import { kur as alan } from './parcacik_alani.js';
import { kelvinRengi } from '../isik/isik.js';

export const VARSAYILAN = { yogunluk: 0.5, ruzgar: [0, 0, 0.2] };
const NEBULA_RENK = Object.freeze({ derin: 0x0a1633, sicak: 0x3a1236, toz: 0x1b2a4a });

function nebula(ctx, yogunluk) {
  const { THREE, TSL } = ctx;
  const { positionLocal, normalize, vec3, float, smoothstep, mix, color, mx_fractal_noise_float, abs, pow } = TSL;
  const tohum = (ctx.seed % 991) * 0.211;
  const d = normalize(positionLocal);
  const n1 = mx_fractal_noise_float(d.mul(1.6).add(vec3(tohum, 0, 0)), 5, 2.0, 0.5, 1.0).mul(0.5).add(0.5);
  const n2 = mx_fractal_noise_float(d.mul(4.2).add(vec3(0, tohum, 3.1)), 4, 2.0, 0.55, 1.0).mul(0.5).add(0.5);
  // Galaksi duzlemine benzer egik bant: yogunluk banda yakin artar.
  const bant = pow(float(1).sub(abs(d.y.mul(0.8).add(d.x.mul(0.35)))), 3);
  const yog = smoothstep(0.45, 0.85, n1).mul(bant.mul(0.7).add(0.3)).mul(0.35 + 0.5 * yogunluk);
  const renk = mix(color(NEBULA_RENK.derin), color(NEBULA_RENK.sicak), smoothstep(0.4, 0.75, n2));
  const toz = smoothstep(0.55, 0.8, n2).mul(bant).mul(0.5);
  const mat = new THREE.MeshBasicNodeMaterial({ side: THREE.BackSide, depthWrite: false });
  mat.colorNode = renk.mul(yog).sub(color(NEBULA_RENK.toz).mul(toz).mul(yog)).max(0);
  mat.fog = false;
  const mesh = new THREE.Mesh(new THREE.SphereGeometry(1800, 64, 32), mat);
  mesh.name = 'ff-nebula';
  mesh.renderOrder = -10;
  mesh.frustumCulled = false;
  return { nesne: arkaPlanIsaretle(mesh) };
}

export function kur(ctx, hamAyar) {
  const a = ayarCoz(hamAyar, VARSAYILAN);
  const { THREE, scene } = ctx;
  const m = a.merkez;
  scene.background = new THREE.Color(0x000000);
  scene.fog = null;
  scene.fogNode = null;
  scene.userData.ffGok = Object.freeze({ ust: [0.004, 0.005, 0.01], ufuk: [0.006, 0.006, 0.012], alt: [0.002, 0.002, 0.004] });
  const katman = (ad, sayi, kutu, uz, boyut, parlak, kelvin) => alan(ctx, ad, {
    sayi: Math.round(sayi * (0.5 + a.yogunluk)), kutu, merkez: [m[0], m[1], m[2] - uz], ruzgar: a.ruzgar,
  }, { boyut, boyutSapma: 0.7, renk: new THREE.Color(...kelvinRengi(kelvin)).multiplyScalar(parlak), opaklik: 1, sis: false,
    yumusaklik: 0.7 });
  const yakin = katman('uzay_yakin', 500, [60, 40, 60], 10, 0.05, 2.5, 6500);
  const orta = katman('uzay_orta', 2200, [300, 200, 200], 120, 0.3, 1.6, 5200);
  const uzak = katman('uzay_uzak', 4500, [1600, 1000, 300], 700, 1.4, 1.2, 9000);
  const sicak = katman('uzay_sicak', 1200, [1600, 1000, 300], 650, 1.6, 1.3, 3800);
  const parlak = katman('uzay_parlak', 60, [1400, 900, 200], 600, 4.5, 6, 11000);
  const sonuc = topla(ctx, 'uzay', [nebula(ctx, a.yogunluk), yakin, orta, uzak, sicak, parlak], {
    isik_onerisi: { isik_rengi: '#ffffff', carpan: 1.0, ortam_guc: 0.1, anahtar_derece: [60, 15], sicaklik_k: 5800 },
  });
  scene.add(sonuc.nesne);
  return sonuc;
}
