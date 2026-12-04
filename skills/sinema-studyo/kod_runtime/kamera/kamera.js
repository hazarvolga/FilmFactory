// Plan kamerasi: S4 kamera tarifi (scripts/_kod_tarif.py ile ayni alanlar) -> t'nin saf fonksiyonu olan poz.
// Hareketler Blender kamera kokleriyle (kamera/sozluk.json) eslesir. FOV lens_mm'den 35 mm tam kareye gore.
import { aralik, egri, lerp } from '../cekirdek/zaman.js';

export const HAREKETLER = Object.freeze(['sabit', 'orbit', 'dolly_in', 'dolly_out', 'push_in', 'crane', 'fly_through',
  'takip', 'rack_focus', 'el_kamerasi']);
const VARSAYILAN = Object.freeze({
  hareket: 'sabit', lens_mm: 50, baslangic_mesafe: 6, bitis_mesafe: 6, yukselme_derece: 4,
  dof: { acik: false, f_stop: 2.8, odak_m: 4.5 }, rack_focus: null, salinim: 0,
});
const YORUNGE_DERECE = 60;
const VINC_DERECE = 28;
const DERECE = Math.PI / 180;

/** Dikey FOV (derece), 35 mm tam kare: 2*atan(24/(2*lens)). */
export function fovDerece(lensMm) {
  return (2 * Math.atan(24 / (2 * lensMm))) / DERECE;
}

/** Ham tarifi varsayilanlarla doldurur (yeni nesne). Bilinmeyen hareket acik hata. */
export function kameraTarifi(ham = {}) {
  const k = { ...VARSAYILAN, ...ham, dof: { ...VARSAYILAN.dof, ...(ham.dof ?? {}) } };
  if (!HAREKETLER.includes(k.hareket)) throw new Error(`bilinmeyen kamera hareketi: ${k.hareket}`);
  const lens = Math.min(200, Math.max(12, Number(k.lens_mm)));
  return Object.freeze({ ...k, lens_mm: lens, salinim: Math.min(1, Math.max(0, Number(k.salinim) || 0)) });
}

function mesafeler(k) {
  const a = k.baslangic_mesafe, b = k.bitis_mesafe;
  if (k.hareket === 'dolly_out') return b >= a ? [a, b] : [b, a];
  if (k.hareket === 'dolly_in' || k.hareket === 'push_in') return b <= a ? [a, b] : [b, a];
  return [a, b];
}

function salinim(k, gurultu, t, olcek) {
  if (!k.salinim || !gurultu) return [0, 0, 0, 0, 0];
  const s = k.salinim * olcek;
  const f = 1.7;
  return [gurultu.simplex3(t * f, 0.1, 3.7) * s * 0.05, gurultu.simplex3(4.2, t * f, 0.3) * s * 0.035,
    gurultu.simplex3(0.9, 7.1, t * f) * s * 0.02, gurultu.simplex3(t * f * 1.3, 2.2, 5.5) * s * 0.03,
    gurultu.simplex3(6.6, t * f * 1.3, 1.1) * s * 0.03];
}

/**
 * Saf poz: {konum, bakis, fov, odak_m}. hedef: dunya noktasi [x,y,z].
 * @param {object} k kameraTarifi ciktisi
 */
export function poz(k, hedef, t, sure, gurultu) {
  const p = sure > 0 ? Math.min(1, Math.max(0, t / sure)) : 0;
  const e = k.hareket === 'dolly_in' || k.hareket === 'fly_through' || k.hareket === 'takip' ? p : egri.girisCikis(p);
  const [m0, m1] = mesafeler(k);
  const d = lerp(m0, m1, e);
  let az = 0, el = k.yukselme_derece * DERECE;
  if (k.hareket === 'orbit') az = (e - 0.5) * YORUNGE_DERECE * DERECE;
  if (k.hareket === 'crane') el += e * VINC_DERECE * DERECE;
  let konum = [hedef[0] + d * Math.cos(el) * Math.sin(az), hedef[1] + d * Math.sin(el), hedef[2] + d * Math.cos(el) * Math.cos(az)];
  let bakis = [...hedef];
  if (k.hareket === 'takip') {
    const x = lerp(-0.35, 0.35, e) * m0;
    konum = [konum[0] + x, konum[1], konum[2]];
    bakis = [hedef[0] + x, hedef[1], hedef[2]];
  }
  if (k.hareket === 'fly_through') {
    const z = lerp(m0, -m1 * 0.6, e);
    konum = [hedef[0], hedef[1] + m0 * Math.sin(el) * 0.4, hedef[2] + z];
    bakis = [konum[0], konum[1] - Math.tan(el) * 2, konum[2] - 4];
  }
  const s = salinim(k, gurultu, t, Math.max(1, d / 4));
  konum = [konum[0] + s[0], konum[1] + s[1], konum[2] + s[2]];
  bakis = [bakis[0] + s[3], bakis[1] + s[4], bakis[2]];
  let odak = k.dof.odak_m;
  if (k.rack_focus) {
    const r = egri.girisCikis(aralik(p, 0.15, 0.85));
    odak = p <= 0 ? k.rack_focus.odak_baslangic_m : p >= 1 ? k.rack_focus.odak_bitis_m
      : lerp(k.rack_focus.odak_baslangic_m, k.rack_focus.odak_bitis_m, r);
  }
  return { konum, bakis, fov: fovDerece(k.lens_mm), odak_m: odak };
}

/**
 * @param {object} hamTarif S4 kamera
 * @param {number[]} hedef
 * @param {{gurultu?:object, post?:object}} [ek] post varsa DOF (dof.acik ya da rack_focus) zincire eklenir.
 * @returns {{tarif:object, poz:Function, uygula:Function}}
 */
export function yol(hamTarif, hedef = [0, 0.9, 0], ek = {}) {
  const k = kameraTarifi(hamTarif);
  const dofAcik = (k.dof.acik || Boolean(k.rack_focus)) && ek.post;
  const dof = dofAcik ? ek.post.dof({ odak_m: k.rack_focus?.odak_baslangic_m ?? k.dof.odak_m, f_stop: k.dof.f_stop, lens_mm: k.lens_mm }) : null;
  const hesap = (t, sure) => poz(k, hedef, t, sure, ek.gurultu);
  return Object.freeze({
    tarif: k,
    poz: hesap,
    uygula(camera, t, sure) {
      const q = hesap(t, sure);
      camera.position.set(...q.konum);
      camera.lookAt(...q.bakis);
      if (camera.fov !== q.fov) { camera.fov = q.fov; camera.updateProjectionMatrix(); }
      if (dof) dof.odak(q.odak_m);
      return q;
    },
  });
}
