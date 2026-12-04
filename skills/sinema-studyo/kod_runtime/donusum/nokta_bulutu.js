// Nokta bulutu: hedef yuzeyinden init'te tohumlu N nokta, toplamali parlak diskler. Noktalar sira + rastgele esikle
// [baslangic, bitis] araliginda belirir; normal boyunca kucuk, t'ye bagli titresim. Boyut dagilimi carpik: cogu ince
// toz, azi iri kivilcim. Parlaklik kenarda (yuzey normali bakisa dik) yogunlasir; siluet cizgisi okunur. Noktalarin
// kucuk bir kismi yuzeyden kopup yukari suzulur (analitik, t'den). Hedef mesh varsayilan gizlenir.
// Not: iskeletli GLB icin noktalar baglama pozundan orneklenir (deri agirligiyla tasima ertelendi).
import { aralik, egri } from '../cekirdek/zaman.js';
import { ayarCoz, meshler, sinirKutusu, siraKur, yuzeyOrnekle } from './ortak.js';

export const VARSAYILAN = { baslangic_s: 0, bitis_s: 2, parca_sayisi: 20000, yon: 'yukari', titresim: 0.012,
  mesh_gizle: true, renk: [1.4, 1.6, 1.8], boyut: 0.006, kopan_orani: 0.035 };
const KOPMA_YUKSEKLIK = 0.45; // ozne boyuna oranla
const KOPMA_HIZ = 0.16; // devir/sn
const KENAR_US = 2.2;

/** Saf durum: genel ilerleme. */
export function durum(ayar, t) {
  const a = ayarCoz(ayar, VARSAYILAN);
  return { p: aralik(t, a.baslangic_s, a.bitis_s) };
}

/** Saf gorunurluk: i. noktanin 0..1 belirme miktari. */
export function belirme(esikler, p, cikti) {
  const o = cikti ?? new Float32Array(esikler.length);
  for (let i = 0; i < esikler.length; i++) o[i] = egri.cikis(aralik(p, esikler[i] * 0.8, esikler[i] * 0.8 + 0.2));
  return o;
}

/** Saf boyut carpani: u in [0,1) -> cogu kucuk (0.6..), azi iri kivilcim (~2.8). */
export function boyutCarpani(u) {
  return 0.6 + u * u * u + (u > 0.985 ? 1.2 : 0);
}

/** Saf kenar parlakligi: n.v (birim) -> 0.55 (yuze dik bakis) .. 2.45 (siluet). */
export function kenarParlakligi(nv) {
  const rim = 1 - Math.min(1, Math.abs(nv));
  return 0.55 + 1.9 * Math.pow(rim, KENAR_US);
}

/**
 * Saf kopan nokta durumu: yukseklik orani h (0..1) ve gorunurluk g. Devirli: her nokta kendi fazinda yuzeyden kalkar,
 * KOPMA_YUKSEKLIK'e suzulur ve sonerek yeniden baslar.
 */
export function kopma(faz, t) {
  const d = (((t * KOPMA_HIZ + faz) % 1) + 1) % 1;
  return { h: d, g: Math.sin(Math.PI * d) * (1 - d * 0.5) };
}

function cizimKur(ctx, n, ornek, s) {
  const { THREE, TSL } = ctx;
  const quad = new THREE.PlaneGeometry(1, 1);
  const geo = new THREE.InstancedBufferGeometry();
  geo.index = quad.index;
  geo.setAttribute('position', quad.attributes.position);
  geo.setAttribute('uv', quad.attributes.uv);
  const dinamik = (dizi, k) => {
    const a = new THREE.InstancedBufferAttribute(dizi, k);
    a.setUsage(THREE.DynamicDrawUsage);
    return a;
  };
  const merkez = dinamik(new Float32Array(n * 3), 3);
  const boyut = dinamik(new Float32Array(n), 1);
  geo.setAttribute('merkez', merkez);
  geo.setAttribute('boyut', boyut);
  geo.setAttribute('yonu', new THREE.InstancedBufferAttribute(ornek.normal, 3));
  geo.setAttribute('faz', new THREE.InstancedBufferAttribute(s.faz, 1));
  geo.instanceCount = n;
  geo.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e5);
  const { attribute, positionGeometry, cameraWorldMatrix, cameraPosition, uv, length, smoothstep, float, color, abs, dot,
    normalize, pow, sin, uniform, min } = TSL;
  const tU = uniform(0);
  const m = attribute('merkez', 'vec3'), boy = attribute('boyut', 'float'), yon = attribute('yonu', 'vec3');
  const faz = attribute('faz', 'float');
  const rim = float(1).sub(min(abs(dot(normalize(yon), normalize(cameraPosition.sub(m)))), 1));
  const kenar = pow(rim, KENAR_US);
  const b = boy.mul(kenar.mul(0.5).add(0.85));
  const sag = cameraWorldMatrix[0].xyz, ust = cameraWorldMatrix[1].xyz;
  const mat = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending });
  mat.positionNode = m.add(sag.mul(positionGeometry.x.mul(b))).add(ust.mul(positionGeometry.y.mul(b)));
  const disk = float(1).sub(smoothstep(0.12, 0.5, length(uv().sub(0.5))));
  const parilti = sin(tU.mul(6.3).add(faz.mul(7.0))).mul(0.18).add(0.82);
  mat.colorNode = color(s.renk).mul(kenar.mul(1.9).add(0.55)).mul(parilti);
  mat.opacityNode = disk.mul(0.9);
  mat.fog = false;
  const mesh = new THREE.Mesh(geo, mat);
  mesh.frustumCulled = false;
  mesh.name = 'ff-nokta-bulutu';
  return { mesh, tU, merkez, boyut };
}

/** @param {object} ctx @param {object} hedef @param {object} [hamAyar] */
export function kur(ctx, hedef, hamAyar) {
  const a = ayarCoz(hamAyar, VARSAYILAN);
  const { THREE } = ctx;
  const kutu = sinirKutusu(ctx, hedef);
  const ornek = yuzeyOrnekle(ctx, hedef, a.parca_sayisi, 'nokta_bulutu');
  const n = ornek.sayi;
  const siraF = siraKur(kutu, a.yon === 'yukari' ? 'yukari' : a.yon);
  const r = ctx.prng('donusum:nokta_bulutu:esik');
  const esik = new Float32Array(n), faz = new Float32Array(n), kopan = new Uint8Array(n);
  for (let i = 0; i < n; i++) {
    const x = ornek.konum[i * 3], y = ornek.konum[i * 3 + 1], z = ornek.konum[i * 3 + 2];
    esik[i] = Math.min(1, siraF(x, y, z) * 0.75 + r() * 0.25);
    faz[i] = r() * 100;
  }
  const rk = ctx.prng('donusum:nokta_bulutu:kopan');
  for (let i = 0; i < n; i++) kopan[i] = rk() < a.kopan_orani ? 1 : 0;
  const olcek = Math.max(...kutu.boyut);
  const rb = ctx.prng('donusum:nokta_bulutu:boyut');
  const taban = new Float32Array(n);
  for (let i = 0; i < n; i++) taban[i] = a.boyut * olcek * boyutCarpani(rb()) * (kopan[i] ? 0.8 : 1);
  const cizim = cizimKur(ctx, n, ornek, { faz, renk: new THREE.Color(...a.renk) });
  if (a.mesh_gizle) for (const m of meshler(hedef)) m.visible = false;
  const konum = new Float32Array(n * 3), gor = new Float32Array(n);
  const tit = a.titresim * olcek, yuk = KOPMA_YUKSEKLIK * olcek;
  return {
    nesne: cizim.mesh,
    ornek,
    durum: (t) => durum(a, t),
    guncelle(t) {
      const { p } = durum(a, t);
      belirme(esik, p, gor);
      const bk = cizim.boyut.array;
      for (let i = 0; i < n; i++) {
        const s = Math.sin(t * 3.1 + faz[i]) * tit;
        let ox = ornek.normal[i * 3] * s, oy = ornek.normal[i * 3 + 1] * s, oz = ornek.normal[i * 3 + 2] * s;
        let g = gor[i];
        if (kopan[i]) {
          const k = kopma(faz[i] * 0.37, t);
          ox += Math.sin(faz[i] + k.h * 5) * 0.06 * yuk * k.h;
          oz += Math.cos(faz[i] * 1.7 + k.h * 4) * 0.06 * yuk * k.h;
          oy += k.h * yuk;
          g *= k.g;
        }
        konum[i * 3] = ornek.konum[i * 3] + ox;
        konum[i * 3 + 1] = ornek.konum[i * 3 + 1] + oy;
        konum[i * 3 + 2] = ornek.konum[i * 3 + 2] + oz;
        bk[i] = taban[i] * g;
      }
      cizim.merkez.array.set(konum);
      cizim.merkez.needsUpdate = true;
      cizim.boyut.needsUpdate = true;
      cizim.tU.value = t;
    },
  };
}
