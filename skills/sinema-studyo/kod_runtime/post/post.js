// Post zinciri (Dal F: TSL). ctx.post.bloom / dof / kontur yalniz optik ve cizgi efektleridir; renk dugumu yok.
// Ton esleme ve renk uzayi host'ta (renderOutput, NeutralToneMapping). Zincir modul init'inden sonra bir kez kurulur.
import { bloom } from 'three/addons/tsl/display/BloomNode.js';
import { dof } from 'three/addons/tsl/display/DepthOfFieldNode.js';
import { ao as gtao } from 'three/addons/tsl/display/GTAONode.js';

export const BLOOM_VARSAYILAN = Object.freeze({ esik: 0.85, guc: 0.6, yaricap: 0.4 });
/** Ortam ortusu (GTAO): temas golgesi ve kivrim karartmasi. Varsayilan acik; zamansal suzme kapali (belirlenimci). */
export const AO_VARSAYILAN = Object.freeze({ guc: 0.85, yaricap: 0.45 });
const AO_COZUNURLUK = 0.5;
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
 * AO ayari: undefined -> varsayilan, null ya da guc 0 -> kapali. guc 0..1, yaricap (m) 0.05..3.
 * @param {{guc?:number, yaricap?:number}|null|undefined} a
 */
export function aoCoz(a) {
  if (a === undefined) return AO_VARSAYILAN;
  if (a === null || Number(a.guc) === 0) return null;
  return Object.freeze({
    guc: sinirla(Number(a.guc ?? AO_VARSAYILAN.guc), 0, 1),
    yaricap: sinirla(Number(a.yaricap ?? AO_VARSAYILAN.yaricap), 0.05, 3),
  });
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
 * @returns {{api:object, cikti:()=>object, guncelle:(t:number)=>void, aoAyari:()=>object|null}}
 */
export function zincirKur({ TSL, renderer, scene, camera, overlay = false }) {
  const olcek = { yukseklik: renderer?.domElement?.height ? renderer.domElement.height / renderer.getPixelRatio() : 1080,
    ssaa: renderer?.getPixelRatio ? renderer.getPixelRatio() : 1 };
  const boyut = [renderer?.domElement?.width || 1920, renderer?.domElement?.height || 1080];
  let bloomAyar = null, dofAyar = null, konturAyar = null, aoAyar = AO_VARSAYILAN, kuruldu = null;
  const api = Object.freeze({
    bloom(a) { bloomAyar = a === null || a?.guc === 0 ? null : bloomCoz(a); },
    dof(a = {}) {
      dofAyar = dofKontrol(TSL, a, olcek);
      const k = dofAyar;
      return Object.freeze({ odak: (m) => k.odakAyarla(m) });
    },
    /** Ortam ortusu: varsayilan acik; ao() varsayilan, ao(null) ya da guc 0 kapatir. */
    ao(a) { aoAyar = aoCoz(a); },
    kontur(a = {}) { konturAyar = { kalinlik_px: sinirla(Number(a.kalinlik_px ?? 1.5), 0.5, 6), esik: Number(a.esik ?? 0.5) }; },
  });
  function cikti() {
    if (kuruldu) return kuruldu;
    const gecis = TSL.pass(scene, camera);
    if (konturAyar) gecis.setMRT(TSL.mrt({ output: TSL.output, normal: TSL.normalView }));
    const sahne = gecis.getTextureNode('output');
    let renk = aoAyar ? aoUygula(TSL, gecis, sahne, aoAyar, camera) : sahne;
    // DOF birlesimi alfayi 1 yazar: bindirmede sahne gecisinin alfasi geri konur (bulaniklik yalniz renkte).
    if (dofAyar) renk = dof(renk, gecis.getViewZNode(), dofAyar.odak, dofAyar.aralik, dofAyar.bokeh);
    if (dofAyar && overlay) renk = TSL.vec4(renk.rgb, sahne.a);
    // Bloom yalniz isiktir: renge eklenir, alfaya eklenmez (opak karede sonuc ayni, bindirmede alfa bozulmaz).
    if (bloomAyar) renk = TSL.vec4(renk.rgb.add(bloom(renk, bloomAyar.guc, bloomAyar.yaricap, bloomAyar.esik).rgb), renk.a);
    kuruldu = konturAyar ? konturUygula(TSL, gecis, renk, konturAyar, olcek, boyut) : renk;
    return kuruldu;
  }
  return { api, cikti, guncelle() {}, aoAyari: () => aoAyar };
}

// GTAO derinlikten (normal derinlikten turetilir, MRT gerekmez); yarim cozunurluk, 2x SSAA inisinde yumusar.
// Saydam parcaciklar derinlik yazmadigi icin ortuye girmez; fon (uzak derinlik) etkilenmez. Alfa korunur.
function aoUygula(TSL, gecis, sahne, a, camera) {
  const d = gtao(gecis.getTextureNode('depth'), null, camera);
  d.resolutionScale = AO_COZUNURLUK;
  d.radius.value = a.yaricap;
  d.useTemporalFiltering = false;
  const ortu = TSL.mix(TSL.float(1), d.getTextureNode().r, a.guc);
  return TSL.vec4(sahne.rgb.mul(ortu), sahne.a);
}

/** Kontur esikleri (saf): goreli derinlik farki ve normal farki icin smoothstep sinirlari. */
export function konturEsikleri(esik = 0.5) {
  const e = sinirla(Number(esik), 0.05, 1);
  return { derinlik: [e * 0.04, e * 0.12], normal: [0.2 + e * 0.1, 0.45 + e * 0.2] };
}

// Kontur (manga): derinlik ve gorus uzayi normali uzerinde 4 komsu farki; kenarda siyah murekkep cizgisi.
// Cizgi optik/cizim katmanidir, renk dugumu degildir (ton, doygunluk, LUT yok).
function konturUygula(TSL, gecis, renk, a, olcek, boyut) {
  const { vec2, vec4, float, max, min, abs, dot, length, smoothstep, mix, screenUV, perspectiveDepthToViewZ, cameraNear, cameraFar } = TSL;
  const normalT = gecis.getTextureNode('normal');
  const derinT = gecis.getTextureNode('depth');
  const k = a.kalinlik_px * olcek.ssaa;
  const px = vec2(k / boyut[0], k / boyut[1]);
  const z = (uv) => perspectiveDepthToViewZ(derinT.sample(uv).r, cameraNear, cameraFar).negate();
  const n = (uv) => normalT.sample(uv).xyz;
  const z0 = z(screenUV), n0 = n(screenUV);
  let dz = float(0), dn = float(0);
  for (const [x, y] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
    const uv = screenUV.add(vec2(x, y).mul(px));
    dz = max(dz, abs(z(uv).sub(z0)));
    const ni = n(uv);
    // Fon (normal yazilmamis, uzunluk 0) normal farkina girmez; fon/nesne siniri derinlikten gelir.
    dn = max(dn, float(1).sub(dot(ni, n0)).mul(min(length(ni), 1)).mul(min(length(n0), 1)));
  }
  const e = konturEsikleri(a.esik);
  const cizgi = max(smoothstep(e.derinlik[0], e.derinlik[1], dz.div(max(z0, 0.1))), smoothstep(e.normal[0], e.normal[1], dn));
  return mix(renk, vec4(0, 0, 0, 1), cizgi);
}
