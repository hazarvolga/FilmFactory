// Test ve olcum icin host HTML kurucu. Kural Python `_kod_runtime.host_html` ile aynidir: S2 yer tutuculari
// doldurulur, JSON icindeki "<" \u003c olarak kacirilir. Yalniz Node'da (araclar/ ve test/) kullanilir.
import { readFileSync, existsSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

export const RUNTIME_KOK = resolve(dirname(fileURLToPath(import.meta.url)), '..');

/** Ust klasorlere cikarak node_modules/three'yi bulur (worktree icinde de calisir). */
export function threeKokBul(baslangic = RUNTIME_KOK) {
  let d = baslangic;
  for (;;) {
    const aday = join(d, 'node_modules', 'three');
    if (existsSync(join(aday, 'build', 'three.webgpu.js'))) return aday;
    const ust = dirname(d);
    if (ust === d) throw new Error('node_modules/three bulunamadi');
    d = ust;
  }
}

const url = (yol, klasor = false) => pathToFileURL(yol).href + (klasor ? '/' : '');

/** capture kipinde file:// importmap; assetKok verilirse onek. */
export function importmap(assetKok = null) {
  if (assetKok) {
    return { imports: {
      three: `${assetKok}three/build/three.webgpu.js`,
      'three/webgpu': `${assetKok}three/build/three.webgpu.js`,
      'three/tsl': `${assetKok}three/build/three.tsl.js`,
      'three/addons/': `${assetKok}three/examples/jsm/`,
      'ff/': `${assetKok}ff/`,
    } };
  }
  const three = threeKokBul();
  return { imports: {
    three: url(join(three, 'build', 'three.webgpu.js')),
    'three/webgpu': url(join(three, 'build', 'three.webgpu.js')),
    'three/tsl': url(join(three, 'build', 'three.tsl.js')),
    'three/addons/': url(join(three, 'examples', 'jsm'), true),
    'ff/': url(RUNTIME_KOK, true),
  } };
}

const kacir = (nesne) => JSON.stringify(nesne).replace(/</g, '\\u003c');

/**
 * @param {object} cfg S2 cfg
 * @param {{assetKok?:string|null, csp?:string}} [secenek]
 * @returns {string}
 */
export function hostHtml(cfg, { assetKok = null, csp = '' } = {}) {
  const sablon = readFileSync(join(RUNTIME_KOK, 'host', 'sahne.html'), 'utf8');
  const html = sablon
    .replace('__FF_CSP__', csp)
    .replace('__FF_IMPORTMAP__', kacir(importmap(assetKok)))
    .replace('__FF_CFG__', kacir(cfg));
  if (html.includes('__FF_')) throw new Error('yer tutucu kaldi');
  return html;
}

/** Varsayilan alanlarla cfg; `ek` ustune yazar. */
export function cfgYap(ek = {}) {
  return {
    surum: 1, mod: 'tarif', width: 640, height: 360, fps: 24, frames: 48, seed: 42,
    renderer: 'webgpu-forcewebgl', overlay: false, onizleme: false, modul_url: null, tarif: null, set: null,
    kamera: null, zaman: { baslangic_s: 0 }, look: {}, varliklar: [], bake_url: null, ...ek,
  };
}

/** Modul dosyasi icin file:// URL. */
export function modulUrl(yol) {
  return url(resolve(yol));
}
