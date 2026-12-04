// Atmosferlerin ortak yapi taslari: ayar cozumu, gok kubbesi, sis, zemin, zaman uniform'u.
import { arkaPlanIsaretle } from '../host/bindirme.js';

export { arkaPlanIsaretle };

// Gok ve sis rengi ortamin fiziksel rengidir (gok, su, toz) ve isik rengiyle carpilir; sahneye ton/grade basilmaz.

const sinirla = (x, a, b) => Math.min(b, Math.max(a, x));

/** Ruzgar bileseni siniri (m/s). Katalog ve scripts/_kod_tarif.py _SINIR ile ayni (test_kod_sozlesme). */
export const RUZGAR_SINIR = Object.freeze([-5, 5]);

/**
 * @param {object} [ayar] {yogunluk, ruzgar, merkez, isik_rengi}
 * @param {{yogunluk:number, ruzgar:number[]}} varsayilan
 */
export function ayarCoz(ayar = {}, varsayilan = { yogunluk: 0.5, ruzgar: [0, 0, 0] }) {
  const r = Array.isArray(ayar.ruzgar) && ayar.ruzgar.length === 3 ? ayar.ruzgar.map(Number) : varsayilan.ruzgar;
  return {
    yogunluk: sinirla(Number(ayar.yogunluk ?? varsayilan.yogunluk), 0, 1),
    ruzgar: r.map((v) => sinirla(v, RUZGAR_SINIR[0], RUZGAR_SINIR[1])),
    merkez: Array.isArray(ayar.merkez) ? ayar.merkez.map(Number) : [0, 0, 0],
    isik_rengi: ayar.isik_rengi ?? '#ffffff',
  };
}

/** Ortam rengini isik rengiyle carpar (yeni Color). */
export function isikla(THREE, hex, isikRengi) {
  return new THREE.Color(hex).multiply(new THREE.Color(isikRengi));
}

/**
 * Uc renkli gok kubbesi (ust, ufuk, alt). Sisten etkilenmez. Gok renkleri `scene.userData.ffGok`'a yazilir: isik
 * parcasi ortam haritasini (yansima), dolguyu ve yarim kureyi bu goge gore kurar.
 */
export function gokKur(ctx, { ust, ufuk, alt, yaricap = 1500, isikRengi = '#ffffff' }) {
  const { THREE, TSL } = ctx;
  const dizi = (hex) => { const c = isikla(THREE, hex, isikRengi); return [c.r, c.g, c.b]; };
  ctx.scene.userData.ffGok = Object.freeze({ ust: dizi(ust), ufuk: dizi(ufuk), alt: dizi(alt) });
  const { positionLocal, normalize, mix, smoothstep, color, max } = TSL;
  const geo = new THREE.SphereGeometry(yaricap, 48, 24);
  const mat = new THREE.MeshBasicNodeMaterial({ side: THREE.BackSide, depthWrite: false });
  const y = normalize(positionLocal).y;
  const cU = color(isikla(THREE, ust, isikRengi)), cH = color(isikla(THREE, ufuk, isikRengi));
  const cA = color(isikla(THREE, alt, isikRengi));
  const yukari = mix(cH, cU, smoothstep(0.0, 0.55, max(y, 0)));
  mat.colorNode = mix(cA, yukari, smoothstep(-0.12, 0.02, y));
  mat.fog = false;
  const mesh = new THREE.Mesh(geo, mat);
  mesh.name = 'ff-gok';
  mesh.renderOrder = -10;
  mesh.frustumCulled = false;
  return arkaPlanIsaretle(mesh);
}

/** Ustel sis; yogunluk m^-1. */
export function sisKur(ctx, renk, yogunluk) {
  const { THREE, scene } = ctx;
  scene.fog = new THREE.FogExp2(renk, yogunluk);
  return scene.fog;
}

/** Duz zemin (y yuksekliginde). */
export function zeminKur(ctx, { renk = 0x777777, boyut = 200, puruz = 0.9, metal = 0, y = 0, segment = 1 } = {}) {
  const { THREE } = ctx;
  const geo = new THREE.PlaneGeometry(boyut, boyut, segment, segment);
  geo.rotateX(-Math.PI / 2);
  const mat = new THREE.MeshStandardNodeMaterial({ color: renk, roughness: puruz, metalness: metal });
  const mesh = new THREE.Mesh(geo, mat);
  mesh.position.y = y;
  mesh.receiveShadow = true;
  mesh.name = 'ff-zemin';
  return arkaPlanIsaretle(mesh);
}

/** Kare zamanini malzemelere tasiyan uniform; guncelle(t) icinde `.value = t`. */
export function zamanUniform(ctx) {
  return ctx.TSL.uniform(0);
}

/** Grup + parcalar: tek guncelle. */
export function topla(ctx, ad, parcalar, ek = {}) {
  const grup = new ctx.THREE.Group();
  grup.name = `ff-atmosfer-${ad}`;
  for (const p of parcalar) if (p?.nesne) grup.add(p.nesne);
  return {
    nesne: grup,
    guncelle(t) { for (const p of parcalar) p?.guncelle?.(t); },
    ...ek,
  };
}
