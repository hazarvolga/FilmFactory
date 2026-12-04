// Orman isigi: govde siluetleri, arkadan ve yukaridan gelen gunes (kameraya dogru egilen huzmeler), gokte gunes
// parlamasi, yukseklik sisi ve uc derinlik katmanli asili toz.
import { ayarCoz, gokKur, sisKur, isikla, topla, zeminKur, zamanUniform } from './ortak.js';
import { katmanliKur } from './parcacik_alani.js';
import { huzmeKur } from './huzme.js';
import { anahtarYonu } from '../isik/isik.js';

// Gunes oznenin arkasinda ve yuksekte: huzmeler kameraya dogru iner, ozne kenar isigi alir (referans 02).
const GUNES_DERECE = [-150, 52];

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

export function kur(ctx, hamAyar) {
  const a = ayarCoz(hamAyar, VARSAYILAN);
  const { THREE, scene } = ctx;
  const m = a.merkez;
  const sisRengi = isikla(THREE, 0x6f7a5c, a.isik_rengi);
  scene.background = sisRengi.clone();
  sisKur(ctx, sisRengi, 0.025 + 0.03 * a.yogunluk, { taban: m[1], dusus: 0.06 });
  const zaman = zamanUniform(ctx);
  const gunesYon = anahtarYonu(GUNES_DERECE);
  const gok = { nesne: gokKur(ctx, { ust: 0x8d9a78, ufuk: 0x76825f, alt: 0x3b3a2c, isikRengi: a.isik_rengi,
    gunes: { yon: gunesYon, guc: 1.6, renk: 0xfff0d0 } }) };
  const huzme = huzmeKur(ctx, { yon: gunesYon, sayi: 14, alan: [22, 22], merkez: [m[0], m[1], m[2] + 2], boy: 26,
    isik_rengi: a.isik_rengi, opaklik: 0.16 + 0.16 * a.yogunluk, zaman, taban: m[1] });
  const zemin = { nesne: zeminKur(ctx, { renk: 0x4a4430, boyut: 120, y: m[1] }) };
  const toz = katmanliKur(ctx, 'orman_toz', {
    sayi: Math.round(900 + 2000 * a.yogunluk), kutu: [16, 7, 12], merkez: [m[0], m[1] + 3, m[2] - 2],
    ruzgar: a.ruzgar, dusus: 0.03, hizSapma: 0.6, gurultuGenlik: 0.4, gurultuFrekans: 0.15,
  }, { boyut: 0.02, boyutSapma: 0.5, renk: new THREE.Color(2.2, 2.0, 1.6), opaklik: 0.8, toplamali: true });
  const parcalar = [gok, zemin, govdeler(ctx, m), huzme, toz,
    { guncelle: (t) => { zaman.value = t; } }];
  const sonuc = topla(ctx, 'orman_isigi', parcalar, {
    isik_onerisi: { isik_rengi: '#fff0d2', carpan: 1.0, ortam_guc: 0.5, anahtar_derece: GUNES_DERECE, sicaklik_k: 5200 },
  });
  scene.add(sonuc.nesne);
  return sonuc;
}
