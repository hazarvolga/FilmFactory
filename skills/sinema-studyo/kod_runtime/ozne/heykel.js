// Heykel: dondurme (lathe) profilli vazo/bust govdesi, tohumlu gurultuyle yuzey yer degistirme; ayri kaide.
// Donusumler yalniz govdeyi (nesne) hedefler; kaide sahnede kalir.
import { ayarCoz, golgeli, hedefNoktasi, kil, yerlestir } from './ortak.js';

// Profil (yaricap, yukseklik) m: taban, gobek, boyun, bas (bust benzeri soyut form).
const PROFIL = [[0.0, 0], [0.32, 0], [0.34, 0.06], [0.24, 0.14], [0.2, 0.3], [0.3, 0.55], [0.36, 0.78], [0.3, 0.98],
  [0.15, 1.1], [0.13, 1.2], [0.2, 1.3], [0.23, 1.42], [0.2, 1.55], [0.1, 1.64], [0.0, 1.67]];

/** Profil noktalarini Vector2 dizisine cevirir (saf). */
export function profil(THREE) {
  return PROFIL.map(([r, y]) => new THREE.Vector2(r, y));
}

function yerDegistir(geo, gurultu) {
  const p = geo.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i), y = p.getY(i), z = p.getZ(i);
    const r = Math.hypot(x, z);
    if (r < 1e-4) continue;
    const g = 1 + gurultu.fbm3(x * 3, y * 3, z * 3, 3) * 0.06;
    p.setXYZ(i, x * g, y, z * g);
  }
  geo.computeVertexNormals();
  return geo;
}

/** @param {object} ctx @param {object} [ham] */
export function kur(ctx, ham) {
  const { THREE } = ctx;
  const a = ayarCoz(ham);
  const geo = yerDegistir(new THREE.LatheGeometry(profil(THREE), 128), ctx.gurultu);
  const govde = golgeli(new THREE.Mesh(geo, kil(ctx, 0.8, 0.55)));
  govde.position.y = 0.9;
  govde.name = 'ff-heykel';
  const nesne = new THREE.Group();
  nesne.add(govde);
  const kaide = new THREE.Group();
  const k = golgeli(new THREE.Mesh(new THREE.BoxGeometry(0.9, 0.9, 0.9), kil(ctx, 0.35, 0.85)));
  k.position.y = 0.45;
  kaide.add(k);
  yerlestir(nesne, a);
  yerlestir(kaide, a);
  return { nesne, ekler: [kaide], hedef: hedefNoktasi(ctx, nesne, 0.5) };
}
