// Gece okyanus: t ile ilerleyen Gerstner dalgalari (TSL konum + analitik normal), ay diski, yildizlar.
// `dalga(x, z, t)` ayni formulun JS esidir (test ve kamera yuksekligi icin).
import { ayarCoz, gokKur, sisKur, isikla, topla, zamanUniform, arkaPlanIsaretle } from './ortak.js';
import { kur as alan } from './parcacik_alani.js';

export const VARSAYILAN = { yogunluk: 0.5, ruzgar: [1.0, 0, 0.3] };
const G = 9.81;

/** Dalga takimi: yon (birim), dalga boyu, genlik, diklik, faz. */
export function dalgalar(ruzgar, yogunluk, rand) {
  const aci0 = Math.atan2(ruzgar[2], ruzgar[0] || 1e-6);
  const guc = 0.6 + 0.8 * yogunluk;
  return [[18, 0.34], [9, 0.18], [5.5, 0.09], [3.1, 0.05]].map(([boy, genlik], i) => {
    const aci = aci0 + (rand() - 0.5) * 1.1;
    return { dx: Math.cos(aci), dz: Math.sin(aci), k: (2 * Math.PI) / boy, a: genlik * guc, q: 0.55, faz: rand() * 6.283 + i };
  });
}

/** Gerstner yuksekligi ve yatay kaymasi (JS). */
export function dalga(takim, x, z, t) {
  let px = x, py = 0, pz = z;
  for (const w of takim) {
    const om = Math.sqrt(G * w.k);
    const th = w.k * (w.dx * x + w.dz * z) - om * t + w.faz;
    px += w.q * w.a * w.dx * Math.cos(th);
    py += w.a * Math.sin(th);
    pz += w.q * w.a * w.dz * Math.cos(th);
  }
  return [px, py, pz];
}

function okyanus(ctx, m, takim, zaman, isikRengi) {
  const { THREE, TSL } = ctx;
  const { positionGeometry, vec3, float, sin, cos, normalize } = TSL;
  const geo = new THREE.PlaneGeometry(260, 260, 320, 320);
  geo.rotateX(-Math.PI / 2);
  const mat = new THREE.MeshStandardNodeMaterial({ roughness: 0.18, metalness: 0.0 });
  const x = positionGeometry.x, z = positionGeometry.z;
  let px = x, py = float(0), pz = z, nx = float(0), ny = float(1), nz = float(0);
  for (const w of takim) {
    const om = Math.sqrt(G * w.k);
    const th = x.mul(w.k * w.dx).add(z.mul(w.k * w.dz)).sub(zaman.mul(om)).add(w.faz);
    const c = cos(th), s = sin(th);
    px = px.add(c.mul(w.q * w.a * w.dx));
    py = py.add(s.mul(w.a));
    pz = pz.add(c.mul(w.q * w.a * w.dz));
    nx = nx.sub(c.mul(w.dx * w.k * w.a));
    nz = nz.sub(c.mul(w.dz * w.k * w.a));
    ny = ny.sub(s.mul(w.q * w.k * w.a));
  }
  mat.positionNode = vec3(px, py, pz);
  mat.normalNode = TSL.transformNormalToView(normalize(vec3(nx, ny, nz)));
  mat.colorNode = TSL.color(isikla(THREE, 0x0a1c2a, isikRengi));
  const mesh = new THREE.Mesh(geo, mat);
  mesh.position.set(m[0], m[1], m[2] - 60);
  mesh.receiveShadow = true;
  mesh.frustumCulled = false;
  return { nesne: arkaPlanIsaretle(mesh) };
}

function ay(ctx, isikRengi) {
  const { THREE } = ctx;
  const mat = new THREE.MeshBasicNodeMaterial({ color: isikla(THREE, 0xfff6e0, isikRengi).multiplyScalar(3) });
  mat.fog = false;
  const mesh = new THREE.Mesh(new THREE.SphereGeometry(14, 32, 16), mat);
  mesh.position.set(-160, 120, -700);
  return { nesne: mesh };
}

export function kur(ctx, hamAyar) {
  const a = ayarCoz(hamAyar, VARSAYILAN);
  const { THREE, scene } = ctx;
  const m = a.merkez;
  const geceRengi = isikla(THREE, 0x0b1626, a.isik_rengi);
  scene.background = geceRengi.clone();
  sisKur(ctx, geceRengi, 0.004 + 0.006 * a.yogunluk, { taban: m[1], dusus: 0.03 });
  const zaman = zamanUniform(ctx);
  const takim = dalgalar(a.ruzgar, a.yogunluk, ctx.prng('atmosfer:okyanus'));
  const gok = { nesne: gokKur(ctx, { ust: 0x050a14, ufuk: 0x1b2c44, alt: 0x0b1626, isikRengi: a.isik_rengi }) };
  const yildiz = alan(ctx, 'okyanus_yildiz', {
    sayi: 1600, kutu: [1800, 500, 40], merkez: [0, 420, -800], ruzgar: [0, 0, 0],
  }, { boyut: 1.2, boyutSapma: 0.7, renk: new THREE.Color(2.5, 2.5, 2.6), opaklik: 1, sis: false, yumusaklik: 0.6 });
  const parcalar = [gok, yildiz, ay(ctx, a.isik_rengi), okyanus(ctx, m, takim, zaman, a.isik_rengi),
    { guncelle: (t) => { zaman.value = t; } }];
  const sonuc = topla(ctx, 'gece_okyanus', parcalar, {
    yukseklik: (x, z, t) => dalga(takim, x - m[0], z - m[2] + 60, t)[1] + m[1],
    isik_onerisi: { isik_rengi: '#b8c8ff', carpan: 0.45, ortam_guc: 0.12, anahtar_derece: [-20, 22] },
  });
  scene.add(sonuc.nesne);
  return sonuc;
}
