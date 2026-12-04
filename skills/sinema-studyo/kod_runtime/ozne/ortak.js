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
