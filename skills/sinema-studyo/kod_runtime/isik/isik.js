// Isik temeli: anahtar + dolgu + arka isik, gok/zemin dolgusu ve metaller icin yumusak ortam haritasi.
// Isik tarifi rengi degil isigi tarif eder; isik rengi verilmezse notr beyaz. Golge kamerasi dunya texel'ine oturur
// (hareketli kamerada golge titremesin).

const VARSAYILAN = Object.freeze({
  anahtar_derece: [35, 40], anahtar_guc: 1.0, dolgu_orani: 0.3, arka_isik: true,
  hedef: [0, 0.8, 0], golge_alani: 8, isik_rengi: '#ffffff', ortam_guc: 1.0,
});
const TABAN_GUC = 3.0;

/** Varsayilanlarla birlestirir; girdiyi degistirmez. */
export function isikTarifi(ham = {}) {
  return { ...VARSAYILAN, ...Object.fromEntries(Object.entries(ham || {}).filter(([, v]) => v !== undefined && v !== null)) };
}

/**
 * [yatay, dikey] derece -> birim yon (isiga dogru). yatay 0 = kameranin sagi-onu (+x,+z arasi), dikey 0 = ufuk.
 * @param {[number, number]} derece
 * @returns {[number, number, number]}
 */
export function anahtarYonu([yatay, dikey]) {
  const a = (yatay * Math.PI) / 180, e = (dikey * Math.PI) / 180;
  return [Math.sin(a) * Math.cos(e), Math.sin(e), Math.cos(a) * Math.cos(e)];
}

function golgeOturt(isik, hedef, alan) {
  const harita = isik.shadow.mapSize.x || 2048;
  const texel = (2 * alan) / harita;
  const oturt = (v) => Math.round(v / texel) * texel;
  isik.target.position.set(oturt(hedef[0]), oturt(hedef[1]), oturt(hedef[2]));
  isik.target.updateMatrixWorld();
}

// Esitdortgen ortam: ust acik gok, ufuk, koyu zemin ve anahtar yonunde yumusak parlak leke. Metaller okunur kalir.
function ortamDokusu(THREE, yon, guc) {
  const W = 128, H = 64;
  const veri = new Float32Array(W * H * 4);
  for (let y = 0; y < H; y++) {
    const enlem = (0.5 - (y + 0.5) / H) * Math.PI;
    for (let x = 0; x < W; x++) {
      const boylam = ((x + 0.5) / W) * Math.PI * 2 - Math.PI;
      const d = [Math.sin(boylam) * Math.cos(enlem), Math.sin(enlem), -Math.cos(boylam) * Math.cos(enlem)];
      const yuk = d[1];
      let v = yuk > 0 ? 0.55 + 0.35 * yuk : 0.18 + 0.37 * (1 + yuk) ** 6;
      const nokta = Math.max(0, d[0] * yon[0] + d[1] * yon[1] + d[2] * yon[2]);
      v += 6 * nokta ** 48 + 0.6 * nokta ** 6;
      const i = (y * W + x) * 4;
      veri[i] = veri[i + 1] = veri[i + 2] = v * guc;
      veri[i + 3] = 1;
    }
  }
  const doku = new THREE.DataTexture(veri, W, H, THREE.RGBAFormat, THREE.FloatType);
  doku.mapping = THREE.EquirectangularReflectionMapping;
  doku.colorSpace = THREE.LinearSRGBColorSpace;
  doku.magFilter = THREE.LinearFilter;
  doku.minFilter = THREE.LinearFilter;
  doku.needsUpdate = true;
  return doku;
}

/**
 * @param {object} ctx
 * @param {object} [hamTarif] {anahtar_derece, anahtar_guc, dolgu_orani, arka_isik, hedef, golge_alani, isik_rengi}
 * @returns {{nesne:object, anahtar:object, dolgu:object, arka:object|null, guncelle:(t:number)=>void}}
 */
export function isikKur(ctx, hamTarif) {
  const { THREE, scene } = ctx;
  const t = isikTarifi(hamTarif);
  const renk = new THREE.Color(t.isik_rengi);
  const hedef = t.hedef;
  const grup = new THREE.Group();
  grup.name = 'ff-isik';
  const yon = anahtarYonu(t.anahtar_derece);
  const uzak = 20;

  const anahtar = new THREE.DirectionalLight(renk, TABAN_GUC * t.anahtar_guc);
  anahtar.position.set(hedef[0] + yon[0] * uzak, hedef[1] + yon[1] * uzak, hedef[2] + yon[2] * uzak);
  anahtar.castShadow = true;
  anahtar.shadow.mapSize.set(2048, 2048);
  anahtar.shadow.bias = -0.0004;
  anahtar.shadow.normalBias = 0.025;
  const a = t.golge_alani;
  Object.assign(anahtar.shadow.camera, { left: -a, right: a, top: a, bottom: -a, near: 0.5, far: uzak * 3 });
  grup.add(anahtar, anahtar.target);
  golgeOturt(anahtar, hedef, a);

  const dyon = anahtarYonu([t.anahtar_derece[0] + 180 - 60, Math.max(10, t.anahtar_derece[1] * 0.5)]);
  const dolgu = new THREE.DirectionalLight(renk, TABAN_GUC * t.anahtar_guc * t.dolgu_orani);
  dolgu.position.set(hedef[0] + dyon[0] * uzak, hedef[1] + dyon[1] * uzak, hedef[2] + dyon[2] * uzak);
  dolgu.target.position.set(...hedef);
  grup.add(dolgu, dolgu.target);

  let arka = null;
  if (t.arka_isik) {
    const ayon = anahtarYonu([t.anahtar_derece[0] + 160, 30]);
    arka = new THREE.DirectionalLight(renk, TABAN_GUC * t.anahtar_guc * 0.8);
    arka.position.set(hedef[0] + ayon[0] * uzak, hedef[1] + ayon[1] * uzak, hedef[2] + ayon[2] * uzak);
    arka.target.position.set(...hedef);
    grup.add(arka, arka.target);
  }
  grup.add(new THREE.HemisphereLight(renk, new THREE.Color(0x202020), 0.35 * t.anahtar_guc));
  scene.add(grup);
  if (t.ortam_guc > 0) {
    scene.environment = ortamDokusu(THREE, yon, t.ortam_guc);
    scene.environmentIntensity = 0.8;
  }
  return { nesne: grup, anahtar, dolgu, arka, guncelle() {} };
}
