import type { ShotItem } from '../../../../types';
import { devamEylemi, sayimUyarisi } from '../eylemler';
import type { KolonBaglami, KolonSatiri, KolonTanimi } from '../kolonTipleri';
import { coverageAdi, pickupDurumAdi } from '../pickupEtiketleri';
import { bekleyenPickuplar, planTakeSayisi, yenidenCekilecekler } from '../planHesaplari';
import type { KolonVerisi } from '../useKolonVerisi';

export const PICKUP_BILGI = "Bekleyen pickup'lar bir sonraki çekim koşusuna sunucu tarafından eklenir.";

function planlar(v: KolonVerisi): ShotItem[] {
  return Array.isArray(v.storyboard?.shots) ? v.storyboard.shots : [];
}

/** Göz denetimi durumu: önce `GET /approvals`, yoksa tahtaya gömülü onay, yoksa planın kendi alanı. */
function gozDenetimi(v: KolonVerisi, s: ShotItem): string | null {
  return v.approvals?.keyframe?.[s.id] ?? v.storyboard?.approvals?.keyframe?.[s.id] ?? s.approval_status ?? null;
}

const NIYET: Record<string, string> = { ok: 'onaylı', onaysiz: 'onaysız', eksik: 'eksik', yok: 'yok', bayat: 'bayat' };

function niyetDurumu(v: KolonVerisi, id: string): string | null {
  const shots = Array.isArray(v.intent?.shots) ? v.intent.shots : [];
  return shots.find((x) => x.id === id)?.state || null;
}

/** Keyframe ve göz denetimi: durum + kısa metin. */
function kareDurumu(v: KolonVerisi, s: ShotItem): { durum: KolonSatiri['durum']; metin: string } {
  if (!s.keyframe) return { durum: 'eksik', metin: 'keyframe yok' };
  const goz = gozDenetimi(v, s);
  if (goz === 'bayat') return { durum: 'uyari', metin: 'göz denetimi bayat' };
  if (goz === 'eksik') return { durum: 'uyari', metin: 'göz denetimi eksik' };
  if (goz === 'ok') return { durum: 'ok', metin: 'keyframe ve göz denetimi tamam' };
  return { durum: 'bilgi', metin: 'keyframe var' };
}

function planSatiri(v: KolonVerisi, s: ShotItem): KolonSatiri {
  const kare = kareDurumu(v, s);
  const niyet = niyetDurumu(v, s.id);
  const niyetSorunlu = niyet !== null && niyet !== 'ok';
  const durum = kare.durum !== 'eksik' && niyetSorunlu ? 'uyari' : kare.durum;
  const deger = niyet ? `${kare.metin} · niyet ${NIYET[niyet] ?? niyet}` : kare.metin;
  return { id: `plan:${s.id}`, etiket: s.id, planId: s.id, bolum: 'Planlar', durum, deger };
}

export const SEED_BILGI = "Aynı seed ile koşu \"var, atlandı\" der: yeni seed önerisi plan çekmecesinde, değeri Çekim'in seed alanına siz girersiniz.";

function donenSatirlari(v: KolonVerisi): KolonSatiri[] {
  const donen = yenidenCekilecekler(v.dailies);
  if (donen.length === 0) return [];
  const satirlar: KolonSatiri[] = donen.map((id) => ({
    id: `donen:${id}`, etiket: id, planId: id, durum: 'uyari', deger: "seçili take yok, RED'li take var", bolum: "Dailies'ten dönenler",
  }));
  return [...satirlar, { id: 'donen:bilgi', etiket: SEED_BILGI, durum: 'bilgi', bolum: "Dailies'ten dönenler" }];
}

function pickupSatirlari(v: KolonVerisi): KolonSatiri[] {
  const bekleyen = bekleyenPickuplar(v.pickup);
  if (bekleyen.length === 0) return [];
  const satirlar: KolonSatiri[] = bekleyen.map((p) => ({
    id: `pickup:${p.pickup_id}`, etiket: p.kaynak_shot, planId: p.kaynak_shot, durum: 'bilgi',
    deger: `${coverageAdi(p.coverage_turu)} · ${pickupDurumAdi(p.durum)}${p.gerekce ? ` · ${p.gerekce}` : ''}`, bolum: 'Bekleyen pickup',
  }));
  return [...satirlar, { id: 'pickup:bilgi', etiket: PICKUP_BILGI, durum: 'bilgi', bolum: 'Bekleyen pickup' }];
}

function sagSatirlari(v: KolonVerisi): KolonSatiri[] {
  const sayilar = planTakeSayisi(v.dailies);
  const kimlikler = planlar(v).map((s) => s.id);
  const ekler = Object.keys(sayilar).filter((id) => !kimlikler.includes(id));
  return [...kimlikler, ...ekler].map((id) => {
    const n = sayilar[id] ?? 0;
    return { id: `take:${id}`, etiket: id, planId: id, deger: n > 0 ? `${n} take` : 'take yok', durum: n > 0 ? 'ok' : 'eksik' };
  });
}

/** 7 Çekim: sol planlar + Dailies'ten dönenler + bekleyen pickup; sağ Dailies için plan başına take; eylem → sonraki adım. */
export function cekimKolonlari(v: KolonVerisi, b: KolonBaglami): KolonTanimi {
  const toplam = Object.values(planTakeSayisi(v.dailies)).reduce((a, c) => a + c, 0);
  const donenler = yenidenCekilecekler(v.dailies);
  return {
    sol: {
      baslik: 'Çekime girecekler',
      satirlar: [...planlar(v).map((s) => planSatiri(v, s)), ...donenSatirlari(v), ...pickupSatirlari(v)],
      bos: 'Plan listesi yok: önce Niyet & Storyboard adımında planları hazırlayın.',
      bosHedef: { id: 'uretim:storyboard', ad: 'Niyet & Storyboard' },
    },
    sag: {
      baslik: toplam > 0 ? `Plan başına take (toplam ${toplam})` : 'Plan başına take',
      satirlar: sagSatirlari(v),
      bos: 'Bu adımdan henüz çıktı yok.',
    },
    eylem: devamEylemi(b.ileri, sayimUyarisi(v.dailies !== undefined, b.hatalar.dailies, toplam, 'Henüz take yok', 'Take sayısı okunamadı', b.asama)),
    secim: donenler.length > 0 ? { metin: `Kuyrukta seç (${donenler.length} plan)`, planlar: donenler } : undefined,
  };
}
