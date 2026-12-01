import { apiFetch } from '../../../api';
import type { DailiesData, PickupKaydi } from '../../../types';

export interface EkCekimGirdisi {
  kaynak_shot: string;
  coverage_turu: string;
  gerekce: string;
  oncelik: string;
  hedef_sure_s: number;
}

/** "Yeniden çek" için RED yapılacak take'ler: planın SECILDI olmayan ve zaten RED olmayan take'leri (spec R11). */
export function redYapilacaklar(dailies: DailiesData, planId: string): string[] {
  const grup = (Array.isArray(dailies?.groups) ? dailies.groups : []).find((g) => g.shot_id === planId);
  const takeler = Array.isArray(grup?.takes) ? grup.takes : [];
  return takeler.filter((t) => (t.karar ?? '').toUpperCase() !== 'SECILDI' && (t.karar ?? '').toUpperCase() !== 'RED').map((t) => t.take);
}

export interface YenidenCekSonucu {
  /** RED yazılan take'ler. */
  yapilan: string[];
  /** Yazılamayanlar ve sunucu metni. */
  hatalar: { take: string; mesaj: string }[];
  /** Son başarılı yanıtın `dailies`'i (hiçbiri yazılmadıysa null). */
  dailies: DailiesData | null;
}

/**
 * Take'leri sırayla mevcut oy ucuyla RED yapar (yeni kayıt yok). Bir take başarısız olsa da kalanlar denenir;
 * sonuç hangilerinin yazıldığını ve hangilerinin kaldığını söyler. Çekim başlatmaz.
 */
export async function yenidenCekIste(slug: string, takeler: string[], ilerleme?: (yapilan: number, toplam: number) => void): Promise<YenidenCekSonucu> {
  const s = encodeURIComponent(slug);
  let sonuc: YenidenCekSonucu = { yapilan: [], hatalar: [], dailies: null };
  for (const [i, take] of takeler.entries()) {
    ilerleme?.(i + 1, takeler.length);
    try {
      const res = await apiFetch<{ dailies: DailiesData }>(`/api/projects/${s}/dailies/${encodeURIComponent(take)}/vote`, {
        method: 'PATCH', body: JSON.stringify({ karar: 'RED' }),
      });
      sonuc = { ...sonuc, yapilan: [...sonuc.yapilan, take], dailies: res.dailies ?? sonuc.dailies };
    } catch (e: unknown) {
      sonuc = { ...sonuc, hatalar: [...sonuc.hatalar, { take, mesaj: e instanceof Error ? e.message : String(e) }] };
    }
  }
  return sonuc;
}

/** Mevcut pickup ucu: bir sonraki çekim koşusuna sunucu kendiliğinden ekler. */
export async function ekCekimIste(slug: string, girdi: EkCekimGirdisi): Promise<PickupKaydi> {
  const res = await apiFetch<{ pickup: PickupKaydi }>(`/api/projects/${encodeURIComponent(slug)}/pickup`, {
    method: 'POST', body: JSON.stringify(girdi),
  });
  return res.pickup;
}

/** Kurtarma planı deneme 1 (salt okunur uç; yalnız seed değişir): önerilen seed ya da null. Değer yazılmaz. */
export async function seedOnerisi(slug: string, planId: string): Promise<string | null> {
  const res = await apiFetch<{ plan?: { degisen_alan?: string | null; yeni?: unknown } }>(`/api/projects/${encodeURIComponent(slug)}/kurtarma/plan`, {
    method: 'POST', body: JSON.stringify({ shot_id: planId, hata_sinifi: 'kalite', deneme_no: 1 }),
  });
  const plan = res.plan;
  if (!plan || plan.degisen_alan !== 'seed' || plan.yeni === null || plan.yeni === undefined) return null;
  return String(plan.yeni);
}
