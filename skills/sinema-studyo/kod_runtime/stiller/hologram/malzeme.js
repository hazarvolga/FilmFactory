import { arkaPlanIsaretle } from '../../host/bindirme.js';

// Hologram nokta bulutu: ozne yuzeyi parlak toplamali noktalar (donusum.nokta_bulutu), karanlik fon, neon izgara zemin,
// projektor halkasi ve guclu bloom. Neon renk isik/isima rengidir (palet_ipucu_isik); goruntuye ton basilmaz.
export const KURALLAR = Object.freeze({ isik_basamaklari: 1, kontur: Object.freeze({ acik: false, kalinlik_px: 1 }) });
export const NEON = '#39e6ff';
const FON = 0.006;
const IZGARA_BOYUT = 40;
const IZGARA_ARALIK = 0.5;
const TARAMA_HIZ = 1.6;
const TARAMA_MENZIL = 12;
const HALKA_DONUS = 0.35; // rad/sn

/** Nokta bulutu donusumune eklenecek alanlar: isiyan nokta rengi ve boyu. */
export function donusumEk(ad) {
  return ad === 'nokta_bulutu' ? { renk: [0.12, 0.62, 0.95], boyut: 0.0045, titresim: 0.008 } : {};
}

/** Tarama halkasinin yaricapi (saf, m): zamanla disari yayilir ve doner. */
export function taramaYaricapi(t) {
  return ((t * TARAMA_HIZ) % TARAMA_MENZIL + TARAMA_MENZIL) % TARAMA_MENZIL;
}

function izgaraKur(ctx, merkez, taramaU) {
  const { THREE, TSL } = ctx;
  const { positionWorld, cameraPosition, fract, abs, fwidth, min, max, smoothstep, float, color, vec2, exp, length,
    distance } = TSL;
  const geo = new THREE.PlaneGeometry(IZGARA_BOYUT, IZGARA_BOYUT);
  geo.rotateX(-Math.PI / 2);
  const mat = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending });
  const xz = vec2(positionWorld.x.sub(merkez[0]), positionWorld.z.sub(merkez[2]));
  // Ana cizgiler (IZGARA_ARALIK) ve hucre ici nokta matrisi (bes kat sik). fwidth ile kenar yumusatma: uzakta incelir.
  const g = xz.div(IZGARA_ARALIK);
  const f = abs(fract(g.sub(0.5)).sub(0.5)).div(fwidth(g));
  const cizgi = float(1).sub(min(min(f.x, f.y), 1));
  const gn = xz.div(IZGARA_ARALIK / 5);
  const fn = abs(fract(gn.sub(0.5)).sub(0.5)).div(fwidth(gn).max(1e-4));
  const nokta = float(1).sub(min(length(fn).mul(0.7), 1));
  const r = length(xz);
  const solma = float(1).sub(smoothstep(4, IZGARA_BOYUT * 0.45, r));
  // Derinlik: kameradan uzaklastikca karanlikta kaybolur (hologram odasinin derinligi); yakin cizgi parlak.
  const derinlik = exp(distance(positionWorld, cameraPosition).mul(-0.16));
  const tarama = exp(r.sub(taramaU).pow(2).negate().div(0.08));
  const isik = cizgi.mul(0.45).add(nokta.mul(0.1)).add(tarama.mul(cizgi.mul(1.4).add(0.08)));
  mat.colorNode = color(new THREE.Color(NEON)).mul(isik.mul(solma).mul(max(derinlik, 0.04)));
  mat.fog = false;
  const mesh = new THREE.Mesh(geo, mat);
  mesh.position.set(merkez[0], 0.002, merkez[2]);
  mesh.name = 'ff-hologram-izgara';
  mesh.renderOrder = 1;
  // Izgara kadrajin altini dolduran duz zemindir: bindirmede arka plan (halka ve noktalar kalir).
  return arkaPlanIsaretle(mesh);
}

function halkaKur(ctx, merkez, yaricap, donusU) {
  const { THREE, TSL } = ctx;
  const { uv, vec2, length, atan, abs, fwidth, max, float, smoothstep, fract, step, color } = TSL;
  const mat = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending });
  const p = uv().sub(0.5).mul(2 * 1.25);
  const r = length(p);
  const aw = fwidth(r).max(1e-4);
  const ince = (m, w) => max(float(1).sub(abs(r.sub(m)).div(max(aw.mul(1.2), w))), 0);
  const aci = atan(p.y, p.x).add(donusU);
  const kesik = step(fract(aci.div(Math.PI * 2).mul(24)), 0.55);
  const isaret = step(fract(aci.div(Math.PI * 2).mul(72)), 0.12).mul(ince(0.88, 0.03));
  const ic = float(1).sub(smoothstep(0.0, 0.95, r)).mul(0.06);
  const isik = ince(0.96, 0.04).mul(1.6).add(ince(0.8, 0.012).mul(0.7)).add(ince(1.12, 0.02).mul(kesik).mul(0.9))
    .add(isaret.mul(0.6)).add(ic);
  mat.colorNode = color(new THREE.Color(NEON)).mul(isik.mul(2.2));
  mat.fog = false;
  const halka = new THREE.Mesh(new THREE.PlaneGeometry(yaricap * 2.5, yaricap * 2.5), mat);
  halka.rotation.x = -Math.PI / 2;
  halka.position.set(merkez[0], 0.004, merkez[2]);
  halka.renderOrder = 2;
  halka.name = 'ff-hologram-halka';
  return halka;
}

/**
 * @param {object} ctx
 * @param {{ozne?:object, donusum?:object, donusumAd?:string}} sahne donusum: nokta_bulutu sonucu (zorunlu)
 */
export function uygula(ctx, sahne = {}) {
  const { THREE, TSL, scene } = ctx;
  const bulut = sahne.donusum;
  if (!bulut?.ornek || (sahne.donusumAd && sahne.donusumAd !== 'nokta_bulutu')) {
    throw new Error('hologram stili donusum.nokta_bulutu gerektirir (paket.json gerekli_parcalar)');
  }
  scene.background = new THREE.Color(FON, FON, FON);
  for (const e of sahne.ozne?.ekler ?? []) e.visible = false;
  const kutu = new THREE.Box3().setFromBufferAttribute(new THREE.BufferAttribute(bulut.ornek.konum, 3));
  const merkez = [(kutu.min.x + kutu.max.x) / 2, 0, (kutu.min.z + kutu.max.z) / 2];
  const yaricap = Math.max(0.3, Math.max(kutu.max.x - kutu.min.x, kutu.max.z - kutu.min.z) * 0.7);
  const taramaU = TSL.uniform(0);
  const donusU = TSL.uniform(0);
  const izgara = izgaraKur(ctx, merkez, taramaU);
  scene.add(izgara, halkaKur(ctx, merkez, yaricap, donusU));
  ctx.post.bloom({ esik: 0.3, guc: 0.85, yaricap: 0.5 });
  // Isiksiz, toplamali isima sahnesi: ortam ortusunun karartacagi aydinlatilmis yuzey yok, yalniz izgaranin
  // derinlik kenarlarini karartir ve kare suresine eklenir: AO kapali.
  ctx.post.ao(null);
  return { ad: 'hologram', guncelle(t) { taramaU.value = taramaYaricapi(t); donusU.value = t * HALKA_DONUS; } };
}
