import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { apiFetch } from '../api';

export type SayfaDurum = 'yapildi' | 'bekleniyor' | 'eskimis' | 'sirada';

export interface SayfaAdim {
  id: string;
  ad: string;
  aciklama: string;
  durum: SayfaDurum;
  ozet: string;
  bagli_adimlar: string[];
  sert_kapi: boolean;
  kilit: 'sirali' | 'acik';
  hedef: unknown;
  eylem: unknown;
  onay: unknown;
}

export interface AkisKilitKaydi { adim: string | null; acik: boolean; neden: string; zaman: string }

export interface AkisSayfa {
  adimlar: SayfaAdim[];
  simdi: string | null;
  toplam: number;
  yapilan: number;
  kilit: { tumu_acik: boolean; kayitlar: AkisKilitKaydi[] };
  /** Rehber bitince gidilecek üretim ekranı (sunucu hesaplar); eski sunucu göndermeyebilir. */
  sonraki_ekran?: { sekme: string; ad: string };
  /** Brief'teki "- Tür:" değeri (Fragman, Kısa film...); satır yoksa null, eski sunucuda alan yok. */
  film_tur?: string | null;
}

const ETIKETLER: Record<SayfaDurum, string> = {
  yapildi: 'Yapıldı',
  bekleniyor: 'Sizden bekleniyor',
  eskimis: 'Eskimiş',
  sirada: 'Sırada',
};

export function sayfaDurumEtiketi(d: SayfaDurum): string {
  return ETIKETLER[d];
}

/** Adım durumlarının ekrandaki etiketleri ("Yapıldı", "Sırada"…): özetlerde önek olarak tanınır. */
export const SAYFA_DURUM_ETIKETLERI: ReadonlySet<string> = new Set(Object.values(ETIKETLER));

const yol = (slug: string, uc: string) => `/api/projects/${encodeURIComponent(slug)}/${uc}`;

/** Sıra kilidini açar/kapatır (adim null = tüm adımlar). Güncel sayfayı döndürür. */
export function akisKilitYaz(slug: string, adim: string | null, acik: boolean, neden: string): Promise<AkisSayfa> {
  return apiFetch<AkisSayfa>(yol(slug, 'akis-kilit'), { method: 'PUT', body: JSON.stringify({ adim, acik, neden }) });
}

/** Adımın kilidini geri kapatır (acik=false, sabit gerekçe). Güncel sayfayı döndürür. */
export function akisKilitKapat(slug: string, adim: string): Promise<AkisSayfa> {
  return akisKilitYaz(slug, adim, false, 'Kilit geri kapatıldı');
}

/** Tüm kilit kayıtlarını temizler (sıra kilidi yeniden uygulanır). Güncel sayfayı döndürür. */
export function akisKilitTemizle(slug: string): Promise<AkisSayfa> {
  return apiFetch<AkisSayfa>(yol(slug, 'akis-kilit/temizle'), { method: 'POST' });
}

/** Onay kutusu: senaryo her zaman; gorsel_kurallar yalnız iş akışında `onay: true` ise. */
export function onayGerekli(adim: Pick<SayfaAdim, 'id' | 'onay'>): boolean {
  return adim.id === 'senaryo' || (adim.id === 'gorsel_kurallar' && adim.onay === true);
}

/** Yönetmen onayını kaydeder; not boş olabilir (sunucuda "not yok" olarak kalır). */
export async function akisOnayVer(slug: string, adim: string, not: string): Promise<void> {
  if (adim === 'gorsel_kurallar') {
    await apiFetch<unknown>(yol(slug, 'akis/onay'), { method: 'POST', body: JSON.stringify({ adim, not_: not }) });
  } else if (adim === 'senaryo') {
    await apiFetch<unknown>(yol(slug, 'story/senaryo/approve'), { method: 'POST', body: JSON.stringify({ not_: not }) });
  } else {
    throw new Error(`Bu adım için onay ucu yok: ${adim}`);
  }
}

/** Onayı geri alır (adım yeniden sizden beklenir). Yalnız `gorsel_kurallar`: senaryo için arka uçta karşılığı yok. */
export async function akisOnayGeriAl(slug: string, adim: string): Promise<void> {
  if (adim !== 'gorsel_kurallar') throw new Error(`Bu adım için onay geri alma ucu yok: ${adim}`);
  await apiFetch<unknown>(yol(slug, `akis/onay/${encodeURIComponent(adim)}`), { method: 'DELETE' });
}

const ARALIK_MS = 5000;

/** Aralığı temizler: sonlu ve pozitif değilse null; 5000'in altı 5000'e yükseltilir. */
function aralikTemizle(ham: number | null | undefined): number | null {
  if (typeof ham !== 'number' || !Number.isFinite(ham) || ham <= 0) return null;
  return Math.max(ARALIK_MS, ham);
}

export interface AkisSayfaSecenek {
  /** Canlı yenileme aralığı (ms); 5000'in altı 5000'e yükseltilir. null/yok/sonsuz/NaN/≤0 = zamanlayıcı yok. */
  aralikMs?: number | null;
}

/**
 * Akış sayfası verisi. Canlılık: açılışta/slug değişince, yenile() ile, pencere odağı ve
 * sekme görünür olunca çekilir; `aralikMs` verilirse ayrıca belge görünürken aralıklı yoklanır.
 * Kısma: iki istek başlangıcı arasında en az 5 sn. Aralık içindeki çağrılar tek bir "sondaki"
 * çağrıya birleştirilir (pencere bitiminde çalışır); yenile() o isteğin bitiminde çekilen veriyle (hata/eski nesil: null) çözülür; çağrının çözdüğü veri her zaman çağrıdan sonra başlayan istekten gelir.
 * Hata: önceki veri korunur, hata dolar. Eski slug yanıtları ve unmount sonrası güncellemeler yok sayılır.
 * Sıra: her istek başlarken sıra numarası alır; daha yeni bir istek ya da uygula() verisi uygulanmışsa
 * geç dönen yanıt yok sayılır ve yenile() null ile çözülür. uygula(): eylem sonucunu en yeni veri yapar
 * ve hatayı temizler; başka bir slug neslinden kalan (eski render'a ait) uygula() çağrısı yok sayılır.
 */
export function useAkisSayfa(slug: string, secenek?: AkisSayfaSecenek): { veri: AkisSayfa | null; yukleniyor: boolean; hata: string | null; yenile: () => Promise<AkisSayfa | null>; uygula: (v: AkisSayfa) => void } {
  const aralikMs = aralikTemizle(secenek?.aralikMs);
  const [veri, setVeri] = useState<AkisSayfa | null>(null);
  const [yukleniyor, setYukleniyor] = useState(true);
  const [hata, setHata] = useState<string | null>(null);
  const nesil = useRef(0);
  const sira = useRef(0);
  const uygulanan = useRef(0);
  const sonBaslama = useRef(-Infinity);
  const zamanlayici = useRef<ReturnType<typeof setTimeout> | null>(null);
  const bekleyen = useRef<{ sonuc: Promise<AkisSayfa | null>; coz: (v: AkisSayfa | null) => void } | null>(null);

  const getir = useCallback(async (s: string, n: number): Promise<AkisSayfa | null> => {
    sonBaslama.current = Date.now();
    const benim = ++sira.current;
    try {
      const v = await apiFetch<AkisSayfa>(yol(s, 'akis-sayfa'));
      if (n !== nesil.current || benim < uygulanan.current) return null;
      uygulanan.current = benim;
      setVeri(v);
      setHata(null);
      return v;
    } catch (e: unknown) {
      if (n !== nesil.current || benim < uygulanan.current) return null;
      setHata(e instanceof Error ? e.message : 'Akış yüklenemedi');
      return null;
    } finally {
      if (n === nesil.current) setYukleniyor(false);
    }
  }, []);

  const iptal = useCallback(() => {
    if (zamanlayici.current) clearTimeout(zamanlayici.current);
    zamanlayici.current = null;
    bekleyen.current?.coz(null);
    bekleyen.current = null;
  }, []);

  const yenile = useCallback((): Promise<AkisSayfa | null> => {
    const n = nesil.current;
    const kalan = ARALIK_MS - (Date.now() - sonBaslama.current);
    if (kalan <= 0) return getir(slug, n);
    if (bekleyen.current) return bekleyen.current.sonuc;
    let coz: (v: AkisSayfa | null) => void = () => {};
    const sonuc = new Promise<AkisSayfa | null>((r) => { coz = r; });
    bekleyen.current = { sonuc, coz };
    zamanlayici.current = setTimeout(() => {
      zamanlayici.current = null;
      bekleyen.current = null;
      if (n !== nesil.current) { coz(null); return; }
      void getir(slug, n).then(coz);
    }, kalan);
    return sonuc;
  }, [slug, getir]);

  // Her slug nesli için yeni bir jeton; uygula() yalnız kendi nesli etkinken çalışır.
  const jeton = useMemo(() => ({ slug }), [slug]);
  const etkinJeton = useRef<{ slug: string } | null>(jeton);
  const uygula = useCallback((v: AkisSayfa) => {
    if (etkinJeton.current !== jeton) return;
    uygulanan.current = ++sira.current;
    setVeri(v);
    setHata(null);
  }, [jeton]);

  useEffect(() => {
    etkinJeton.current = jeton;
    nesil.current += 1;
    sonBaslama.current = -Infinity;
    setVeri(null);
    setHata(null);
    setYukleniyor(true);
    void getir(slug, nesil.current);
    return () => { nesil.current += 1; etkinJeton.current = null; iptal(); };
  }, [slug, jeton, getir, iptal]);

  useEffect(() => {
    const odak = () => { void yenile(); };
    const gorunur = () => { if (document.visibilityState === 'visible') void yenile(); };
    window.addEventListener('focus', odak);
    document.addEventListener('visibilitychange', gorunur);
    return () => {
      window.removeEventListener('focus', odak);
      document.removeEventListener('visibilitychange', gorunur);
    };
  }, [yenile]);

  useEffect(() => {
    if (aralikMs === null) return undefined;
    const kimlik = setInterval(() => {
      if (document.visibilityState !== 'hidden') void yenile();
    }, aralikMs);
    return () => clearInterval(kimlik);
  }, [aralikMs, yenile]);

  return { veri, yukleniyor, hata, yenile, uygula };
}
