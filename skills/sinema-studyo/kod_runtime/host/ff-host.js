// FilmFactory sahne host'u (S2, S3). capture.mjs sozlesmesi: window.READY ve window.captureFrame(i, mime, quality).
// Faz 0 karari (Dal F): WebGPURenderer({forceWebGL:true}); goruntu yalniz RenderTarget + readRenderTargetPixelsAsync
// yoluyla okunur, kanvastan drawImage kopyasi yasak (bayat kare verir). Ton esleme host'ta NeutralToneMapping.
import * as THREE from 'three/webgpu';
import * as TSL from 'three/tsl';
import { cfgDogrula, tuzakKur, kareZamani, satirlariCevir, bakeKipiMi, bakeVeriUrl, ssaaOlcegi } from './cfg.js';
import { ctxKur } from '../cekirdek/ctx.js';
import { yerelOku, varlikKur } from './varlik.js';
import { zincirKur } from '../post/post.js';
import { parcaKur, kameraYoluKur } from './parcalar.js';
import { arkaPlaniGizle, bindirmeCikti, toplamaliAlfasiz } from './bindirme.js';
import { korumaKur, korumaKokleri } from './koruma.js';
import { kareKuyrugu } from './onizleme.js';

function hataMetni(arglar) {
  return arglar.map((a) => (a instanceof Error ? `${a.name}: ${a.message}` : String(a))).join(' ');
}

function hataTuzagi(hatalar, bildir) {
  const asil = console.error.bind(console);
  console.error = (...arglar) => {
    const m = hataMetni(arglar);
    hatalar.push(m);
    bildir('error', m);
    asil(...arglar);
  };
  addEventListener('error', (e) => { const m = `page error: ${e.message}`; hatalar.push(m); bildir('error', m); });
  addEventListener('unhandledrejection', (e) => {
    const m = `unhandled rejection: ${hataMetni([e.reason])}`;
    hatalar.push(m); bildir('error', m);
  });
}

function rendererKur(cfg) {
  // TSL parcalari klasik WebGLRenderer'da calismaz; "webgl" secenegi WebGL arka uclu WebGPURenderer'a esittir.
  const forceWebGL = cfg.renderer !== 'webgpu';
  const r = new THREE.WebGPURenderer({ antialias: false, alpha: true, forceWebGL });
  r.setPixelRatio(ssaaOlcegi(cfg.width, cfg.height));
  r.setSize(cfg.width, cfg.height, false);
  r.toneMapping = THREE.NeutralToneMapping;
  r.toneMappingExposure = 1;
  r.outputColorSpace = THREE.SRGBColorSpace;
  r.shadowMap.enabled = true;
  // r187 WebGPURenderer PCFSoftShadowMap'i kaldirdi ve uyariyla PCFShadowMap'e ceviriyordu; sonuc ayni, uyari yok.
  r.shadowMap.type = THREE.PCFShadowMap;
  r.setClearColor(0x000000, cfg.overlay ? 0 : 1);
  return r;
}

async function sahneYukle(cfg, ctx) {
  if (cfg.mod === 'serbest') {
    const modul = await import(cfg.modul_url);
    if (typeof modul.duration !== 'number') throw new Error('modul duration sayisi disa aktarmali');
    if (typeof modul.init !== 'function' || typeof modul.renderAt !== 'function') {
      throw new Error('modul init(ctx) ve renderAt(t) disa aktarmali');
    }
    await modul.init(ctx);
    return { renderAt: (t) => modul.renderAt(t), duration: modul.duration };
  }
  const { tarifKur } = await import('../tarif/calistir.js');
  return tarifKur(ctx, cfg.tarif);
}

// WebGL readPixels satirlari alttan uste verir; ilk gercek render testinde goruntu ters cikti (zemin ustte).
// WebGL arka ucunda satirlar ters cevrilir, WebGPU arka ucu ustten alta verir.
function oku2D(cfg, px, kanvas2d, ters) {
  const { width: W, height: H } = cfg;
  const kaynak = new Uint8ClampedArray(px.buffer, px.byteOffset, W * H * 4);
  const dizi = ters ? satirlariCevir(kaynak, W, H) : kaynak;
  kanvas2d.putImageData(new ImageData(dizi, W, H), 0, 0);
}


// Beyaz liste kokleri importmap'ten cozulur: ff/ ve three/ (examples/jsm'in iki ustu) hem capture hem onizlemede gecerli.
function kokAdresleri() {
  return { ff: import.meta.resolve('ff/'), three: new URL('../../', import.meta.resolve('three/addons/')).href };
}

/**
 * Host'u baslatir; window.READY ve window.captureFrame'i hemen tanimlar.
 * @param {object} hamCfg S2 cfg
 */
export function baslat(hamCfg) {
  const hatalar = [];
  window.__ffHatalar = hatalar;
  let port = null;
  const bildir = (seviye, mesaj) => { if (port) port.postMessage({ tur: 'konsol', seviye, mesaj }); };
  hataTuzagi(hatalar, bildir);

  let cfg;
  try { cfg = cfgDogrula(hamCfg); } catch (e) { cfg = null; window.READY = Promise.reject(e); }
  const durum = cfg ? tuzakKur(globalThis, cfg.seed, cfg.fps) : { kare: 0 };
  if (cfg) korumaKur(globalThis, korumaKokleri(kokAdresleri(), cfg), (m) => console.error(m));
  let gorulenHata = 0;
  let calisma = null;

  const kanvas = document.createElement('canvas');
  const k2d = cfg ? (kanvas.width = cfg.width, kanvas.height = cfg.height, kanvas.getContext('2d')) : null;

  const bakeKipi = Boolean(cfg) && bakeKipiMi(location.search);
  let bakeUrl = null;
  if (bakeKipi) {
    // sinema.py kod bake: tek kare bildirilir; captureFrame(0) modulun bake(ctx) verisini data URL olarak dondurur.
    window.READY = (async () => {
      bakeUrl = bakeVeriUrl(await bakeCalistir(cfg));
      return { frames: 1, fps: cfg.fps, width: cfg.width, height: cfg.height, renderer: 'ff-bake' };
    })();
  } else if (cfg) {
    window.READY = (async () => {
      calisma = await kur(cfg, durum);
      return { frames: cfg.frames, fps: cfg.fps, width: cfg.width, height: cfg.height, renderer: calisma.bilgi };
    })();
  }

  async function kareCiz(i) {
    const { sahne, zincir, renderer, rt, quad, kameraYolu, camera } = calisma;
    durum.kare = i;
    const t = kareZamani(i, cfg.fps, cfg.zaman.baslangic_s);
    await sahne.renderAt(t);
    if (cfg.overlay) bindirmeHazirla(calisma.scene);
    if (kameraYolu) kameraYolu.uygula(camera, i / cfg.fps, cfg.frames / cfg.fps);
    zincir.guncelle(t);
    renderer.setRenderTarget(rt);
    quad.render(renderer);
    renderer.setRenderTarget(null);
    const px = await renderer.readRenderTargetPixelsAsync(rt, 0, 0, cfg.width, cfg.height);
    oku2D(cfg, px, k2d, !renderer.backend?.isWebGPUBackend);
  }

  function hataDenetle() {
    if (hatalar.length > gorulenHata) {
      const yeni = hatalar.slice(gorulenHata);
      gorulenHata = hatalar.length;
      throw new Error(`FF konsol hatasi: ${yeni.join(' | ')}`);
    }
  }

  window.captureFrame = async (i, mime = 'image/png', quality = 0.95) => {
    await window.READY;
    if (bakeKipi) {
      if (i !== 0) throw new Error(`bake kipinde yalniz kare 0 var: ${i}`);
      hataDenetle();
      return bakeUrl;
    }
    if (!Number.isSafeInteger(i) || i < 0 || i >= cfg.frames) throw new Error(`kare disarida: ${i}`);
    hataDenetle();
    await kareCiz(i);
    hataDenetle();
    return kanvas.toDataURL(mime, quality);
  };

  onizlemeDinle(cfg, () => calisma, kareCiz, kanvas, (p) => { port = p; });
}

// Bindirme (cfg.overlay): fon parcalari gizlenir, toplamali malzemeler alfaya yazmaz. Her karede idempotent.
function bindirmeHazirla(scene) {
  arkaPlaniGizle(scene);
  toplamaliAlfasiz(scene, THREE);
}

async function temelKur(cfg) {
  const renderer = rendererKur(cfg);
  await renderer.init();
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(39.6, cfg.width / cfg.height, 0.05, 4000);
  camera.position.set(0, 1.5, 6);
  camera.lookAt(0, 0.8, 0);
  return { renderer, scene, camera, zincir: zincirKur({ THREE, TSL, renderer, scene, camera, overlay: cfg.overlay }) };
}

// Bake kipi: yalniz serbest modul; bake(ctx) init'ten once, ctx.bake bos iken bir kez cagrilir.
async function bakeCalistir(cfg) {
  if (cfg.mod !== 'serbest') throw new Error('bake yalniz serbest modulde calisir');
  const modul = await import(cfg.modul_url);
  if (typeof modul.bake !== 'function') throw new Error('modul bake(ctx) disa aktarmiyor');
  const { renderer, scene, camera, zincir } = await temelKur(cfg);
  const ctx = await ctxKur(cfg, renderer, scene, camera, {
    THREE, TSL, post: zincir.api, bake: null, varlik: varlikKur(THREE, cfg.varliklar), kamera: null, parcaKur,
  });
  const veri = await modul.bake(ctx);
  window.FF_BAKE = veri;
  return veri;
}

async function kur(cfg, durum) {
  const { renderer, scene, camera, zincir } = await temelKur(cfg);
  const bake = cfg.bake_url ? await yerelOku(cfg.bake_url) : null;
  const kameraYolu = cfg.mod === 'serbest' && cfg.kamera ? kameraYoluKur(cfg.kamera, cfg.seed, zincir.api) : null;
  const ctx = await ctxKur(cfg, renderer, scene, camera, {
    THREE, TSL, post: zincir.api, bake,
    varlik: varlikKur(THREE, cfg.varliklar),
    kamera: kameraYolu ? { uygula: (t) => kameraYolu.uygula(camera, t, cfg.frames / cfg.fps) } : null,
    parcaKur,
  });
  const sahne = await sahneYukle(cfg, ctx);
  if (cfg.overlay) bindirmeHazirla(scene);
  const rt = new THREE.RenderTarget(cfg.width, cfg.height, {
    type: THREE.UnsignedByteType, colorSpace: THREE.SRGBColorSpace, depthBuffer: false,
  });
  const quad = new THREE.QuadMesh(new THREE.NodeMaterial());
  quad.material.fragmentNode = ciktiDugumu(cfg, zincir.cikti());
  const backend = renderer.backend?.isWebGPUBackend ? 'webgpu' : 'webgl2';
  const calisma = { renderer, scene, camera, zincir, sahne, rt, quad, kameraYolu, bilgi: `three r${THREE.REVISION} ${backend} (${cfg.renderer})` };
  await isit(cfg, calisma, durum);
  return calisma;
}

// Ton esleme: renderOutput(x) parametresiz cagrilinca RT'ye cizerken ton eslemesi ve renk uzayi BOS gelir (renderer
// yalniz ekrana cizerken kendi toneMapping'ini kullanir); bu yuzden Neutral burada acikca verilir.
// Kenar yumusatma (SSAA): sahne 2x cizilir. Ton esleme 2x dokuda yapilir, sonra 1x RT'ye 2x2 kutu ortalamasiyla
// indirilir (piksel merkezi dort texel'in tam kosesine duser; dogrusal suzgec dordunu esit agirlikla ortalar).
// HDR'de ortalama alinsaydi parlak kenarlar (kar, metal parlamasi) yine basamakli kalirdi. Bindirmede renk
// alfayla on-carpilip ortalanir, sonra yeniden duz alfaya bolunur (kenarda koyu hale olusmaz).
function ciktiDugumu(cfg, cikti) {
  const { rtt, renderOutput, vec4, max, float, min } = TSL;
  const tonla = (c) => renderOutput(c, THREE.NeutralToneMapping, THREE.LinearSRGBColorSpace);
  // Bindirme: sahne gecisi on-carpilmis dogrusal renk verir. Ton esleme on-carpilmis renge (siyah fon uzerindeki
  // gorunume) uygulanir, alfa bindirme kuralindan (bindirmeCikti) gelir; ortalamadan sonra duz alfaya bolunur.
  // Duz renge ton esleme uygulamak dusuk alfali piksellerde Neutral'in karanlik ucu yuzunden koyu hale yapiyordu.
  const kaynak = cfg.overlay
    ? vec4(tonla(vec4(cikti.rgb, 1)).rgb, bindirmeCikti(TSL, cikti).a)
    : tonla(cikti);
  const ort = rtt(kaynak, null, null, { type: THREE.HalfFloatType });
  ort.renderTarget.texture.minFilter = THREE.LinearFilter;
  ort.renderTarget.texture.magFilter = THREE.LinearFilter;
  const ornek = ort.sample(TSL.screenUV);
  // sRGB kodlamasini RT'nin kendisi (SRGB8_ALPHA8) yazarken yapar; burada yalniz dogrusal deger dondurulur.
  return cfg.overlay ? vec4(min(ornek.rgb.div(max(ornek.a, float(1e-4))), 1), ornek.a) : ornek;
}

// Ilk karelerden once butun boru hatlarini derler; derlenmemis nesne kareye eksik girmesin.
// Isinma da kare saatini ilerletir: renderAt(t) icinde Date/performance.now t ile ayni kareyi gostermeli.
async function isit(cfg, c, durum) {
  await c.renderer.compileAsync(c.scene, c.camera);
  const orta = Math.floor(cfg.frames / 2);
  for (const i of [0, orta, cfg.frames - 1]) {
    durum.kare = i;
    const t = kareZamani(i, cfg.fps, cfg.zaman.baslangic_s);
    await c.sahne.renderAt(t);
    if (cfg.overlay) bindirmeHazirla(c.scene);
    if (c.kameraYolu) c.kameraYolu.uygula(c.camera, i / cfg.fps, cfg.frames / cfg.fps);
    c.zincir.guncelle(t);
    c.renderer.setRenderTarget(c.rt);
    c.quad.render(c.renderer);
    c.renderer.setRenderTarget(null);
    await c.renderer.readRenderTargetPixelsAsync(c.rt, 0, 0, 1, 1);
  }
  durum.kare = 0;
}

// S3: ebeveyn {tur:'ff-baglan', surum:1} ile port verir. Oynatma host rAF'iyla kare indeksini ilerletir.
function onizlemeDinle(cfg, calismaAl, kareCiz, kanvas, portAyarla) {
  if (!cfg || !cfg.onizleme) return;
  kanvas.style.width = '100%';
  document.body.appendChild(kanvas);
  let oynuyor = false, kare = 0;
  addEventListener('message', (e) => {
    if (!e.data || e.data.tur !== 'ff-baglan' || e.data.surum !== 1 || !e.ports?.[0]) return;
    const port = e.ports[0];
    portAyarla(port);
    // S3: her kare istegi tam bir yanit alir; cizim surerken gelenler beklenir, en son istenen cizilir (H2).
    const kuyruk = kareKuyrugu(kareCiz, (m) => port.postMessage(m));
    const ciz = async (i) => {
      if (!(await kuyruk.iste(i))) oynuyor = false;
    };
    const dongu = async () => {
      if (!oynuyor) return;
      await ciz(kare);
      kare = (kare + 1) % cfg.frames;
      requestAnimationFrame(dongu);
    };
    port.onmessage = (m) => {
      const d = m.data || {};
      if (d.tur === 'kare' && Number.isSafeInteger(d.i)) { oynuyor = false; kare = d.i; ciz(d.i); }
      else if (d.tur === 'oynat') { if (!oynuyor) { oynuyor = true; requestAnimationFrame(dongu); } }
      else if (d.tur === 'durdur') oynuyor = false;
    };
    window.READY.then((bilgi) => {
      port.postMessage({ tur: 'hazir', ...bilgi });
      if (calismaAl()) ciz(0);
    }, (h) => port.postMessage({ tur: 'hata', mesaj: String(h?.message ?? h) }));
  });
}
