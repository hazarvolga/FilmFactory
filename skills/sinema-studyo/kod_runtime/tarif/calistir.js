// Tarif calistirici (sablon katmani): S4 tarifini (scripts/_kod_tarif.py birlesik_tarif ciktisi) parcalara baglar.
// Sira: atmosfer -> isik (atmosferin isik onerisiyle) -> ozne -> donusum -> kamera -> stil. renderAt(t) mutlak t alir;
// kamera ve donusum yerel plan zamaniyla (t - zaman.baslangic_s) calisir.
import * as ozne from '../ozne/index.js';
import * as stiller from '../stiller/index.js';
import { yol as kameraYolu } from '../kamera/kamera.js';
import { KAYIT as DONUSUMLER } from '../donusum/index.js';

const ANAHTAR_VARSAYILAN = [35, 40];
const BLOOM = { esik: 0.95, guc: 0.35, yaricap: 0.4 };
// Python tarif dogrulayicisi verilmeyen donusum.yon'u null birakir (katalogdaki secenekleri de denetler); null ya da
// efektin gecerli yonleri disindaysa efektin kendi varsayilani kullanilir.
const DONUSUM_YONLERI = { akan_malzeme: ['asagi', 'yukari', 'sol', 'sag'], parcaciga_dagilma: ['asagi', 'yukari', 'sol', 'sag'],
  patlama_toplanma: ['disari', 'iceri'], nokta_bulutu: ['asagi', 'yukari', 'sol', 'sag'] };

const ayniMi = (a, b) => Array.isArray(a) && a.length === b.length && a.every((x, i) => Number(x) === b[i]);

/** Atmosfer ayari: ruzgar verilmemisse (null, dogrulayici varsayilani) atmosferin kendi ruzgari kalir. Saf. */
export function atmosferAyari(t = {}) {
  const ayar = { yogunluk: t.yogunluk ?? 0.5 };
  return Array.isArray(t.ruzgar) ? { ...ayar, ruzgar: t.ruzgar } : ayar;
}

/** Isik tarifi + atmosfer onerisi -> isikKur girdisi. Saf. */
export function isikBirlestir(isik = {}, oneriHam = null, hedef = [0, 0.9, 0]) {
  const oneri = oneriHam ?? {};
  const derece = isik.anahtar_derece ?? ANAHTAR_VARSAYILAN;
  return {
    anahtar_derece: oneri.anahtar_derece && ayniMi(derece, ANAHTAR_VARSAYILAN) ? oneri.anahtar_derece : derece,
    anahtar_guc: (isik.anahtar_guc ?? 1) * (oneri.carpan ?? 1),
    dolgu_orani: isik.dolgu_orani ?? 0.3,
    arka_isik: isik.arka_isik ?? true,
    isik_rengi: oneri.isik_rengi ?? '#ffffff',
    ...(oneri.ortam_guc != null ? { ortam_guc: oneri.ortam_guc } : {}),
    ...(oneri.sicaklik_k != null ? { sicaklik_k: oneri.sicaklik_k } : {}),
    hedef,
  };
}

/** Donusum ayari: bitis_s bossa plan suresi; yon efekte gore. Saf. */
export function donusumAyari(d = {}, sure = 4) {
  const gecerli = DONUSUM_YONLERI[d.ad] ?? [];
  const ayar = { baslangic_s: d.baslangic_s ?? 0, bitis_s: d.bitis_s ?? sure, malzeme: d.malzeme ?? 'altin' };
  const ek = {
    ...(d.parca_sayisi != null ? { parca_sayisi: d.parca_sayisi } : {}),
    // Kademeli kopma payi yalniz parcaciga dagilmada anlamli; null efektin kendi varsayilani (0.55).
    ...(d.ad === 'parcaciga_dagilma' && d.gecikme_payi != null ? { gecikme_payi: d.gecikme_payi } : {}),
  };
  return gecerli.includes(d.yon) ? { ...ayar, ...ek, yon: d.yon } : { ...ayar, ...ek };
}

/** Tarifin hangi parcalari kullandigi (saf; test ve rapor icin). */
export function parcaSecimi(tarif) {
  return {
    atmosfer: tarif.atmosfer?.ad ?? 'yok',
    ozne: tarif.ozne?.tur === 'glb' ? `glb:${tarif.ozne.glb_id}` : tarif.ozne?.tur === 'yok' ? 'yok' : tarif.ozne?.ad ?? 'heykel',
    donusum: tarif.donusum?.ad ?? 'yok',
    kamera: tarif.kamera?.hareket ?? 'sabit',
    stil: tarif.stil ?? null,
  };
}

/**
 * @param {object} ctx
 * @param {object} tarif S4
 * @returns {Promise<{renderAt:(t:number)=>void, duration:number, parcalar:object}>}
 */
export async function tarifKur(ctx, tarif) {
  const { parca, camera } = ctx;
  const sure = Number(tarif.sure_s ?? 4);
  const bas = Number(tarif.zaman?.baslangic_s ?? 0);
  const atm = parca.atmosfer.kur(tarif.atmosfer?.ad ?? 'yok', atmosferAyari(tarif.atmosfer));
  const oz = await ozne.kur(ctx, tarif.ozne);
  // Arazi oznesi kendi zeminidir: atmosferin duz zemini araziyle kesismesin.
  if (oz.zeminYuksekligi != null && atm.nesne) atm.nesne.traverse((o) => { if (o.name === 'ff-zemin') o.visible = false; });
  parca.isik.kur(isikBirlestir(tarif.isik, atm.isik_onerisi, oz.hedef));
  const dAd = tarif.donusum?.ad ?? 'yok';
  if (dAd !== 'yok' && !oz.nesne) throw new Error(`donusum ${dAd} icin ozne gerekli (ozne.tur yok)`);
  if (dAd !== 'yok' && !DONUSUMLER[dAd]) throw new Error(`bilinmeyen donusum: ${dAd}`);
  const don = parca.donusum.kur(dAd, oz.nesne, { ...donusumAyari(tarif.donusum, sure), ...stiller.donusumEk(tarif.stil ?? null, dAd) });
  const kam = kameraYolu(tarif.kamera ?? {}, oz.hedef, { gurultu: ctx.gurultu, post: ctx.post });
  ctx.post.bloom(BLOOM);
  const stil = stiller.uygula(ctx, tarif.stil ?? null, { ozne: oz, atmosfer: atm, donusum: don, donusumAd: dAd });
  return {
    duration: sure,
    parcalar: parcaSecimi(tarif),
    renderAt(t) {
      const yerel = t - bas;
      kam.uygula(camera, yerel, sure);
      atm.guncelle(t);
      don.guncelle(yerel);
      if (stil?.guncelle) stil.guncelle(yerel);
    },
  };
}
