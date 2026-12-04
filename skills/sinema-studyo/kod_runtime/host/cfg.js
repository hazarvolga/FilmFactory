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

/** Sahne saatinin sabit baslangici: 2026-01-01T00:00:00Z (ms). Argumansiz Date bu ana kare saatini ekler. */
export const EPOK = Date.UTC(2026, 0, 1);

// Argumansiz new Date() ve Date() kare saatini verir; argumanli kurulum gercek Date'e aynen gider.
// prototype.constructor da sarmalayiciya baglanir: d.constructor uzerinden gercek saate kacilmaz.
function kareTarihi(Asil, simdi) {
  function FFDate(...arglar) {
    if (!new.target) return new Asil(simdi()).toString();
    return Reflect.construct(Asil, arglar.length ? arglar : [simdi()], new.target);
  }
  FFDate.prototype = Asil.prototype;
  Object.defineProperty(Asil.prototype, 'constructor', { value: FFDate, writable: true, configurable: true });
  FFDate.UTC = Asil.UTC;
  FFDate.parse = Asil.parse;
  FFDate.now = simdi;
  return FFDate;
}

const TAMSAYI_DIZI = /^(Int8|Uint8|Uint8Clamped|Int16|Uint16|Int32|Uint32|BigInt64|BigUint64)Array$/;

// crypto.getRandomValues ve randomUUID tohumlu akistan beslenir (ayri akis: Math.random dizisini kaydirmaz).
function kriptoTuzagi(kripto, rand) {
  const bayt = () => Math.floor(rand() * 256);
  const doldur = (dizi) => {
    const ad = dizi?.constructor?.name ?? '';
    if (!TAMSAYI_DIZI.test(ad)) throw new TypeError('getRandomValues yalniz tamsayi tipli dizi alir');
    const b = new Uint8Array(dizi.buffer, dizi.byteOffset, dizi.byteLength);
    for (let i = 0; i < b.length; i++) b[i] = bayt();
    return dizi;
  };
  kripto.getRandomValues = doldur;
  kripto.randomUUID = () => {
    const b = doldur(new Uint8Array(16));
    b[6] = (b[6] & 0x0f) | 0x40;
    b[8] = (b[8] & 0x3f) | 0x80;
    const h = [...b].map((x) => x.toString(16).padStart(2, '0')).join('');
    return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
  };
}

/**
 * Modul yuklenmeden once kurulan tuzaklar: Math.random ve crypto tohumlu akislara, performance.now kare saatine,
 * Date (argumansiz kurulum, Date(), Date.now) EPOK + kare saatine baglanir. Donen durum nesnesinin `kare` alani host
 * tarafindan her karede guncellenir.
 * @param {{Math: object, Date: Function, performance: object, crypto?: object}} ortam (tarayicida globalThis)
 * @param {number} seed
 * @param {number} fps
 */
export function tuzakKur(ortam, seed, fps) {
  const durum = { kare: 0 };
  const saat = () => kareSaati(durum.kare, fps);
  ortam.Math.random = akis(seed, '__host');
  ortam.Date = kareTarihi(ortam.Date, () => EPOK + saat());
  ortam.performance.now = saat;
  if (ortam.crypto) kriptoTuzagi(ortam.crypto, akis(seed, '__kripto'));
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

/** En buyuk doku kenari (px); super ornekleme bunu asmaz. */
export const MAKS_DOKU = 8192;

/**
 * Super ornekleme olcegi: sahne gecisi 2x cozunurlukte cizilir, ton eslemeden sonra 2x2 kutu suzgeciyle 1x'e
 * indirilir. Uzun kenarin iki kati MAKS_DOKU'yu asarsa 1x.
 * @param {number} w @param {number} h
 */
export function ssaaOlcegi(w, h) {
  return Math.max(w, h) * 2 <= MAKS_DOKU ? 2 : 1;
}
