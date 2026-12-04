// Sahne modulune verilen ctx (S1). Saf kurulum: three ve parca kutuphanesi host'tan `ekler` ile gelir,
// boylece bu dosya Node testlerinde tarayicisiz yuklenebilir.
import { akis } from './prng.js';
import { gurultuKur } from './gurultu.js';

const ISIK_ALANLARI = ['isik', 'anahtar_derece', 'anahtar_guc', 'dolgu_orani', 'arka_isik', 'isik_rengi',
  'ortam', 'gun_saati', 'kontrast_isik'];

/** Look DNA'dan yalniz isik alanlarini birakir (renk/grade alanlari sahneye gecmez, LOOK=0). */
export function lookIsikAlanlari(look) {
  const sonuc = {};
  for (const ad of ISIK_ALANLARI) if (look && look[ad] !== undefined) sonuc[ad] = look[ad];
  return Object.freeze(sonuc);
}

function varlikYok() {
  return { glb: (id) => Promise.reject(new Error(`kayitli GLB yok: ${id}`)) };
}

/**
 * @param {object} cfg cfgDogrula'dan gecmis cfg
 * @param {object} renderer @param {object} scene @param {object} camera
 * @param {{THREE?:object, TSL?:object, post?:object, varlik?:object, bake?:ArrayBuffer|null,
 *   kamera?:object|null, parcaKur?:(ctx:object)=>object}} [ekler]
 * @returns {Promise<object>} donmus ctx
 */
export async function ctxKur(cfg, renderer, scene, camera, ekler = {}) {
  const taslak = {
    THREE: ekler.THREE ?? null,
    TSL: ekler.TSL ?? null,
    renderer, scene, camera,
    width: cfg.width, height: cfg.height, fps: cfg.fps, frames: cfg.frames,
    sure: cfg.frames / cfg.fps,
    seed: cfg.seed,
    rand: akis(cfg.seed, '__modul'),
    prng: (ad) => akis(cfg.seed, String(ad)),
    gurultu: gurultuKur(cfg.seed),
    post: ekler.post ?? { bloom() {}, dof() { return { odak() {} }; }, kontur() {} },
    kamera: ekler.kamera ?? null,
    varlik: ekler.varlik ?? varlikYok(),
    bake: ekler.bake ?? null,
    look: lookIsikAlanlari(cfg.look),
    set: cfg.set ? Object.freeze({ ...cfg.set }) : null,
    kameraHost: Boolean(cfg.kamera) && cfg.mod === 'serbest',
    // Bindirme kipi: fon cizilmez (host gizler); modul kendi gok/zeminini bu bayrakla atlayabilir.
    overlay: Boolean(cfg.overlay),
    parca: {},
  };
  const parca = ekler.parcaKur ? ekler.parcaKur(taslak) : {};
  return Object.freeze({ ...taslak, parca: Object.freeze(parca) });
}
