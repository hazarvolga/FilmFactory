// Host'un saf yardimcilari (tarayici gerektirmez, Node testlerinde de calisir).
// S2 cfg semasi: {surum:1, mod, width, height, fps, frames, seed, renderer, overlay, onizleme, modul_url, tarif,
//   set, kamera, zaman:{baslangic_s}, look, varliklar:[{id,url}], bake_url}
import { akis } from '../cekirdek/prng.js';

export const RENDERERLER = Object.freeze(['webgpu', 'webgpu-forcewebgl', 'webgl']);
export const MODLAR = Object.freeze(['tarif', 'serbest']);
const MAKS_KENAR = 8192;

function pozitifTam(cfg, ad, ust) {
  const v = cfg[ad];
  if (!Number.isSafeInteger(v) || v <= 0 || v > ust) {
    throw new Error(`cfg.${ad} 1 ile ${ust} arasinda tamsayi olmali (gelen: ${JSON.stringify(v)})`);
  }
  return v;
}

/**
 * cfg'yi dogrular, varsayilanlari doldurur; girdiyi degistirmez, yeni nesne doner. Hata durumunda Error atar.
 * @param {object} ham
 * @returns {object}
 */
export function cfgDogrula(ham) {
  if (!ham || typeof ham !== 'object') throw new Error('cfg nesne olmali');
  if (ham.surum !== 1) throw new Error(`cfg.surum 1 olmali (gelen: ${JSON.stringify(ham.surum)})`);
  if (!MODLAR.includes(ham.mod)) throw new Error(`cfg.mod ${MODLAR.join('|')} olmali`);
  const renderer = ham.renderer ?? 'webgpu-forcewebgl';
  if (!RENDERERLER.includes(renderer)) throw new Error(`cfg.renderer ${RENDERERLER.join('|')} olmali`);
  pozitifTam(ham, 'width', MAKS_KENAR);
  pozitifTam(ham, 'height', MAKS_KENAR);
  pozitifTam(ham, 'frames', 60 * 240);
  if (!Number.isFinite(ham.fps) || ham.fps <= 0 || ham.fps > 240) throw new Error('cfg.fps 0 ile 240 arasinda olmali');
  if (ham.mod === 'serbest' && (typeof ham.modul_url !== 'string' || !ham.modul_url)) {
    throw new Error('serbest modda cfg.modul_url gerekli');
  }
  if (ham.mod === 'tarif' && (!ham.tarif || typeof ham.tarif !== 'object')) {
    throw new Error('tarif modunda cfg.tarif gerekli');
  }
  const seed = Number.isSafeInteger(ham.seed) ? ham.seed : 0;
  const baslangic = Number(ham.zaman?.baslangic_s ?? 0);
  if (!Number.isFinite(baslangic) || baslangic < 0) throw new Error('cfg.zaman.baslangic_s 0 ya da pozitif olmali');
  const varliklar = Array.isArray(ham.varliklar) ? ham.varliklar : [];
  for (const v of varliklar) {
    if (!v || typeof v.id !== 'string' || typeof v.url !== 'string') throw new Error('cfg.varliklar [{id,url}] olmali');
  }
  return Object.freeze({
    ...ham,
    renderer,
    seed,
    overlay: Boolean(ham.overlay),
    onizleme: Boolean(ham.onizleme),
    modul_url: ham.modul_url ?? null,
    tarif: ham.tarif ?? null,
    set: ham.set ?? null,
    kamera: ham.kamera ?? null,
    zaman: { baslangic_s: baslangic },
    look: ham.look ?? {},
    varliklar,
    bake_url: ham.bake_url ?? null,
  });
}

/** performance.now ve Date.now yerine gecen kare saati (ms). */
export function kareSaati(i, fps) {
  return (i * 1000) / fps;
}

/** Sahneye verilen zaman (sn): zaman.baslangic_s + i / fps. */
export function kareZamani(i, fps, baslangicS = 0) {
  return baslangicS + i / fps;
}

/**
 * Modul yuklenmeden once kurulan tuzaklar: Math.random tohumlu akisa, Date.now ve performance.now kare saatine
 * baglanir. Donen durum nesnesinin `kare` alani host tarafindan her karede guncellenir.
 * @param {{Math: object, Date: object, performance: object}} ortam (tarayicida globalThis)
 * @param {number} seed
 * @param {number} fps
 */
export function tuzakKur(ortam, seed, fps) {
  const durum = { kare: 0 };
  const saat = () => kareSaati(durum.kare, fps);
  ortam.Math.random = akis(seed, '__host');
  ortam.Date.now = saat;
  ortam.performance.now = saat;
  return durum;
}

/** Bake kipi (sinema.py kod bake): sayfa adresinde `bake=1`. */
export function bakeKipiMi(arama) {
  return new URLSearchParams(arama || '').get('bake') === '1';
}

const BAKE_PARCA = 0x8000;

/**
 * Modulun bake(ctx) ciktisini (ArrayBuffer ya da tipli dizi) capture.mjs'nin ham bayt olarak yazacagi data URL'e cevirir.
 * @param {ArrayBuffer|ArrayBufferView} veri
 * @returns {string}
 */
export function bakeVeriUrl(veri) {
  let b;
  if (veri instanceof ArrayBuffer) b = new Uint8Array(veri);
  else if (ArrayBuffer.isView(veri)) b = new Uint8Array(veri.buffer, veri.byteOffset, veri.byteLength);
  else throw new Error('bake(ctx) ArrayBuffer ya da tipli dizi dondurmeli');
  let ikili = '';
  for (let i = 0; i < b.length; i += BAKE_PARCA) ikili += String.fromCharCode(...b.subarray(i, i + BAKE_PARCA));
  return `data:application/octet-stream;base64,${btoa(ikili)}`;
}

/** WebGL readPixels alttan uste satirlari ustten alta cevirir (yeni dizi). */
export function satirlariCevir(kaynak, W, H) {
  const satir = W * 4;
  const hedef = new Uint8ClampedArray(kaynak.length);
  for (let y = 0; y < H; y++) hedef.set(kaynak.subarray(y * satir, (y + 1) * satir), (H - 1 - y) * satir);
  return hedef;
}
