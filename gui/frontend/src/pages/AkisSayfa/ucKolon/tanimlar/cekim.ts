import type { ShotItem } from '../../../../types';
import type { KolonSatiri, KolonTanimi } from '../kolonTipleri';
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

function planSatiri(v: KolonVerisi, s: ShotItem): KolonSatiri {
  const temel = { id: `plan:${s.id}`, etiket: s.id, planId: s.id, bolum: 'Planlar' };
  if (!s.keyframe) return { ...temel, durum: 'eksik', deger: 'keyframe yok' };
  const goz = gozDenetimi(v, s);
  if (goz === 'bayat') return { ...temel, durum: 'uyari', deger: 'göz denetimi bayat: kare onaydan sonra değişti' };
  if (goz === 'eksik') return { ...temel, durum: 'uyari', deger: 'göz denetimi eksik' };
  if (goz === 'ok') return { ...temel, durum: 'ok', deger: 'keyframe ve göz denetimi tamam' };
  return { ...temel, durum: 'bilgi', deger: 'keyframe var' };
}

function donenSatirlari(v: KolonVerisi): KolonSatiri[] {
  return yenidenCekilecekler(v.dailies).map((id) => ({
    id: `donen:${id}`, etiket: id, planId: id, durum: 'uyari', deger: "seçili take yok, RED'li take var", bolum: "Dailies'ten dönenler",
  }));
}

function pickupSatirlari(v: KolonVerisi): KolonSatiri[] {
  const bekleyen = bekleyenPickuplar(v.pickup);
  if (bekleyen.length === 0) return [];
  const satirlar: KolonSatiri[] = bekleyen.map((p) => ({
    id: `pickup:${p.pickup_id}`, etiket: p.kaynak_shot, planId: p.kaynak_shot, durum: 'bilgi',
    deger: `${p.coverage_turu} · ${p.durum === 'acik' ? 'açık' : 'planlandı'}${p.gerekce ? ` · ${p.gerekce}` : ''}`, bolum: 'Bekleyen pickup',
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

/** 7 Çekim: sol planlar + Dailies'ten dönenler + bekleyen pickup; sağ Dailies için plan başına take; eylem → 8 Dailies. */
export function cekimKolonlari(v: KolonVerisi): KolonTanimi {
  const toplam = Object.values(planTakeSayisi(v.dailies)).reduce((a, b) => a + b, 0);
  return {
    sol: {
      baslik: 'Çekime girecekler',
      satirlar: [...planlar(v).map((s) => planSatiri(v, s)), ...donenSatirlari(v), ...pickupSatirlari(v)],
      bos: 'Plan listesi yok: önce Niyet & Storyboard adımında planları hazırlayın.',
    },
    sag: {
      baslik: toplam > 0 ? `Plan başına take (toplam ${toplam})` : 'Plan başına take',
      satirlar: sagSatirlari(v),
      bos: 'Bu adımdan henüz çıktı yok.',
    },
    eylem: {
      metin: 'Devam → 8 Dailies', tur: 'devam', hedefId: 'dailies',
      devreDisi: toplam === 0, neden: toplam === 0 ? 'Henüz take yok' : null,
    },
  };
}
