// Few-shot ornek: kar firtinasinda oturan kedi, arkada uyari tabelasi ve ruzgarda dalgalanan serit. Kutuphane: atmosfer
// kar_firtinasi, ozne kedi_siluet, kamera el_kamerasi (35 mm). Sahne nesneleri dogrudan THREE ile kurulur; tabela
// yazisi prosedurel serit bloklaridir (dis doku yok). Serit dalgasi t'den hesaplanir (uniform), birikim yok.
export const duration = 4.0;

const SERIT = [[-3.4, 1.1], [-1.2, -0.2], [1.0, -1.4], [3.2, -2.6]];
const DIREK_Y = 0.85;

let atm = null;
let kam = null;
let kamera = null;
let tU = null;

function tabelaKur(ctx) {
  const { THREE, TSL } = ctx;
  const { uv, step, float, mix, color, max, abs } = TSL;
  const g = new THREE.Group();
  const metal = new THREE.MeshStandardNodeMaterial({ color: new THREE.Color(0.55, 0.56, 0.57), roughness: 0.45, metalness: 0.8 });
  for (const x of [-0.36, 0.36]) {
    const direk = new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.022, 1.7, 10), metal);
    direk.position.set(x, 0.85, -0.03);
    direk.rotation.z = x * 0.04;
    direk.castShadow = true;
    g.add(direk);
  }
  const u = uv();
  const kenar = max(step(abs(u.x.sub(0.5)), 0.46).oneMinus(), step(abs(u.y.sub(0.5)), 0.44).oneMinus());
  const satir = (y, h, x0, x1) => step(abs(u.y.sub(y)), h).mul(step(x0, u.x)).mul(step(u.x, x1));
  const yazi = max(max(satir(0.78, 0.055, 0.12, 0.88), satir(0.56, 0.028, 0.12, 0.8)),
    max(satir(0.43, 0.028, 0.12, 0.86), max(satir(0.3, 0.028, 0.12, 0.7), satir(0.17, 0.028, 0.12, 0.62))));
  const pano = new THREE.MeshStandardNodeMaterial({ roughness: 0.55 });
  pano.colorNode = mix(color(new THREE.Color(0.86, 0.66, 0.06)), color(new THREE.Color(0.03, 0.03, 0.03)), max(kenar, yazi));
  const levha = new THREE.Mesh(new THREE.BoxGeometry(0.95, 0.66, 0.025), pano);
  levha.position.y = 1.25;
  levha.castShadow = true;
  levha.receiveShadow = true;
  const kar = new THREE.Mesh(new THREE.BoxGeometry(0.97, 0.035, 0.06),
    new THREE.MeshStandardNodeMaterial({ color: new THREE.Color(0.95, 0.95, 0.96), roughness: 0.85 }));
  kar.position.y = 1.6;
  g.add(levha, kar);
  g.position.set(-1.35, 0, -0.9);
  g.rotation.y = 0.32;
  return g;
}

function seritKur(ctx) {
  const { THREE, TSL } = ctx;
  const { uv, step, fract, mix, color, positionLocal, sin, vec3, float } = TSL;
  const g = new THREE.Group();
  const direkMat = new THREE.MeshStandardNodeMaterial({ color: new THREE.Color(0.3, 0.3, 0.31), roughness: 0.6 });
  const noktalar = [];
  for (const [x, z] of SERIT) {
    const d = new THREE.Mesh(new THREE.CylinderGeometry(0.018, 0.018, DIREK_Y + 0.1, 8), direkMat);
    d.position.set(x, (DIREK_Y + 0.1) / 2, z);
    d.castShadow = true;
    g.add(d);
  }
  for (let i = 0; i + 1 < SERIT.length; i++) {
    const [x0, z0] = SERIT[i], [x1, z1] = SERIT[i + 1];
    for (let k = 0; k <= 8; k++) {
      const s = k / 8;
      if (i > 0 && k === 0) continue;
      noktalar.push(new THREE.Vector3(x0 + (x1 - x0) * s, DIREK_Y - Math.sin(Math.PI * s) * 0.14, z0 + (z1 - z0) * s));
    }
  }
  const egri = new THREE.CatmullRomCurve3(noktalar);
  const mat = new THREE.MeshStandardNodeMaterial({ roughness: 0.6, side: THREE.DoubleSide });
  mat.colorNode = mix(color(new THREE.Color(0.75, 0.06, 0.04)), color(new THREE.Color(0.93, 0.93, 0.93)),
    step(0.5, fract(uv().x.mul(70))));
  // Ruzgarda dalga: serit boyunca ilerleyen kucuk dikey ve yatay salinim (t uniform'undan).
  const faz = uv().x.mul(60).sub(tU.mul(9));
  mat.positionNode = positionLocal.add(vec3(float(0), sin(faz).mul(0.025), sin(faz.mul(0.7).add(1.3)).mul(0.04)));
  const serit = new THREE.Mesh(new THREE.TubeGeometry(egri, 240, 0.012, 3), mat);
  g.add(serit);
  return g;
}

export async function init(ctx) {
  const { parca, scene, TSL } = ctx;
  tU = TSL.uniform(0);
  atm = parca.atmosfer.kur('kar_firtinasi', { yogunluk: 0.7, ruzgar: [1.0, 0, 0.2] });
  const kedi = await parca.ozne.kur({ tur: 'prosedurel', ad: 'kedi_siluet', olcek: 1.5, konum: [0.2, 0, 0] });
  scene.add(tabelaKur(ctx), seritKur(ctx));
  const o = atm.isik_onerisi;
  parca.isik.kur({ anahtar_derece: [35, 40], anahtar_guc: o.carpan, isik_rengi: o.isik_rengi, dolgu_orani: 0.35,
    arka_isik: true, hedef: kedi.hedef });
  if (!ctx.kameraHost) {
    kamera = ctx.camera;
    kam = parca.kamera.yol({ hareket: 'el_kamerasi', lens_mm: 35, baslangic_mesafe: 4.4, bitis_mesafe: 4.4,
      yukselme_derece: 6, salinim: 0.35 }, [-0.45, 0.65, -0.3]);
  }
}

export function renderAt(t) {
  if (kam) kam.uygula(kamera, t, duration);
  atm.guncelle(t);
  tU.value = t;
}
