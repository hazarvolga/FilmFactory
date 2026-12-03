export { mediaUrl } from '../api';

export type PilotDurum =
  | 'bosta'
  | 'calisiyor'
  | 'karar_bekliyor'
  | 'duraklatildi'
  | 'hata'
  | 'bitti';

export type OlayAdi =
  | 'basla'
  | 'duraklat'
  | 'devam'
  | 'durdur'
  | 'geri_sar'
  | 'karar_ver';

export interface KayitSatiri {
  adim: string;
  ad?: string;
  soz?: string;
  kaynak?: 'yonetmen' | 'otomatik';
  metin?: string;
}

export interface Pilot {
  durum: PilotDurum;
  adim: string | null;
  karar: string | null;
  sor: string[];
  gecmis: KayitSatiri[];
  uyarilar: KayitSatiri[];
  teslim: { codec: string; boyut: string } | null;
  son_hata: string | null;
}

export interface OmurgaAdim {
  id: string;
  ad: string;
  durum: string;
  ekran: number;
  neden?: string;
}

export interface PilotYaniti {
  pilot: Pilot;
  omurga: {
    adimlar: OmurgaAdim[];
    siradaki: string | null;
    kip: 'otomatik' | 'yonetmen';
  };
  ekranlar: Record<string, string>;
  karar_verisi?: Record<string, unknown>;
}

export interface ProjeOzeti {
  slug: string;
  title?: string;
}

export async function projeleriOku(): Promise<ProjeOzeti[]> {
  const resp = await fetch('/api/projects');
  if (!resp.ok) {
    throw new Error(`HTTP ${resp.status}`);
  }
  const veri = (await resp.json()) as { projects?: ProjeOzeti[] };
  return Array.isArray(veri.projects) ? veri.projects : [];
}

export async function pilotOku(slug: string): Promise<PilotYaniti> {
  const resp = await fetch(`/api/projects/${encodeURIComponent(slug)}/pilot`);
  if (!resp.ok) {
    throw new Error(`HTTP ${resp.status}`);
  }
  return (await resp.json()) as PilotYaniti;
}

export async function olayGonder(
  slug: string,
  ad: OlayAdi,
  veri?: Record<string, unknown>,
): Promise<PilotYaniti> {
  const govde = veri !== undefined ? { ad, veri } : { ad };
  const resp = await fetch(`/api/projects/${encodeURIComponent(slug)}/pilot/olay`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(govde),
  });
  if (!resp.ok) {
    throw new Error(`HTTP ${resp.status}`);
  }
  return (await resp.json()) as PilotYaniti;
}
