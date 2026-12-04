// Isik temeli: anahtar + dolgu + arka (kenar) isik, gok/zemin yarim kuresi ve prosedurel ortam haritasi (yansima).
// Isik tarifi rengi degil isigi tarif eder: renk sicakligi (K) ve isik_rengi yalniz isiklarin rengidir, goruntuye
// ton basilmaz (LOOK=0). Golge kamerasi dunya texel'ine oturur (hareketli kamerada golge titremesin).

const VARSAYILAN = Object.freeze({
  anahtar_derece: [35, 40], anahtar_guc: 1.0, dolgu_orani: 0.3, arka_isik: true, arka_guc: 0.9,
  hedef: [0, 0.8, 0], golge_alani: 8, golge_yumusaklik: 5, isik_rengi: '#ffffff', ortam_guc: 1.0, sicaklik_k: null,
});
const TABAN_GUC = 3.0;
const ARKA_YUKSEKLIK = 18;
const ORTAM_YOGUNLUK = 0.6;
// Studyo (atmosfersiz) varsayilan ortami: notr gri kubbe, koyu zemin (dogrusal).
const STUDYO_GOK = Object.freeze({ ust: [0.34, 0.34, 0.34], ufuk: [0.24, 0.24, 0.24], alt: [0.05, 0.05, 0.05] });

const sinirla = (x, a, b) => Math.min(b, Math.max(a, x));
const yumusakEsik = (a, b, x) => { const t = sinirla((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
const karistir = (a, b, p) => a.map((v, i) => v + (b[i] - v) * p);

/** Varsayilanlarla birlestirir; girdiyi degistirmez. Bos (null/undefined) alanlar varsayilandir. */
export function isikTarifi(ham = {}) {
  return { ...VARSAYILAN, ...Object.fromEntries(Object.entries(ham || {}).filter(([, v]) => v !== undefined && v !== null)) };
}

/**
 * [yatay, dikey] derece -> birim yon (isiga dogru). yatay 0 = kameranin onu (+z), pozitif saga (+x); dikey 0 = ufuk.
 * @param {[number, number]} derece
 * @returns {[number, number, number]}
 */
export function anahtarYonu([yatay, dikey]) {
  const a = (yatay * Math.PI) / 180, e = (dikey * Math.PI) / 180;
  return [Math.sin(a) * Math.cos(e), Math.sin(e), Math.cos(a) * Math.cos(e)];
}

/**
 * Siyah cisim renk sicakligi -> dogrusal RGB (en buyuk bilesen 1). Tanner Helland yaklasimi, 1000..40000 K.
 * Yalniz isik rengi olarak kullanilir.
 * @param {number} kelvin
 * @returns {[number, number, number]}
 */
export function kelvinRengi(kelvin) {
  const t = sinirla(Number(kelvin) || 6500, 1000, 40000) / 100;
  const r = t <= 66 ? 255 : 329.698727446 * (t - 60) ** -0.1332047592;
  const g = t <= 66 ? 99.4708025861 * Math.log(t) - 161.1195681661 : 288.1221695283 * (t - 60) ** -0.0755148492;
  const b = t >= 66 ? 255 : t <= 19 ? 0 : 138.5177312231 * Math.log(t - 10) - 305.0447927307;
  const dogrusal = [r, g, b].map((v) => (sinirla(v, 0, 255) / 255) ** 2.2);
  const en = Math.max(...dogrusal);
  return dogrusal.map((v) => v / en);
}

/**
 * Esitdortgen doku pikselinin dunya yonu; three equirectUV kurali: u = atan2(z, x)/2pi + 0.5, v = asin(y)/pi + 0.5.
 * Satir 0 asagi (v=0), son satir yukari bakar (DataTexture flipY yok).
 * @returns {[number, number, number]}
 */
export function pikselYonu(x, y, W, H) {
  const boylam = ((x + 0.5) / W - 0.5) * 2 * Math.PI;
  const enlem = ((y + 0.5) / H - 0.5) * Math.PI;
  return [Math.cos(boylam) * Math.cos(enlem), Math.sin(enlem), Math.sin(boylam) * Math.cos(enlem)];
}

function gokRengi(gok, y) {
  return y >= 0 ? karistir(gok.ufuk, gok.ust, yumusakEsik(0, 0.6, y)) : karistir(gok.ufuk, gok.alt, yumusakEsik(0, 0.2, -y));
}

// Yumusak kenarli dikdortgen isik paneli (acisal): merkez yonu etrafinda yatay/dikey yari genislik (radyan).
function panel(d, merkez, yariAz, yariEl, yumusak) {
  const az = Math.atan2(d[2], d[0]), el = Math.asin(sinirla(d[1], -1, 1));
  const maz = Math.atan2(merkez[2], merkez[0]), mel = Math.asin(sinirla(merkez[1], -1, 1));
  let dAz = az - maz;
  dAz -= Math.round(dAz / (2 * Math.PI)) * 2 * Math.PI;
  const x = Math.abs(dAz) * Math.cos(el), y = Math.abs(el - mel);
  return (1 - yumusakEsik(yariAz - yumusak, yariAz + yumusak, x)) * (1 - yumusakEsik(yariEl - yumusak, yariEl + yumusak, y));
}

/**
 * Prosedurel ortam haritasi pikselleri (dogrusal RGBA Float32). Dis dosya yok.
 * - gok verilmezse studyo: notr kubbe + anahtar yonunde buyuk yumusak kutu, tepe paneli, arkada dikey serit
 *   (metal ve cam yansiyacak bir sey gorur; RoomEnvironment fikri).
 * - gok verilirse dis mekan: atmosferin gok renkleri + anahtar yonunde gunes parlamasi.
 * @param {number} W @param {number} H
 * @param {{yon:number[], guc?:number, gok?:{ust:number[],ufuk:number[],alt:number[]}|null, renk?:number[]}} s
 * @returns {Float32Array}
 */
export function ortamPikselleri(W, H, { yon, guc = 1, gok = null, renk = [1, 1, 1] }) {
  const dis = Boolean(gok);
  const g = gok ?? STUDYO_GOK;
  const arka = [-yon[0], 0.3, -yon[2]];
  const veri = new Float32Array(W * H * 4);
  for (let y = 0; y < H; y++) {
    for (let x = 0; x < W; x++) {
      const d = pikselYonu(x, y, W, H);
      const taban = gokRengi(g, d[1]);
      const nokta = Math.max(0, d[0] * yon[0] + d[1] * yon[1] + d[2] * yon[2]);
      const isikPay = dis
        ? 6 * nokta ** 48 + 0.6 * nokta ** 6
        : 5 * panel(d, yon, 0.32, 0.22, 0.07) + 1.4 * yumusakEsik(1.15, 1.35, Math.asin(sinirla(d[1], -1, 1)))
          + 2.5 * panel(d, arka, 0.09, 0.45, 0.04);
      const i = (y * W + x) * 4;
      for (let c = 0; c < 3; c++) veri[i + c] = (taban[c] + isikPay * renk[c]) * guc;
      veri[i + 3] = 1;
    }
  }
  return veri;
}

function ortamDokusu(THREE, s) {
  const W = 256, H = 128;
  const doku = new THREE.DataTexture(ortamPikselleri(W, H, s), W, H, THREE.RGBAFormat, THREE.FloatType);
  doku.mapping = THREE.EquirectangularReflectionMapping;
  doku.colorSpace = THREE.LinearSRGBColorSpace;
  doku.magFilter = THREE.LinearFilter;
  doku.minFilter = THREE.LinearFilter;
  doku.needsUpdate = true;
  return doku;
}

function golgeOturt(isik, hedef, alan) {
  const harita = isik.shadow.mapSize.x || 2048;
  const texel = (2 * alan) / harita;
  const oturt = (v) => Math.round(v / texel) * texel;
  isik.target.position.set(oturt(hedef[0]), oturt(hedef[1]), oturt(hedef[2]));
  isik.target.updateMatrixWorld();
}

const renkDizisi = (c) => [c.r, c.g, c.b];
const normalRenk = (c) => { const en = Math.max(c[0], c[1], c[2], 1e-6); return c.map((v) => v / en); };

function yonluIsik(THREE, renk, guc, hedef, yon, uzak) {
  const l = new THREE.DirectionalLight(renk, guc);
  l.position.set(hedef[0] + yon[0] * uzak, hedef[1] + yon[1] * uzak, hedef[2] + yon[2] * uzak);
  l.target.position.set(...hedef);
  return l;
}

/**
 * @param {object} ctx
 * @param {object} [hamTarif] {anahtar_derece, anahtar_guc, dolgu_orani, arka_isik, arka_guc, hedef, golge_alani,
 *   golge_yumusaklik, isik_rengi, sicaklik_k, ortam_guc, gok}
 * @returns {{nesne:object, anahtar:object, dolgu:object, arka:object|null, yarimKure:object, guncelle:(t:number)=>void}}
 */
export function isikKur(ctx, hamTarif) {
  const { THREE, scene } = ctx;
  const t = isikTarifi(hamTarif);
  const gok = t.gok ?? scene.userData?.ffGok ?? null;
  const renk = new THREE.Color(t.isik_rengi);
  if (t.sicaklik_k) renk.multiply(new THREE.Color(...kelvinRengi(t.sicaklik_k)));
  const hedef = t.hedef;
  const grup = new THREE.Group();
  grup.name = 'ff-isik';
  const yon = anahtarYonu(t.anahtar_derece);
  const uzak = 20;
  const guc = TABAN_GUC * t.anahtar_guc;

  const anahtar = yonluIsik(THREE, renk, guc, hedef, yon, uzak);
  anahtar.castShadow = true;
  anahtar.shadow.mapSize.set(2048, 2048);
  anahtar.shadow.bias = -0.0004;
  anahtar.shadow.normalBias = 0.025;
  anahtar.shadow.radius = sinirla(Number(t.golge_yumusaklik), 1, 12);
  const a = t.golge_alani;
  Object.assign(anahtar.shadow.camera, { left: -a, right: a, top: a, bottom: -a, near: 0.5, far: uzak * 3 });
  grup.add(anahtar, anahtar.target);
  golgeOturt(anahtar, hedef, a);

  // Dolgu gokten gelir: rengi isik rengiyle gokun tepe rengi arasinda (gok yoksa isik rengi).
  const gokTepe = gok ? normalRenk(gok.ust) : renkDizisi(renk);
  const dolguRenk = new THREE.Color(...karistir(renkDizisi(renk), gokTepe, 0.5));
  const dyon = anahtarYonu([t.anahtar_derece[0] + 180 - 60, Math.max(10, t.anahtar_derece[1] * 0.5)]);
  const dolgu = yonluIsik(THREE, dolguRenk, guc * t.dolgu_orani, hedef, dyon, uzak);
  grup.add(dolgu, dolgu.target);

  // Arka isik: oznenin arkasindan (-z), alcak acidan, anahtar kadar guclu; siluette kenar parlamasi.
  let arka = null;
  if (t.arka_isik) {
    const ayon = anahtarYonu([t.anahtar_derece[0] + 160, ARKA_YUKSEKLIK]);
    if (ayon[2] > -0.3) ayon[2] = -Math.abs(ayon[2]) - 0.3;
    arka = yonluIsik(THREE, renk, guc * sinirla(Number(t.arka_guc), 0, 3), hedef, ayon, uzak);
    grup.add(arka, arka.target);
  }
  const ust = gok ? new THREE.Color(...normalRenk(gok.ust)) : renk.clone();
  const alt = gok ? new THREE.Color(...normalRenk(gok.alt)).multiplyScalar(0.25) : new THREE.Color(0x202020);
  const yarimKure = new THREE.HemisphereLight(ust, alt, 0.25 * t.anahtar_guc);
  grup.add(yarimKure);
  scene.add(grup);
  if (t.ortam_guc > 0) {
    scene.environment = ortamDokusu(THREE, { yon, guc: t.ortam_guc, gok, renk: renkDizisi(renk) });
    scene.environmentIntensity = ORTAM_YOGUNLUK;
  }
  return { nesne: grup, anahtar, dolgu, arka, yarimKure, guncelle() {} };
}
