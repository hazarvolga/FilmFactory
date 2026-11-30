export type SosyalKind = 'post' | 'video' | 'reel' | 'short';

export interface SosyalHazirlik {
  on_kosullar: string[];
  govde: string;
  master: string | null;
  onerilen_kind: SosyalKind | string;
}

export interface SosyalHesap {
  id: number;
  platform: string;
  ad: string;
}

export interface TaslakSonuc {
  ok: boolean;
  dry_run: boolean;
  plan?: unknown;
  taslak?: unknown;
}

export class SosyalHata extends Error {
  status: number;
  onKosullar: string[];
  constructor(status: number, mesaj: string, onKosullar: string[] = []) {
    super(mesaj);
    this.status = status;
    this.onKosullar = onKosullar;
  }
}

/** apiFetch 412'deki nesne `detail`'ini düzleştirir; burada mesaj ve ön koşullar ayrı okunur. */
export async function sosyalFetch<T>(url: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(url, { headers: { 'Content-Type': 'application/json' }, ...init });
  const text = await resp.text();
  let data: Record<string, unknown> = {};
  try {
    data = text ? JSON.parse(text) : {};
  } catch {
    data = { detail: text };
  }
  if (!resp.ok) {
    const d = data.detail;
    if (d && typeof d === 'object' && !Array.isArray(d)) {
      const o = d as { mesaj?: unknown; on_kosullar?: unknown };
      throw new SosyalHata(
        resp.status,
        String(o.mesaj || 'İstek reddedildi'),
        Array.isArray(o.on_kosullar) ? o.on_kosullar.map(String) : [],
      );
    }
    throw new SosyalHata(resp.status, String(d || resp.statusText || 'Beklenmeyen hata'));
  }
  return data as T;
}
