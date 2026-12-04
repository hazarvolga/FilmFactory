// Post zinciri (Dal F: TSL). ctx.post.bloom / dof / kontur yalniz optik ve cizgi efektleridir; renk dugumu yok.
// Ton esleme ve renk uzayi host'ta (renderOutput, NeutralToneMapping). Zincir modul init'inden sonra bir kez kurulur.
import { bloom } from 'three/addons/tsl/display/BloomNode.js';
import { dof } from 'three/addons/tsl/display/DepthOfFieldNode.js';

export const BLOOM_VARSAYILAN = Object.freeze({ esik: 0.85, guc: 0.6, yaricap: 0.4 });
const COC_MM = 0.03; // 35 mm tam kare icin kabul edilen bulaniklik dairesi

const sinirla = (x, a, b) => Math.min(b, Math.max(a, x));

/**
 * Netlik derinligi (m): 2*N*c*s^2/f^2. three'nin DOF dugumundeki "focalLength" (odak duzleminden tam bulanikliga
 * uzaklik, dunya birimi) bu araligin iki katina esitlenir.
 * @param {{odak_m:number, f_stop:number, lens_mm:number}} a
 */
export function dofAraligi({ odak_m, f_stop, lens_mm }) {
  const s = Math.max(0.1, odak_m) * 1000;
  const f = Math.max(1, lens_mm);
  return (2 * f_stop * COC_MM * s * s) / (f * f) / 1000;
}

function bloomCoz(a = {}) {
  return {
    esik: sinirla(Number(a.esik ?? BLOOM_VARSAYILAN.esik), 0, 10),
    guc: sinirla(Number(a.guc ?? BLOOM_VARSAYILAN.guc), 0, 3),
    yaricap: sinirla(Number(a.yaricap ?? BLOOM_VARSAYILAN.yaricap), 0, 1),
  };
}

/**
 * Sonsuzdaki noktanin bulaniklik yaricapi, cikti pikseli: (f^2 / (N * s)) / 24 mm * H / 2.
 * three DOF dugumunde bokehScale yarim cozunurluklu dokuda birim disk yaricapidir.
 */
export function bulaniklikYaricapPx({ odak_m, f_stop, lens_mm }, yukseklikPx) {
  const s = Math.max(0.1, odak_m) * 1000;
  return ((lens_mm * lens_mm) / (f_stop * Math.max(s - lens_mm, 1))) / 24 * yukseklikPx / 2;
}

function dofKontrol(TSL, a, olcek) {
  const lens = sinirla(Number(a.lens_mm ?? 50), 12, 200);
  const fstop = sinirla(Number(a.f_stop ?? 2.8), 1.2, 22);
  const odak = TSL.uniform(Math.max(0.1, Number(a.odak_m ?? 4)));
  const aralik = TSL.uniform(2 * dofAraligi({ odak_m: odak.value, f_stop: fstop, lens_mm: lens }));
  const yaricap = (m) => bulaniklikYaricapPx({ odak_m: m, f_stop: fstop, lens_mm: lens }, olcek.yukseklik) * olcek.ssaa / 2;
  const bokeh = TSL.uniform(sinirla(yaricap(odak.value), 0.5, 24));
  return {
    odak, aralik, bokeh,
    /** Odak mesafesini (m) degistirir; rack focus icin her karede t'den hesaplanip cagrilir. */
    odakAyarla(m) {
      odak.value = Math.max(0.1, m);
      aralik.value = 2 * dofAraligi({ odak_m: odak.value, f_stop: fstop, lens_mm: lens });
      bokeh.value = sinirla(yaricap(odak.value), 0.5, 24);
    },
  };
}

/**
 * @param {{THREE:object, TSL:object, renderer:object, scene:object, camera:object}} o
 * @returns {{api:object, cikti:()=>object, guncelle:(t:number)=>void}}
 */
export function zincirKur({ TSL, renderer, scene, camera }) {
  const olcek = { yukseklik: renderer?.domElement?.height ? renderer.domElement.height / renderer.getPixelRatio() : 1080,
    ssaa: renderer?.getPixelRatio ? renderer.getPixelRatio() : 1 };
  let bloomAyar = null, dofAyar = null, konturAyar = null, kuruldu = null;
  const api = Object.freeze({
    bloom(a) { bloomAyar = bloomCoz(a); },
    dof(a = {}) {
      dofAyar = dofKontrol(TSL, a, olcek);
      const k = dofAyar;
      return Object.freeze({ odak: (m) => k.odakAyarla(m) });
    },
    kontur(a = {}) { konturAyar = { kalinlik_px: sinirla(Number(a.kalinlik_px ?? 1.5), 0.5, 6), esik: Number(a.esik ?? 0.5) }; },
  });
  function cikti() {
    if (kuruldu) return kuruldu;
    const gecis = TSL.pass(scene, camera);
    let renk = gecis.getTextureNode('output');
    if (dofAyar) renk = dof(renk, gecis.getViewZNode(), dofAyar.odak, dofAyar.aralik, dofAyar.bokeh);
    if (bloomAyar) renk = renk.add(bloom(renk, bloomAyar.guc, bloomAyar.yaricap, bloomAyar.esik));
    kuruldu = konturAyar ? konturUygula(TSL, gecis, renk, konturAyar) : renk;
    return kuruldu;
  }
  return { api, cikti, guncelle() {} };
}

// Kontur Gorev 3.1'de (manga): su an zincir degismez.
function konturUygula(TSL, gecis, renk) {
  return renk;
}
