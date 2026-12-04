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
 * (hologram izgarasi siyah zemin gibi gorunur). Bindirmede renk eklenir, alfa korunur; gorunurluk bindirmeCikti'deki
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

/**
 * Sahne gecisinin dogrusal, on-carpilmis (saydam hedefe NormalBlending) rengini duz alfaya cevirir.
 * Bloom isigi alfa tasimaz; alfa = max(a, max(r,g,b)) ile isilti gorunur kalir, renk alfaya bolunur.
 * Ton esleme bu duz renge uygulanir; PNG'de kenarlarda koyu hale olusmaz.
 * @param {object} TSL
 * @param {object} renk vec4 dugumu
 */
export function bindirmeCikti(TSL, renk) {
  const { vec4, max, clamp, float, step } = TSL;
  const ham = clamp(max(renk.a, max(renk.r, max(renk.g, renk.b))), 0, 1);
  // Bloom'un tum kareye yayilan 1/255 duzeyindeki izi gorunmez ama fonu "kirli" yapar: esigin alti saydamdir.
  const a = ham.mul(step(ALFA_ESIK, ham));
  return vec4(renk.rgb.div(max(a, float(1e-4))), a);
}
