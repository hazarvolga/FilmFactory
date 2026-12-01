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

/**
 * Take'leri sırayla mevcut oy ucuyla RED yapar (yeni kayıt yok); son yanıtın `dailies`'ini döndürür.
 * Çekim başlatmaz: plan, `GET /dailies`'ten türetilen "Dailies'ten dönenler" listesine düşer.
 */
export async function yenidenCekIste(slug: string, takeler: string[]): Promise<DailiesData> {
  const s = encodeURIComponent(slug);
  let son: DailiesData | null = null;
  for (const take of takeler) {
    const res = await apiFetch<{ dailies: DailiesData }>(`/api/projects/${s}/dailies/${encodeURIComponent(take)}/vote`, {
      method: 'PATCH', body: JSON.stringify({ karar: 'RED' }),
    });
    son = res.dailies;
  }
  if (!son) throw new Error('RED yapılacak take yok');
  return son;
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
