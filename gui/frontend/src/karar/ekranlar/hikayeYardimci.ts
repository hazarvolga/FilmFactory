import { DURUM_ETIKET, type Durum } from '../../lib/story';

const DURUM_ROZET_SINIF: Record<string, string> = {
  onayli: 'ok',
  taslak: 'vurgu',
  bayat: 'bad',
  yok: '',
};

export async function istekJson<T>(url: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(url, {
    ...init,
    headers: {
      ...(init?.body ? { 'Content-Type': 'application/json' } : {}),
      ...init?.headers,
    },
  });
  if (resp.ok) {
    return (await resp.json()) as T;
  }
  let detail: string | null = null;
  try {
    const veri = (await resp.json()) as { detail?: unknown };
    if (typeof veri?.detail === 'string' && veri.detail.trim()) {
      detail = veri.detail.trim();
    }
  } catch {
    // JSON olmayan hata govdesi yoksayilir
  }
  throw new Error(detail || `HTTP ${resp.status}`);
}

export function durumEtiketi(durum: string | undefined): { metin: string; sinif: string } {
  const d = (durum || 'yok') as Durum;
  if (d in DURUM_ETIKET) {
    return { metin: DURUM_ETIKET[d], sinif: DURUM_ROZET_SINIF[d] ?? '' };
  }
  if (durum?.startsWith('atlandi')) {
    return { metin: 'Atlandı', sinif: 'ok' };
  }
  return { metin: durum || 'Henüz yok', sinif: '' };
}

export function perdeBasligi(perde: number | string | undefined): string {
  if (perde === undefined || perde === null || String(perde).trim() === '') {
    return 'Perde belirtilmemiş';
  }
  const metin = String(perde).trim();
  return /^\d+$/.test(metin) ? `Perde ${metin}` : metin;
}
