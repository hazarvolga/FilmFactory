// Atmosferlerin ortak yapi taslari: ayar cozumu, gok kubbesi, sis, zemin, zaman uniform'u.
import { arkaPlanIsaretle } from '../host/bindirme.js';

export { arkaPlanIsaretle };

// Gok ve sis rengi ortamin fiziksel rengidir (gok, su, toz) ve isik rengiyle carpilir; sahneye ton/grade basilmaz.

const sinirla = (x, a, b) => Math.min(b, Math.max(a, x));

/** Ruzgar bileseni siniri (m/s). Katalog ve scripts/_kod_tarif.py _SINIR ile ayni (test_kod_sozlesme). */
export const RUZGAR_SINIR = Object.freeze([-5, 5]);

/**
 * @param {object} [ayar] {yogunluk, ruzgar, merkez, isik_rengi}
 * @param {{yogunluk:number, ruzgar:number[]}} varsayilan
 */
export function ayarCoz(ayar = {}, varsayilan = { yogunluk: 0.5, ruzgar: [0, 0, 0] }) {
  const r = Array.isArray(ayar.ruzgar) && ayar.ruzgar.length === 3 ? ayar.ruzgar.map(Number) : varsayilan.ruzgar;
  return {
    yogunluk: sinirla(Number(ayar.yogunluk ?? varsayilan.yogunluk), 0, 1),
    ruzgar: r.map((v) => sinirla(v, RUZGAR_SINIR[0], RUZGAR_SINIR[1])),
    merkez: Array.isArray(ayar.merkez) ? ayar.merkez.map(Number) : [0, 0, 0],
    isik_rengi: ayar.isik_rengi ?? '#ffffff',
  };
}

/** Ortam rengini isik rengiyle carpar (yeni Color). */
export function isikla(THREE, hex, isikRengi) {
  return new THREE.Color(hex).multiply(new THREE.Color(isikRengi));
}

/**
 * Uc renkli gok kubbesi (ust, ufuk, alt). Sisten etkilenmez. Gok renkleri `scene.userData.ffGok`'a yazilir: isik
 * parcasi ortam haritasini (yansima), dolguyu ve yarim kureyi bu goge gore kurar.
 */
export function gokKur(ctx, { ust, ufuk, alt, yaricap = 1500, isikRengi = '#ffffff', gunes = null }) {
  const { THREE, TSL } = ctx;
  const dizi = (hex) => { const c = isikla(THREE, hex, isikRengi); return [c.r, c.g, c.b]; };
  ctx.scene.userData.ffGok = Object.freeze({ ust: dizi(ust), ufuk: dizi(ufuk), alt: dizi(alt) });
  const { positionLocal, normalize, mix, smoothstep, color, max } = TSL;
  const geo = new THREE.SphereGeometry(yaricap, 48, 24);
  const mat = new THREE.MeshBasicNodeMaterial({ side: THREE.BackSide, depthWrite: false });
  const y = normalize(positionLocal).y;
  const cU = color(isikla(THREE, ust, isikRengi)), cH = color(isikla(THREE, ufuk, isikRengi));
  const cA = color(isikla(THREE, alt, isikRengi));
  const yukari = mix(cH, cU, smoothstep(0.0, 0.55, max(y, 0)));
  const taban = mix(cA, yukari, smoothstep(-0.12, 0.02, y));
  mat.colorNode = gunes ? taban.add(gunesParlamasi(TSL, positionLocal, gunes, isikla(THREE, gunes.renk ?? 0xffffff, isikRengi))) : taban;
  mat.fog = false;
  const mesh = new THREE.Mesh(geo, mat);
  mesh.name = 'ff-gok';
  mesh.renderOrder = -10;
  mesh.frustumCulled = false;
  return arkaPlanIsaretle(mesh);
}

/**
 * Gunes (ya da ay) parlamasi: yon etrafinda dar cekirdek + genis hale. Gok kubbesinin fiziksel isigidir (kaynak),
 * goruntuye basilan ton degildir. gunes: {yon:[x,y,z] (isiga dogru), guc, renk}.
 */
function gunesParlamasi(TSL, positionLocal, gunes, renk) {
  const { normalize, dot, max, pow, vec3, color } = TSL;
  const [x, y, z] = gunes.yon;
  const n = Math.hypot(x, y, z) || 1;
  const c = max(dot(normalize(positionLocal), vec3(x / n, y / n, z / n)), 0);
  const g = gunes.guc ?? 1;
  return color(renk).mul(pow(c, 900).mul(8 * g).add(pow(c, 24).mul(0.9 * g)).add(pow(c, 4).mul(0.18 * g)));
}

/** Yukseklik sisi varsayilanlari: taban (m) sisin tam yogun oldugu yukseklik, dusus (1/m) yukari incelme hizi. */
export const YUKSEKLIK_SISI = Object.freeze({ taban: 0, dusus: 0.12 });
const SIS_ORTALAMA_MAKS = 25;

// Isin boyunca exp(-k (y - taban)) ortalamasi (kameradan noktaya), analitik; kucuk dikey farkta 1'e yaklasir.
function yukseklikOrtalamasi(kameraY, noktaY, taban, dusus) {
  const kdy = dusus * (noktaY - kameraY);
  const oran = Math.abs(kdy) < 1e-4 ? 1 - kdy / 2 : (1 - Math.exp(-kdy)) / kdy;
  return Math.min(SIS_ORTALAMA_MAKS, Math.exp(-dusus * (kameraY - taban)) * oran);
}

/**
 * Yukseklik sisi faktoru (0..1), TSL dugumunun JS esi: 1 - exp(-(yogunluk * d)^2 * h). h, isin boyunca sis
 * yogunlugunun (exp(-dusus * (y - taban))) analitik ortalamasidir; tabanda FogExp2 ile aynidir.
 * @param {number} kameraY @param {number} noktaY @param {number} mesafe
 * @param {{yogunluk:number, taban?:number, dusus?:number}} s
 */
export function yukseklikSisi(kameraY, noktaY, mesafe, { yogunluk, taban = 0, dusus = YUKSEKLIK_SISI.dusus }) {
  const h = yukseklikOrtalamasi(kameraY, noktaY, taban, dusus);
  return 1 - Math.exp(-((yogunluk * mesafe) ** 2) * h);
}

function sisDugumu(TSL, renk, yogunluk, taban, dusus) {
  const { positionWorld, cameraPosition, float, exp, abs, min, select, fog, color } = TSL;
  const d = positionWorld.sub(cameraPosition).length();
  const kdy = positionWorld.y.sub(cameraPosition.y).mul(dusus);
  const oran = select(abs(kdy).lessThan(1e-4), float(1).sub(kdy.mul(0.5)), float(1).sub(exp(kdy.negate())).div(kdy));
  const h = min(exp(cameraPosition.y.sub(taban).mul(-dusus)).mul(oran), SIS_ORTALAMA_MAKS);
  const tau = d.mul(yogunluk).pow2().mul(h);
  return fog(color(renk), float(1).sub(exp(tau.negate())));
}

/**
 * Yukseklik sisi: scene.fogNode (TSL) + uyumluluk icin scene.fog (FogExp2, ayni taban yogunlugu).
 * @param {object} ctx @param {object} renk THREE.Color @param {number} yogunluk m^-1
 * @param {{taban?:number, dusus?:number}} [y]
 */
export function sisKur(ctx, renk, yogunluk, { taban = YUKSEKLIK_SISI.taban, dusus = YUKSEKLIK_SISI.dusus } = {}) {
  const { THREE, scene, TSL } = ctx;
  scene.fog = new THREE.FogExp2(renk, yogunluk);
  scene.fogNode = sisDugumu(TSL, renk, yogunluk, taban, dusus);
  return scene.fog;
}

/** Duz zemin (y yuksekliginde). */
export function zeminKur(ctx, { renk = 0x777777, boyut = 200, puruz = 0.9, metal = 0, y = 0, segment = 1 } = {}) {
  const { THREE } = ctx;
  const geo = new THREE.PlaneGeometry(boyut, boyut, segment, segment);
  geo.rotateX(-Math.PI / 2);
  const mat = new THREE.MeshStandardNodeMaterial({ color: renk, roughness: puruz, metalness: metal });
  const mesh = new THREE.Mesh(geo, mat);
  mesh.position.y = y;
  mesh.receiveShadow = true;
  mesh.name = 'ff-zemin';
  return arkaPlanIsaretle(mesh);
}

/** Kare zamanini malzemelere tasiyan uniform; guncelle(t) icinde `.value = t`. */
export function zamanUniform(ctx) {
  return ctx.TSL.uniform(0);
}

/** Grup + parcalar: tek guncelle. */
export function topla(ctx, ad, parcalar, ek = {}) {
  const grup = new ctx.THREE.Group();
  grup.name = `ff-atmosfer-${ad}`;
  for (const p of parcalar) if (p?.nesne) grup.add(p.nesne);
  return {
    nesne: grup,
    guncelle(t) { for (const p of parcalar) p?.guncelle?.(t); },
    ...ek,
  };
}
