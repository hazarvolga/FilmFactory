// Gercek render dumani ortak yardimcisi. Yalniz FF_KOD_TESTS=1 iken kosar; tmp klasorde capture.mjs --verify ve
// --frames 0,mid,last. Kareler bos/siyah olmamali.
import assert from 'node:assert/strict';
import { renderEt, renderHazirMi, kareIstatistik } from '../araclar/render.mjs';
import { cfgYap, modulUrl } from '../araclar/html_kur.mjs';

export const RENDER_ACIK = process.env.FF_KOD_TESTS === '1';

export function dumanAtla() {
  if (!RENDER_ACIK) return 'FF_KOD_TESTS=1 degil';
  if (!renderHazirMi()) return 'capture.mjs ya da ffmpeg yok';
  return false;
}

/**
 * @param {object} ek cfg alanlari (mod, tarif ya da modul_url)
 * @param {{frames?:number, minStd?:number}} [s]
 */
export function duman(ek, { frames = 24, minStd = 4 } = {}) {
  const r = renderEt(cfgYap({ frames, ...ek }), { verify: true, kareler: '0,mid,last' });
  assert.equal(r.verify.kod, 0, r.verify.cikti);
  assert.match(r.verify.cikti, /deterministic: yes/);
  assert.equal(r.kareler.length, 3, r.kareCikti.cikti);
  for (const k of r.kareler) {
    const { ort, std } = kareIstatistik(k);
    assert.ok(ort > 3, `${k} siyah (ort ${ort.toFixed(1)})`);
    assert.ok(std > minStd, `${k} bos/duz (std ${std.toFixed(1)})`);
  }
  return r;
}

export const tarifDumani = (tarif, s) => duman({ mod: 'tarif', tarif }, s);
export const modulDumani = (yol, s) => duman({ mod: 'serbest', modul_url: modulUrl(yol) }, s);
