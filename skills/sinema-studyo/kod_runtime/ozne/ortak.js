// Ozne ortak yardimcilari: ayar cozumu, yerlestirme, notr kil malzemesi ve kamera hedefi.
// Ozne malzemeleri notr (beyaz/gri kil, kar, kaya); renk tonu basilmaz (LOOK=0).

const sinirla = (x, a, b) => Math.min(b, Math.max(a, x));

/** {olcek, konum} -> sinirli yeni nesne. */
export function ayarCoz(ham = {}) {
  const konum = Array.isArray(ham.konum) && ham.konum.length === 3 ? ham.konum.map((v) => sinirla(Number(v) || 0, -1000, 1000)) : [0, 0, 0];
  return { olcek: sinirla(Number(ham.olcek ?? 1) || 1, 0.01, 100), konum };
}

/** Grubu yerlestirir ve dunya matrislerini gunceller. */
export function yerlestir(grup, a) {
  grup.scale.setScalar(a.olcek);
  grup.position.set(...a.konum);
  grup.updateMatrixWorld(true);
  return grup;
}

/** Notr kil (dogrusal gri), golge atar ve alir. */
export function kil(ctx, gri = 0.72, puruz = 0.6) {
  const { THREE } = ctx;
  return new THREE.MeshStandardNodeMaterial({ color: new THREE.Color(gri, gri, gri), roughness: puruz, metalness: 0 });
}

/** Mesh'e golge bayraklarini verir. */
export function golgeli(mesh) {
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  return mesh;
}

/** Nesnenin sinir kutusu merkezi (dunya) -> kamera hedefi. */
export function hedefNoktasi(ctx, nesne, yukseklikOrani = 0.5) {
  const kutu = new ctx.THREE.Box3().setFromObject(nesne);
  return [(kutu.min.x + kutu.max.x) / 2, kutu.min.y + (kutu.max.y - kutu.min.y) * yukseklikOrani, (kutu.min.z + kutu.max.z) / 2];
}

/**
 * Prosedurel mermer damari (TSL rengi): beyaz tasta ince gri damarlar, fbm ile kivrilan. Notr gri, ton yok.
 * @param {object} ctx @param {object} p konum dugumu (vec3) @param {number} [olcek]
 * @returns {{renk:object, damar:object}}
 */
export function mermerDugumu(ctx, p, olcek = 1) {
  const { THREE, TSL } = ctx;
  const { mx_fractal_noise_float, sin, abs, pow, float, mix, color, max } = TSL;
  const q = p.mul(olcek);
  const kivrim = mx_fractal_noise_float(q.mul(1.6), 5, 2.0, 0.5, 1.0);
  const ana = pow(float(1).sub(abs(sin(q.x.mul(2.1).add(q.y.mul(1.3)).add(q.z.mul(0.7)).add(kivrim.mul(5.5))))), 18);
  const ince = pow(float(1).sub(abs(sin(q.x.mul(-3.7).add(q.y.mul(4.9)).add(kivrim.mul(9.0)).add(1.3)))), 40);
  const bulut = mx_fractal_noise_float(q.mul(4.0), 3, 2.0, 0.5, 1.0).mul(0.035);
  const damar = max(ana.mul(0.6), ince.mul(0.3));
  const taban = color(new THREE.Color(0.86, 0.86, 0.85)).add(bulut);
  return { renk: mix(taban, color(new THREE.Color(0.36, 0.36, 0.37)), damar), damar };
}

/** Cilali beyaz mermer malzemesi (yerel konumdan damar: nesne donse de damar tasla birlikte doner). */
export function mermer(ctx, { olcek = 1, puruz = 0.32 } = {}) {
  const { THREE, TSL } = ctx;
  const m = mermerDugumu(ctx, TSL.positionLocal, olcek);
  const mat = new THREE.MeshStandardNodeMaterial({ metalness: 0 });
  mat.colorNode = m.renk;
  mat.roughnessNode = TSL.float(puruz).add(m.damar.mul(0.15));
  mat.name = 'ff-mermer';
  return mat;
}
