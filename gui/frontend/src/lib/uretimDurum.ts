import { useCallback, useEffect, useRef, useState } from 'react';
import { apiFetch } from '../api';

export type MuzikModu = 'music_first' | 'picture_first';
export type Kilit1Durum = 'yok' | 'otomatik' | 'ok' | 'bayat' | 'kaldirildi';
export type Kilit2Durum = 'yok' | 'ok' | 'bayat' | 'kaldirildi';

export interface KilitSatiri<D extends string> {
  durum: D;
  zaman: string | null;
  not: string | null;
  /** Kaydı kim yazdı: pilot önerisi (`otomatik`) eskiyince arayüz bunu söyleyebilsin; kayıt yoksa null. */
  kaynak: 'yonetmen' | 'otomatik' | null;
}

/** `GET /uretim-durum` yanıtı (spec §8). Bozuk dosyanın alanı null gelir, nedeni `hatalar`'dadır. */
export interface UretimDurum {
  muzik_modu: MuzikModu;
  muzik_modu_kayitli: boolean;
  kilit_1: KilitSatiri<Kilit1Durum> | null;
  kilit_2: KilitSatiri<Kilit2Durum> | null;
  look_dna: { var: boolean; kilitli: boolean; uyari_sayisi: number; profil?: string | null } | null;
  niyet_bayat: string[] | null;
  tahta_sayisi: number | null;
  animatik_sayisi: number | null;
  maketli_cue_sayisi: number | null;
  take_sayisi: number | null;
  klip_sayisi: number | null;
  /** K2 kesim özeti: kliplerin giriş/çıkışı biliniyorsa toplam süre (sn) ve son kurgu çıktısının adı; eski sunucuda yok. */
  kesim?: { sure_sn: number | null; cikti: string | null } | null;
  tema_bayat: string[] | null;
  miks: 'yok' | 'tamam' | 'bayat' | 'kayitsiz' | null;
  lisans: 'yok' | 'guncel' | 'eski' | null;
  hatalar: string[];
}

/** Salt okunur üretim durumu. */
export function uretimDurumGetir(slug: string): Promise<UretimDurum> {
  // Tür bilerek dönüş tipinden çıkarılır: `apiFetch<…>` sözleşme testinin çağıran adı çıkarımını şaşırtır.
  return apiFetch(`/api/projects/${encodeURIComponent(slug)}/uretim-durum`);
}

/** Brief'teki müzik modu anahtarının tıklaması. Güncel durumu döndürür. */
export function muzikModuYaz(slug: string, mod: MuzikModu): Promise<UretimDurum> {
  return apiFetch<UretimDurum>(`/api/projects/${encodeURIComponent(slug)}/muzik-modu`, {
    method: 'PUT',
    body: JSON.stringify({ mod }),
  });
}

/** Onay kaydedildi ama kilit geçmişi yazılamadıysa sunucunun uyarısı (yoksa null); arayüz bunu gösterebilir. */
export interface KilitYaniti {
  kilitUyarisi: string | null;
}

function kilitYaniti(govde: { kilit_uyarisi?: unknown } | null | undefined): KilitYaniti {
  const u = govde?.kilit_uyarisi;
  return { kilitUyarisi: typeof u === 'string' && u ? u : null };
}

/** KİLİT 2: yönetmenin kendi sözüyle picture lock (not boşsa sunucu 422 döner). */
export async function pictureLockVer(slug: string, not: string): Promise<KilitYaniti> {
  return kilitYaniti(await apiFetch<{ kilit_uyarisi?: unknown }>(`/api/projects/${encodeURIComponent(slug)}/approvals/picture-lock`, {
    method: 'POST',
    body: JSON.stringify({ note: not }),
  }));
}

/** KİLİT 2'yi kaldırır (alt adımlar eskimiş görünür). */
export async function pictureLockKaldir(slug: string): Promise<KilitYaniti> {
  return kilitYaniti(await apiFetch<{ kilit_uyarisi?: unknown }>(`/api/projects/${encodeURIComponent(slug)}/approvals/picture-lock`, { method: 'DELETE' }));
}

/** KİLİT 1'i (storyboard onayını) kaldırır. */
export async function storyboardOnayiKaldir(slug: string): Promise<void> {
  await apiFetch<unknown>(`/api/projects/${encodeURIComponent(slug)}/approvals/storyboard`, { method: 'DELETE' });
}

/** KİLİT 1: mevcut storyboard onay ucu, yönetmenin kendi sözüyle. */
export async function storyboardOnayiVer(slug: string, not: string): Promise<KilitYaniti> {
  return kilitYaniti(await apiFetch<{ kilit_uyarisi?: unknown }>(`/api/projects/${encodeURIComponent(slug)}/approvals/storyboard`, {
    method: 'POST',
    body: JSON.stringify({ note: not }),
  }));
}

/**
 * Üretim durumu verisi: açılışta, slug ya da `tick` değişince ve `yenile()` ile çekilir.
 * Hata: önceki veri korunur, hata dolar. Eski slug/istek yanıtları ve unmount sonrası güncellemeler yok sayılır.
 */
export function useUretimDurum(slug: string, tick: number): { veri: UretimDurum | null; hata: string | null; yenile: () => Promise<void> } {
  const [veri, setVeri] = useState<UretimDurum | null>(null);
  const [hata, setHata] = useState<string | null>(null);
  const sira = useRef(0);

  const yenile = useCallback(async () => {
    const benim = ++sira.current;
    try {
      const v = await uretimDurumGetir(slug);
      if (benim !== sira.current) return;
      setVeri(v);
      setHata(null);
    } catch (e: unknown) {
      if (benim !== sira.current) return;
      setHata(e instanceof Error ? e.message : 'Üretim durumu yüklenemedi');
    }
  }, [slug]);

  useEffect(() => {
    setVeri(null);
    setHata(null);
  }, [slug]);

  useEffect(() => {
    void yenile();
  }, [yenile, tick]);

  useEffect(() => () => { sira.current += 1; }, []);

  return { veri, hata, yenile };
}
