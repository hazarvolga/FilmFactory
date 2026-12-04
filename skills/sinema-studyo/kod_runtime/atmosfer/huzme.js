// Isik huzmeleri (god rays izlenimi): isik yonune hizali, toplamali, ucu acik koniler. Kenar yumusak (gorus acisiyla),
// boyunca toz cizgileri, zemine yaklastikca soner. Zaman yalniz uniform'dan (t); saf.
import { isikla } from './ortak.js';

/**
 * Huzme konumlari (saf): isik yonune dik bir alanda tohumlu dagilim.
 * @param {() => number} rand
 * @param {{sayi:number, alan:[number,number], merkez:number[]}} s
 * @returns {{x:number, z:number, yaricap:number, faz:number, guc:number}[]}
 */
export function huzmeYerlesimi(rand, { sayi, alan, merkez }) {
  return Array.from({ length: sayi }, () => ({
    x: merkez[0] + (rand() - 0.5) * alan[0],
    z: merkez[2] - rand() * alan[1],
    yaricap: 0.5 + rand() * 1.6,
    faz: rand() * 6.283,
    guc: 0.5 + rand() * 0.5,
  }));
}

/**
 * @param {object} ctx
 * @param {{yon:number[], sayi?:number, alan?:[number,number], merkez?:number[], boy?:number, renk?:number,
 *   isik_rengi?:string, opaklik?:number, zaman:object, taban?:number}} s
 */
export function huzmeKur(ctx, s) {
  const { THREE, TSL } = ctx;
  const { uv, smoothstep, float, color, normalView, abs, sin, pow, positionWorld } = TSL;
  const grup = new THREE.Group();
  grup.name = 'ff-huzme';
  const r = ctx.prng('atmosfer:huzme');
  const boy = s.boy ?? 22;
  const yon = new THREE.Vector3(...s.yon).normalize();
  const q = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), yon);
  const merkez = s.merkez ?? [0, 0, 0];
  const taban = s.taban ?? merkez[1];
  const renk = color(isikla(THREE, s.renk ?? 0xfff1d0, s.isik_rengi ?? '#ffffff'));
  for (const h of huzmeYerlesimi(r, { sayi: s.sayi ?? 12, alan: s.alan ?? [18, 20], merkez })) {
    const geo = new THREE.CylinderGeometry(h.yaricap * 0.35, h.yaricap, boy, 32, 1, true);
    geo.translate(0, boy / 2, 0);
    const mat = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide });
    mat.blending = THREE.AdditiveBlending;
    const kenar = pow(abs(normalView.z), 2.0);
    const v = uv().y;
    const uclar = smoothstep(0.0, 0.25, v).mul(smoothstep(1.0, 0.55, v));
    const cizgi = sin(uv().x.mul(6.283 * 5).add(h.faz)).mul(0.5).add(0.5).pow(3).mul(0.6).add(0.4);
    const titre = sin(s.zaman.mul(0.5).add(h.faz)).mul(0.12).add(0.88);
    const zemin = smoothstep(taban, taban + 2.5, positionWorld.y);
    mat.colorNode = renk;
    mat.opacityNode = float((s.opaklik ?? 0.12) * h.guc).mul(kenar).mul(uclar).mul(cizgi).mul(titre).mul(zemin);
    mat.fog = false;
    const mesh = new THREE.Mesh(geo, mat);
    mesh.name = 'ff-huzme-tek';
    mesh.quaternion.copy(q);
    // Koninin dar ucu isiga dogru, genis ucu zeminde: alt uc (x, taban, z) noktasina oturur.
    mesh.position.set(h.x, taban, h.z);
    grup.add(mesh);
  }
  return { nesne: grup };
}
