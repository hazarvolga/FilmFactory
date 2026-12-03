import { useCallback, useEffect, useRef, useState, type JSX } from 'react';
import { CastGallery } from '../../components/cast/CastGallery';
import { Blender3DPanel } from '../../components/actions/Blender3DPanel';
import { locationIds } from '../../lib/continuityIds';
import { ContinuitySuggest } from '../../components/ContinuitySuggest';
import { type CastData, type CastGroup, type Json } from '../../lib/cast';
import { RuleCards } from '../../components/cast/RuleCards';
import { EskiUyum } from '../eskiUyum';
import { HicGorunmesinKarti } from './HicGorunmesinKarti';

export interface EkranBilesenProps {
  slug: string;
  onDegisti?: () => void;
}

/** Zincirin bir halkasının sonucu (öneri istendiğinde). */
export interface OneriSonucu {
  ok: boolean;
  adet: number;
  hata?: string;
}

export interface KimlikApi {
  /** continuity/draft önerisinden YALNIZ yeni kimlikleri taslağa ekler; var olan ve kilitli kayıtlara dokunmaz, kaydetmez. */
  oneriIste: () => Promise<OneriSonucu>;
}

export const KIMLIK_GRUPLARI: readonly CastGroup[] = ['characters', 'locations', 'objects', 'time_of_day'];

const GRUPLAR: { id: CastGroup; etiket: string; ekleEtiket: string; ornek: string }[] = [
  { id: 'characters', etiket: 'Karakterler', ekleEtiket: 'Yeni karakter', ornek: 'Yaşlı balıkçı' },
  { id: 'locations', etiket: 'Mekânlar', ekleEtiket: 'Yeni mekân', ornek: 'Gece istasyonu' },
  { id: 'objects', etiket: 'Nesneler', ekleEtiket: 'Yeni nesne', ornek: 'Pirinç fener' },
  { id: 'time_of_day', etiket: 'Işık / Zaman', ekleEtiket: 'Yeni ışık / zaman', ornek: 'Sisli şafak' },
];

async function istekJson<T>(url: string, init?: RequestInit): Promise<T> {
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

function grupHaritasi(continuity: Json, grup: CastGroup): Json {
  const raw = continuity[grup];
  return raw && typeof raw === 'object' && !Array.isArray(raw) ? (raw as Json) : {};
}

export function KimliklerEkrani({ slug, onDegisti, grup, onKirli, onSayilar, onHazir, yenileAnahtari = 0, hasBrief = true, onBriefeGit, gorunum }: EkranBilesenProps & {
  /** Look'un süreklilik bölümleri: kimlik galerisi yerine olmasın listesi ya da çekim kural kartları. */
  gorunum?: 'yasak' | 'kurallar';
  /** Brief'te kimlik önerisi için yeterli bilgi var mı (eski öneri paneli buna göre yönlendirir). */
  hasBrief?: boolean;
  onBriefeGit?: () => void;
  /** Dışarıda (Hikâye > Kontroller) sürekliliğe öğe eklenince artar: kaydedilmemiş değişiklik yoksa yeniden okunur. */
  yenileAnahtari?: number;
  /** Verilirse grup dışarıdan (Hikâye sekmeleri) seçilir ve iç sekme şeridi gizlenir. */
  grup?: CastGroup;
  onKirli?: (kirli: boolean) => void;
  onSayilar?: (sayilar: Record<CastGroup, number>) => void;
  onHazir?: (api: KimlikApi) => void;
}): JSX.Element {
  const base = `/api/projects/${encodeURIComponent(slug)}`;
  const [icSekme, setSekme] = useState<CastGroup>('characters');
  const sekme = grup ?? icSekme;
  const [continuity, setContinuity] = useState<Json>({});
  const [kayitli, setKayitli] = useState<Json>({});
  const [taslakIdler, setTaslakIdler] = useState<ReadonlySet<string>>(new Set());
  const [oneriUyari, setOneriUyari] = useState<string[]>([]);
  const [cast, setCast] = useState<CastData | null>(null);
  const [yukleniyor, setYukleniyor] = useState(true);
  const [mesgul, setMesgul] = useState<string | null>(null);
  const [hata, setHata] = useState<string | null>(null);
  const [bildirim, setBildirim] = useState<string | null>(null);

  const yukle = useCallback(async () => {
    setYukleniyor(true);
    setHata(null);
    try {
      const [contRes, castRes] = await Promise.all([
        istekJson<{ continuity: Json }>(`${base}/continuity`),
        istekJson<CastData>(`${base}/cast`),
      ]);
      setContinuity(contRes.continuity ?? {});
      setKayitli(contRes.continuity ?? {});
      setTaslakIdler(new Set());
      setCast(castRes);
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Kimlik verileri okunamadı');
    } finally {
      setYukleniyor(false);
    }
  }, [base]);

  useEffect(() => {
    void yukle();
  }, [yukle]);

  const sureklilikKaydet = async (
    guncel: Json,
    anahtar: string,
    mesaj: string,
  ): Promise<boolean> => {
    setMesgul(anahtar);
    setHata(null);
    setBildirim(null);
    try {
      const res = await istekJson<{ continuity: Json }>(`${base}/continuity`, {
        method: 'PUT',
        body: JSON.stringify({ continuity: guncel }),
      });
      setContinuity(res.continuity ?? guncel);
      setKayitli(res.continuity ?? guncel);
      setTaslakIdler(new Set());
      const castRes = await istekJson<CastData>(`${base}/cast`);
      setCast(castRes);
      setBildirim(mesaj);
      onDegisti?.();
      return true;
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Kimlik kaydedilemedi');
      return false;
    } finally {
      setMesgul(null);
    }
  };

  const sonContinuity = useRef(continuity);
  sonContinuity.current = continuity;
  const kirli = JSON.stringify(continuity) !== JSON.stringify(kayitli);
  useEffect(() => { onKirli?.(kirli || mesgul !== null); }, [kirli, mesgul, onKirli]);
  const kirliRef = useRef(kirli);
  kirliRef.current = kirli;
  useEffect(() => {
    // Dışarıda eklenen öğe: yönetmenin kaydedilmemiş düzenlemesi varsa ezilmez (o kayıtla birlikte yazılır).
    if (yenileAnahtari > 0 && !kirliRef.current) void yukle();
  }, [yenileAnahtari, yukle]);
  useEffect(() => {
    onSayilar?.(Object.fromEntries(
      KIMLIK_GRUPLARI.map((g) => [g, Object.keys(grupHaritasi(continuity, g)).length]),
    ) as Record<CastGroup, number>);
  }, [continuity, onSayilar]);

  const oneriIste = useCallback(async (): Promise<OneriSonucu> => {
    setMesgul('oneri');
    setHata(null);
    setBildirim(null);
    try {
      const res = await istekJson<{ oneri?: Json; uyarilar?: string[] }>(`${base}/continuity/draft`, { method: 'POST' });
      const oneri = res.oneri ?? {};
      const eklenen: string[] = [];
      // Model çağrısı sürerken yapılan düzenlemeler ezilmesin: öneri en güncel duruma eklenir.
      let sonraki: Json = sonContinuity.current;
      for (const g of KIMLIK_GRUPLARI) {
        const mevcut = grupHaritasi(sonraki, g);
        const yeniler = Object.entries(grupHaritasi(oneri, g)).filter(([id]) => !(id in mevcut));
        if (!yeniler.length) continue;
        yeniler.forEach(([id]) => eklenen.push(`${g}:${id}`));
        sonraki = { ...sonraki, [g]: { ...mevcut, ...Object.fromEntries(yeniler) } };
      }
      setContinuity(sonraki);
      setTaslakIdler((t) => new Set([...t, ...eklenen]));
      setOneriUyari(res.uyarilar ?? []);
      setBildirim(eklenen.length
        ? `${eklenen.length} kimlik önerildi. Kontrol edip "Kimlikleri kaydet" deyin.`
        : 'Yeni kimlik önerisi çıkmadı; var olan kimliklere dokunulmadı.');
      return { ok: true, adet: eklenen.length };
    } catch (err: unknown) {
      const neden = err instanceof Error ? err.message : 'Kimlik önerisi hazırlanamadı';
      setHata(neden);
      return { ok: false, adet: 0, hata: neden };
    } finally {
      setMesgul(null);
    }
  }, [base]);

  const hazirBildirildi = useRef(false);
  useEffect(() => {
    if (!cast || hazirBildirildi.current) return;
    hazirBildirildi.current = true;
    onHazir?.({ oneriIste });
  }, [cast, onHazir, oneriIste]);

  /** Eski galeri değişikliği hemen ardından kaydedebilir: son durum ref'e anında yazılır. */
  const emit = useCallback((next: Json) => {
    sonContinuity.current = next;
    setContinuity(next);
  }, []);
  const galeriKaydet = useCallback(
    () => sureklilikKaydet(sonContinuity.current, 'galeri', 'Kimlikler kaydedildi.'),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [base],
  );
  const [autoToken, setAutoToken] = useState(0);
  const [hamMetin, setHamMetin] = useState<string | null>(null);
  const [hamHata, setHamHata] = useState<string | null>(null);
  const hamUygula = () => {
    if (hamMetin === null) return;
    try {
      const v = JSON.parse(hamMetin) as unknown;
      if (!v || typeof v !== 'object' || Array.isArray(v)) throw new Error('Kök bir nesne olmalı.');
      emit(v as Json);
      setHamMetin(null);
      setHamHata(null);
    } catch (err: unknown) {
      setHamHata(err instanceof Error ? `JSON okunamadı: ${err.message}` : 'JSON okunamadı');
    }
  };

  if (yukleniyor && !cast) {
    return (
      <div className="card">
        <p className="muted">Kimlikler yükleniyor...</p>
      </div>
    );
  }

  return (
    <section className="studyo-bolum" aria-label="Kimlikler çalışma ekranı">
      <div className="panel-baslik">
        {gorunum ? <strong>{gorunum === 'yasak' ? 'Hiç görünmemesi gerekenler' : 'Çekim dili ve kare denetimi'}</strong> : grup ? <strong>{GRUPLAR.find((g) => g.id === grup)?.etiket}</strong> : <div className="sekme-seridi" role="tablist" aria-label="Kimlik grupları">
          {GRUPLAR.map((g) => {
            const adet = Object.keys(grupHaritasi(continuity, g.id)).length;
            return (
              <button
                key={g.id}
                type="button"
                role="tab"
                aria-selected={sekme === g.id}
                className={`nav-sekme${sekme === g.id ? ' aktif' : ''}`}
                onClick={() => setSekme(g.id)}
              >
                {g.etiket} ({adet})
              </button>
            );
          })}
        </div>}
        <button
          type="button"
          className="btn small"
          disabled={yukleniyor || mesgul !== null || kirli}
          onClick={() => void yukle()}
        >
          Yenile
        </button>
      </div>

      {hata && (
        <div className="uyari-kutu bad-kutu" role="alert">
          {hata}
        </div>
      )}
      {bildirim && (
        <div className="uyari-kutu ok-kutu" role="status">
          {bildirim}
        </div>
      )}
      {oneriUyari.length > 0 && <ul className="muted">{oneriUyari.map((u) => <li key={u}>{u}</li>)}</ul>}
      {kirli && (
        <div className="uyari-kutu row">
          <span style={{ flex: 1 }}>Kaydedilmemiş kimlik değişiklikleri var (dört grubun hepsi birlikte kaydedilir).</span>
          <button type="button" className="btn main small" disabled={mesgul !== null}
            onClick={() => void sureklilikKaydet(continuity, 'hepsi', 'Kimlikler kaydedildi.')}>
            {mesgul === 'hepsi' ? 'Kaydediliyor...' : 'Kimlikleri kaydet'}
          </button>
        </div>
      )}

      {gorunum === 'yasak' ? (
        <EskiUyum>
          <HicGorunmesinKarti slug={slug} continuity={continuity} sonContinuity={() => sonContinuity.current} emit={emit} onHata={setHata} />
        </EskiUyum>
      ) : gorunum === 'kurallar' ? (
        <EskiUyum>
          <RuleCards slug={slug} data={continuity} emit={emit} notify={setBildirim} />
        </EskiUyum>
      ) : (
      <EskiUyum>
        <ContinuitySuggest slug={slug} data={continuity} onApply={emit} notify={setBildirim} hasBrief={hasBrief}
          onGoBrief={() => onBriefeGit?.()} onAcceptAll={() => setAutoToken((n) => n + 1)} yalnizKimlikler />
        <CastGallery slug={slug} data={continuity} emit={emit} notify={setBildirim} onSave={galeriKaydet} onReload={yukle}
          autoToken={autoToken} tab={sekme} taslakIdler={taslakIdler} enDuzenle />
        {sekme === 'locations' && (
          <Blender3DPanel slug={slug} locations={locationIds(JSON.stringify(continuity))} notify={setBildirim} />
        )}
      </EskiUyum>
      )}

      <details className="card" onToggle={(e) => { if (e.currentTarget.open) setHamMetin(JSON.stringify(continuity, null, 2)); }}>
        <summary>Ham continuity.json (gelişmiş)</summary>
        {hamMetin !== null && (
          <>
            <textarea className="calisma-metin mono" rows={14} aria-label="Ham continuity.json" value={hamMetin}
              onChange={(e) => setHamMetin(e.target.value)} />
            {hamHata && <div className="uyari-kutu bad-kutu" role="alert">{hamHata}</div>}
            <div className="row">
              <button type="button" className="btn small" onClick={hamUygula}>Taslağa uygula</button>
              <span className="kucuk muted">Uygulanınca &quot;Kimlikleri kaydet&quot; ile yazılır.</span>
            </div>
          </>
        )}
      </details>
    </section>
  );
}
