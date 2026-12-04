// Few-shot ornek: karli vadide alcak ucus, parlayan ucgen kapilar. Kutuphane: atmosfer kar_firtinasi (hafif; once
// kurulur ki arazinin uzak sirtlari sis rengini alsin), ozne arazi (sirtli daglar, egime gore kar/kaya, uzak siluet
// katmanlari), kamera fly_through, 28 mm genis aci. Kapilar vadi tabaninda, isimali (bloom tutar); kar zemini vadi
// tabaninin altina alinir (merkez y=-1). Kamera z = 10 - 8t: kapilar t=1.75 ve t=4.5'te gecilir; plan ortasinda
// (t=3) en yakin kapi ~12 m ileride, kadrajin ucte biri kadar (kadraji kaplayan parlak cerceve yok).
export const duration = 6.0;

const KAPI_Z = [-4, -26, -48];
const KAPI_R = 2.6;
const KAPI_KALINLIK = 0.05;
const KAPI_ISIMA = 2.4;

let atm = null;
let kam = null;
let kamera = null;

function kapiKur(ctx, z, taban) {
  const { THREE } = ctx;
  // Ucgen kesitli halka: 3 parcali torus, tepe yukari.
  const geo = new THREE.TorusGeometry(KAPI_R, KAPI_KALINLIK, 6, 3);
  const mat = new THREE.MeshBasicNodeMaterial({ color: new THREE.Color(1, 1, 1).multiplyScalar(KAPI_ISIMA) });
  const kapi = new THREE.Mesh(geo, mat);
  kapi.rotation.z = Math.PI / 2;
  kapi.position.set(0, taban + KAPI_R * 0.5 + 0.35, z);
  return kapi;
}

export async function init(ctx) {
  const { parca, scene } = ctx;
  atm = parca.atmosfer.kur('kar_firtinasi', { yogunluk: 0.06, ruzgar: [0.6, 0, 0.3], merkez: [0, -1, -15] });
  const vadi = await parca.ozne.kur({ tur: 'prosedurel', ad: 'arazi', olcek: 1, konum: [0, 0, 0] });
  for (const z of KAPI_Z) scene.add(kapiKur(ctx, z, vadi.zeminYuksekligi));
  const o = atm.isik_onerisi;
  parca.isik.kur({ anahtar_derece: [30, 22], anahtar_guc: o.carpan, isik_rengi: o.isik_rengi, dolgu_orani: 0.4,
    arka_isik: false, hedef: vadi.hedef, golge_alani: 40 });
  ctx.post.bloom({ esik: 0.95, guc: 0.45, yaricap: 0.5 });
  if (!ctx.kameraHost) {
    kamera = ctx.camera;
    kam = parca.kamera.yol({ hareket: 'fly_through', lens_mm: 28, baslangic_mesafe: 30, bitis_mesafe: 30,
      yukselme_derece: 8, salinim: 0.15 }, vadi.hedef);
  }
}

export function renderAt(t) {
  if (kam) kam.uygula(kamera, t, duration);
  atm.guncelle(t);
}
