// Bindirme kipi (cfg.overlay): saydam RGBA kareler, kurgu planin videosunun ustune bindirir.
// Arka plani dolduran parcalar (gok kubbesi, scene.background, duz zemin, bulut altligi) cizilmez; parcacik, ozne ve
// efekt kalir. Sis yalniz nesnelere etki eder (fon olmadigi icin fona boya basilmaz).

/** Bu alfanin alti (8 bitte 2/255'ten az) tam saydam yazilir. */
export const ALFA_ESIK = 2 / 255;

/** Atmosfer parcalarinin "arka plani doldurur" isareti (userData anahtari). */
export const ARKA_PLAN_ISARETI = 'ffArkaPlan';

/** Nesneyi arka plan parcasi olarak isaretler; ayni nesneyi dondurur. */
export function arkaPlanIsaretle(nesne) {
  if (nesne) nesne.userData[ARKA_PLAN_ISARETI] = true;
  return nesne;
}

/**
 * scene.background'u bosaltir ve isaretli nesneleri gizler. Her karede cagrilabilir (modul fonu sonradan koysa da).
 * @param {object} scene
 * @returns {number} gizlenen nesne sayisi
 */
export function arkaPlaniGizle(scene) {
  scene.background = null;
  let sayi = 0;
  scene.traverse((o) => {
    if (o.userData?.[ARKA_PLAN_ISARETI] && o.visible) {
      o.visible = false;
      sayi++;
    }
  });
  return sayi;
}

function malzemeler(o) {
  if (!o.material) return [];
  return Array.isArray(o.material) ? o.material : [o.material];
}

/**
 * Toplamali (AdditiveBlending) malzemeler saydam hedefte alfaya 1 ekler; isik dokusunun siyah kismi bile opak olur
 * (hologram izgarasi siyah zemin gibi gorunur). Bindirmede renk eklenir, alfa korunur; gorunurluk bindirmeKaynak'taki
 * max(r,g,b) alfasindan gelir. Idempotent; degistirilen malzeme sayisini dondurur.
 * @param {object} scene @param {object} THREE
 */
export function toplamaliAlfasiz(scene, THREE) {
  let sayi = 0;
  scene.traverse((o) => {
    for (const m of malzemeler(o)) {
      if (m.blending !== THREE.AdditiveBlending) continue;
      m.blending = THREE.CustomBlending;
      m.blendEquation = THREE.AddEquation;
      m.blendSrc = THREE.SrcAlphaFactor;
      m.blendDst = THREE.OneFactor;
      m.blendEquationAlpha = THREE.AddEquation;
      m.blendSrcAlpha = THREE.ZeroFactor;
      m.blendDstAlpha = THREE.OneFactor;
      m.needsUpdate = true;
      sayi++;
    }
  });
  return sayi;
}

// Bindirme ciktisi iki adimdir (I1, I2):
//  1) 2x dokuda texel: alfa = max(a, max(rgb)) (bloom isigi alfa tasimaz), duz renk = on-carpilmis / alfa; ton esleme
//     DUZ renge uygulanir ve sonuc yeniden alfayla carpilir: T(P/a)*a. Neutral'in karanlik ucu (offset) on-carpilmis
//     degere uygulanirsa dusuk alfali beyaz kenar griye duser (koyu hale).
//  2) 1x'te 2x2 ortalama on-carpilmis uzayda alinir; alfa esigi (2/255) ORTALAMADAN SONRA uygulanir, sonra duz
//     alfaya bolunur. Ciktida 0 < alfa < 2/255 piksel kalmaz.
// Asagidaki saf JS esleri (neutralTon, bindirmeTexel, bindirmeIndir) TSL dugumleriyle ayni sirayi izler; testler bunlar
// uzerinden matematigi sabitler.

const ofset = (x) => (x < 0.08 ? x - 6.25 * x * x : 0.04);

/** three r187 NeutralToneMapping'in saf JS esi (pozlama 1). @param {number[]} renk dogrusal rgb */
export function neutralTon(renk) {
  const o = ofset(Math.min(...renk));
  const c = renk.map((v) => v - o);
  const tepe = Math.max(...c);
  if (tepe < 0.76) return c;
  const d = 0.24;
  const yeniTepe = 1 - (d * d) / (tepe + d - 0.76);
  const k = c.map((v) => (v * yeniTepe) / tepe);
  const g = 1 - 1 / (0.15 * (tepe - yeniTepe) + 1);
  return k.map((v) => v + (yeniTepe - v) * g);
}

/** Saf texel (2x doku): on-carpilmis rgb + sahne alfasi -> [T(duz)*a (3), a]. */
export function bindirmeTexel(onCarpilmis, alfa) {
  const a = Math.min(1, Math.max(0, Math.max(alfa, ...onCarpilmis)));
  if (a <= 0) return [0, 0, 0, 0];
  const t = neutralTon(onCarpilmis.map((v) => v / a));
  return [...t.map((v) => v * a), a];
}

/** Saf 2x2 indirim: dort texel ortalamasi, esik ortalamadan sonra, duz alfaya bolme (rgb en cok 1). */
export function bindirmeIndir(dortlu) {
  const ort = [0, 1, 2, 3].map((k) => dortlu.reduce((t, x) => t + x[k], 0) / dortlu.length);
  const a = ort[3] >= ALFA_ESIK ? ort[3] : 0;
  if (a === 0) return [0, 0, 0, 0];
  return [...ort.slice(0, 3).map((v) => Math.min(1, v / a)), a];
}

/**
 * TSL texel dugumu (adim 1): sahne gecisinin dogrusal, on-carpilmis rengi -> vec4(T(duz)*a, a).
 * @param {object} TSL
 * @param {object} renk vec4 dugumu
 * @param {(c:object)=>object} tonla vec4 -> ton eslenmis vec4 (renderOutput)
 */
export function bindirmeKaynak(TSL, renk, tonla) {
  const { vec4, max, clamp, float } = TSL;
  const a = clamp(max(renk.a, max(renk.r, max(renk.g, renk.b))), 0, 1);
  const duz = renk.rgb.div(max(a, float(1e-4)));
  return vec4(tonla(vec4(duz, 1)).rgb.mul(a), a);
}

/**
 * TSL indirim dugumu (adim 2): 2x2 ortalanmis on-carpilmis ornek -> duz alfali cikti; esik ortalamadan sonra.
 * @param {object} TSL
 * @param {object} ornek vec4 dugumu (dogrusal suzgecle ornekleme = 2x2 ortalama)
 */
export function bindirmeSon(TSL, ornek) {
  const { vec4, max, min, float, step } = TSL;
  const gecer = step(ALFA_ESIK, ornek.a);
  const a = ornek.a.mul(gecer);
  return vec4(min(ornek.rgb.div(max(ornek.a, float(1e-4))), 1).mul(gecer), a);
}
