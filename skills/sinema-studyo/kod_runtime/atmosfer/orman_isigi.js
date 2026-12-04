// Orman isigi: govde siluetleri, yukaridan egik isik huzmeleri (toplamali hacim konileri), havada asili toz.
import { ayarCoz, gokKur, sisKur, isikla, topla, zeminKur, zamanUniform } from './ortak.js';
import { kur as alan } from './parcacik_alani.js';

export const VARSAYILAN = { yogunluk: 0.5, ruzgar: [0.1, 0.02, 0] };

function govdeler(ctx, m) {
  const { THREE } = ctx;
  const r = ctx.prng('atmosfer:orman:govde');
  const sayi = 46;
  const geo = new THREE.CylinderGeometry(0.18, 0.28, 16, 10);
  geo.translate(0, 8, 0);
  const mat = new THREE.MeshStandardNodeMaterial({ color: 0x3a3029, roughness: 0.95 });
  const mesh = new THREE.InstancedMesh(geo, mat, sayi);
  const mx = new THREE.Matrix4(), q = new THREE.Quaternion(), s = new THREE.Vector3(), p = new THREE.Vector3();
  for (let i = 0; i < sayi; i++) {
    let x = 0, z = 0;
    do { x = (r() - 0.5) * 40; z = -2 - r() * 34; } while (Math.abs(x) < 1.6 && z > -6);
    const k = 0.7 + r() * 0.9;
    p.set(m[0] + x, m[1], m[2] + z);
    s.set(k, 0.8 + r() * 0.5, k);
    q.setFromAxisAngle(new THREE.Vector3(0, 1, 0), r() * 6.28);
    mx.compose(p, q, s);
    mesh.setMatrixAt(i, mx);
  }
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  return { nesne: mesh };
}

function huzmeler(ctx, m, a, zaman) {
  const { THREE, TSL } = ctx;
  const { uv, smoothstep, float, color, normalView, abs, sin, pow } = TSL;
  const grup = new THREE.Group();
  const r = ctx.prng('atmosfer:orman:huzme');
  for (let i = 0; i < 7; i++) {
    const geo = new THREE.CylinderGeometry(0.25, 1.6 + r() * 1.2, 18, 24, 1, true);
    geo.translate(0, -9, 0);
    const mat = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide });
    mat.blending = THREE.AdditiveBlending;
    const kenar = pow(abs(normalView.z), 1.5);
    const boy = smoothstep(0.0, 0.35, uv().y).mul(smoothstep(1.0, 0.75, uv().y));
    const titre = sin(zaman.mul(0.6).add(i * 1.7)).mul(0.15).add(0.85);
    mat.colorNode = color(isikla(THREE, 0xfff1d0, a.isik_rengi));
    mat.opacityNode = float(0.05 + 0.07 * a.yogunluk).mul(kenar).mul(boy).mul(titre);
    mat.fog = false;
    const mesh = new THREE.Mesh(geo, mat);
    mesh.position.set(m[0] - 8 + i * 2.6 + r(), m[1] + 15, m[2] - 4 - r() * 18);
    mesh.rotation.set(0.05, 0, 0.38 + (r() - 0.5) * 0.08);
    grup.add(mesh);
  }
  return { nesne: grup };
}

export function kur(ctx, hamAyar) {
  const a = ayarCoz(hamAyar, VARSAYILAN);
  const { THREE, scene } = ctx;
  const m = a.merkez;
  const sisRengi = isikla(THREE, 0x6f7a5c, a.isik_rengi);
  scene.background = sisRengi.clone();
  sisKur(ctx, sisRengi, 0.025 + 0.03 * a.yogunluk);
  const zaman = zamanUniform(ctx);
  const gok = { nesne: gokKur(ctx, { ust: 0x8d9a78, ufuk: 0x76825f, alt: 0x3b3a2c, isikRengi: a.isik_rengi }) };
  const zemin = { nesne: zeminKur(ctx, { renk: 0x4a4430, boyut: 120, y: m[1] }) };
  const toz = alan(ctx, 'orman_toz', {
    sayi: Math.round(400 + 900 * a.yogunluk), kutu: [16, 7, 16], merkez: [m[0], m[1] + 3, m[2] - 4],
    ruzgar: a.ruzgar, dusus: 0.03, hizSapma: 0.6, gurultuGenlik: 0.4, gurultuFrekans: 0.15,
  }, { boyut: 0.02, boyutSapma: 0.5, renk: new THREE.Color(2.2, 2.0, 1.6), opaklik: 0.8, toplamali: true });
  const parcalar = [gok, zemin, govdeler(ctx, m), huzmeler(ctx, m, a, zaman), toz,
    { guncelle: (t) => { zaman.value = t; } }];
  const sonuc = topla(ctx, 'orman_isigi', parcalar, {
    isik_onerisi: { isik_rengi: '#fff0d2', carpan: 0.9, ortam_guc: 0.5, anahtar_derece: [-25, 62] },
  });
  scene.add(sonuc.nesne);
  return sonuc;
}
