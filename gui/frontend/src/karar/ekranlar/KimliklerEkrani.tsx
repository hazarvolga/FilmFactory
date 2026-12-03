import { useCallback, useEffect, useRef, useState, type FormEvent, type JSX } from 'react';
import { mediaUrl } from '../api';
import {
  enOf,
  KARAKTER_TURLERI,
  patchEntry,
  refOf,
  slugify,
  titleOf,
  trOf,
  TUR_ETIKET,
  uniqueId,
  type Candidate,
  type CastData,
  type CastGroup,
  type Json,
} from '../../lib/cast';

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

export function KimliklerEkrani({ slug, onDegisti, grup, onKirli, onSayilar, onHazir, yenileAnahtari = 0 }: EkranBilesenProps & {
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
  const [yeniAd, setYeniAd] = useState('');
  const [yeniTr, setYeniTr] = useState('');
  const [yeniEn, setYeniEn] = useState('');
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

  const ogeGuncelle = (grup: CastGroup, id: string, yama: { tr?: string; en?: string }) => {
    setContinuity((onceki) => {
      const harita = grupHaritasi(onceki, grup);
      return {
        ...onceki,
        [grup]: {
          ...harita,
          [id]: patchEntry(harita[id], yama),
        },
      };
    });
  };

  const ogeEkle = async (e: FormEvent) => {
    e.preventDefault();
    const adHam = yeniAd.trim();
    if (!adHam || mesgul !== null) return;
    const harita = grupHaritasi(continuity, sekme);
    const id = uniqueId(slugify(adHam), Object.keys(harita));
    const trMetin = yeniTr.trim() || adHam;
    const yeniKayit: Json = {
      tr: trMetin,
      ...(yeniEn.trim() ? { description: yeniEn.trim() } : {}),
    };
    const sonraki: Json = {
      ...continuity,
      [sekme]: { ...harita, [id]: yeniKayit },
    };
    const ok = await sureklilikKaydet(sonraki, 'ekle', `${id} eklendi.`);
    if (ok) {
      setYeniAd('');
      setYeniTr('');
      setYeniEn('');
    }
  };

  const ogeSil = async (grup: CastGroup, id: string) => {
    const harita = { ...grupHaritasi(continuity, grup) };
    delete harita[id];
    await sureklilikKaydet({ ...continuity, [grup]: harita }, `sil-${id}`, `${id} silindi.`);
  };

  const onizlemeUret = async (grup: CastGroup, id: string) => {
    const kayit = grupHaritasi(continuity, grup)[id];
    const tr = trOf(kayit).trim();
    const en = enOf(kayit).trim();
    if (!tr && !en) {
      setHata(`${id}: önizleme üretmek için önce Türkçe veya İngilizce tarif yazın.`);
      return;
    }
    setMesgul(`onizleme-${id}`);
    setHata(null);
    setBildirim(null);
    try {
      const res = await istekJson<{ en?: string; candidates?: Candidate[] }>(
        `${base}/cast/${grup}/${encodeURIComponent(id)}/preview`,
        {
          method: 'POST',
          body: JSON.stringify({
            tr,
            en,
            aday: 2,
            negatif: String(continuity.kacinilacaklar_en ?? ''),
          }),
        },
      );
      if (res.en && res.en !== en) {
        ogeGuncelle(grup, id, { en: res.en });
      }
      const castRes = await istekJson<CastData>(`${base}/cast`);
      setCast(castRes);
      setBildirim(`${id} için önizleme adayları üretildi.`);
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Önizleme üretilemedi');
    } finally {
      setMesgul(null);
    }
  };

  const kilitle = async (grup: CastGroup, id: string, dosya: string) => {
    setMesgul(`kilit-${id}`);
    setHata(null);
    setBildirim(null);
    try {
      await istekJson<{ ref: string | null }>(
        `${base}/cast/${grup}/${encodeURIComponent(id)}/lock`,
        {
          method: 'POST',
          body: JSON.stringify({ dosya }),
        },
      );
      await yukle();
      setBildirim(`${id} referansı kilitlendi.`);
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Referans kilitlenemedi');
    } finally {
      setMesgul(null);
    }
  };

  const kilidiAc = async (grup: CastGroup, id: string) => {
    setMesgul(`ac-${id}`);
    setHata(null);
    setBildirim(null);
    try {
      await istekJson<{ ref: null }>(
        `${base}/cast/${grup}/${encodeURIComponent(id)}/unlock`,
        { method: 'POST' },
      );
      await yukle();
      setBildirim(`${id} kilidi açıldı.`);
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Kilit açılamadı');
    } finally {
      setMesgul(null);
    }
  };

  const karakterTuruSec = async (id: string, tur: string) => {
    setMesgul(`tur-${id}`);
    setHata(null);
    setBildirim(null);
    try {
      await istekJson<{ id: string; tur: string }>(
        `${base}/cast/characters/${encodeURIComponent(id)}/kind`,
        {
          method: 'PUT',
          body: JSON.stringify({ tur }),
        },
      );
      await yukle();
      setBildirim(`${id} türü güncellendi.`);
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Karakter türü güncellenemedi');
    } finally {
      setMesgul(null);
    }
  };

  if (yukleniyor && !cast) {
    return (
      <div className="card">
        <p className="muted">Kimlikler yükleniyor...</p>
      </div>
    );
  }

  const toplamOge = GRUPLAR.reduce(
    (acc, g) => acc + Object.keys(grupHaritasi(continuity, g.id)).length,
    0,
  );
  const kilitliOge = GRUPLAR.reduce(
    (acc, g) =>
      acc +
      Object.values(grupHaritasi(continuity, g.id)).filter((v) => Boolean(refOf(v))).length,
    0,
  );

  const aktifGrupMeta = GRUPLAR.find((g) => g.id === sekme) ?? GRUPLAR[0];
  const aktifKayitlar = Object.entries(grupHaritasi(continuity, sekme));
  const castAdaylari = cast?.adaylar?.[sekme] ?? {};
  const karakterMetaHaritasi = new Map((cast?.characters ?? []).map((c) => [c.id, c]));

  return (
    <section className="studyo-bolum" aria-label="Kimlikler çalışma ekranı">
      <div className="panel-baslik">
        {grup ? <strong>{GRUPLAR.find((g) => g.id === grup)?.etiket}</strong> : <div className="sekme-seridi" role="tablist" aria-label="Kimlik grupları">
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

      <div className="stats">
        <div className="stat">
          <span className="kucuk muted">Toplam kimlik</span>
          <b>{toplamOge}</b>
        </div>
        <div className="stat">
          <span className="kucuk muted">Kilitli referans</span>
          <b className="ok">{kilitliOge}</b>
        </div>
        <div className="stat">
          <span className="kucuk muted">Referans bekleyen</span>
          <b>{Math.max(0, toplamOge - kilitliOge)}</b>
        </div>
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

      <form className="card calisma-form" onSubmit={(e) => void ogeEkle(e)}>
        <strong>{aktifGrupMeta.ekleEtiket} ekle</strong>
        <div className="grid2">
          <div>
            <label className="alan-etiket" htmlFor="kimlik-yeni-ad">
              Ad
            </label>
            <input
              id="kimlik-yeni-ad"
              className="giris"
              placeholder={`Örn. ${aktifGrupMeta.ornek}`}
              value={yeniAd}
              onChange={(e) => setYeniAd(e.target.value)}
            />
          </div>
          <div>
            <label className="alan-etiket" htmlFor="kimlik-yeni-tr">
              Türkçe tarif
            </label>
            <input
              id="kimlik-yeni-tr"
              className="giris"
              placeholder="Görsel özellikler, kıyafet, malzeme veya atmosfer"
              value={yeniTr}
              onChange={(e) => setYeniTr(e.target.value)}
            />
          </div>
        </div>
        <div>
          <label className="alan-etiket" htmlFor="kimlik-yeni-en">
            İngilizce tarif (isteğe bağlı)
          </label>
          <input
            id="kimlik-yeni-en"
            className="giris"
            placeholder="Boş bırakırsanız önizleme sırasında otomatik çevrilir"
            value={yeniEn}
            onChange={(e) => setYeniEn(e.target.value)}
          />
        </div>
        <div className="row">
          <button
            type="submit"
            className="btn main small"
            disabled={!yeniAd.trim() || mesgul !== null}
          >
            {mesgul === 'ekle' ? 'Ekleniyor...' : `${aktifGrupMeta.ekleEtiket} ekle`}
          </button>
        </div>
      </form>

      {aktifKayitlar.length === 0 ? (
        <div className="card">
          <p className="muted">Bu grupta henüz kayıtlı kimlik yok.</p>
        </div>
      ) : (
        <div className="grid2">
          {aktifKayitlar.map(([id, kayit]) => {
            const ref = refOf(kayit);
            const adaylar = castAdaylari[id] ?? [];
            const karakterMeta = sekme === 'characters' ? karakterMetaHaritasi.get(id) : undefined;
            const kartMesgul = mesgul !== null;

            return (
              <article key={id} className="card calisma-form">
                <div className="panel-baslik">
                  <div>
                    <strong>{titleOf(id, kayit)}</strong>
                    <div className="kucuk mono muted">{id}</div>
                  </div>
                  <div className="row">
                    {taslakIdler.has(`${sekme}:${id}`) && <span className="chip">Taslaktan</span>}
                    <span className={`rozet${ref ? ' ok' : ''}`}>
                      {ref ? 'Kilitli' : 'Taslak'}
                    </span>
                    <button
                      type="button"
                      className="btn small tehlike"
                      disabled={kartMesgul}
                      onClick={() => void ogeSil(sekme, id)}
                    >
                      Sil
                    </button>
                  </div>
                </div>

                {sekme === 'characters' && (
                  <div>
                    <label className="alan-etiket" htmlFor={`tur-${id}`}>
                      Karakter türü
                    </label>
                    <select
                      id={`tur-${id}`}
                      className="giris"
                      value={karakterMeta?.tur || 'insan'}
                      disabled={kartMesgul}
                      onChange={(e) => void karakterTuruSec(id, e.target.value)}
                    >
                      {KARAKTER_TURLERI.map((t) => (
                        <option key={t} value={t}>
                          {TUR_ETIKET[t] || t}
                        </option>
                      ))}
                    </select>
                  </div>
                )}

                {ref && (
                  <div className="take">
                    <img src={mediaUrl(slug, ref)} alt={`${id} kilitli referans`} />
                    <span className="tag">Kilitli referans</span>
                  </div>
                )}

                <div>
                  <label className="alan-etiket" htmlFor={`tr-${id}`}>
                    Türkçe tarif
                  </label>
                  <textarea
                    id={`tr-${id}`}
                    className="calisma-metin"
                    rows={2}
                    value={trOf(kayit)}
                    onChange={(e) => ogeGuncelle(sekme, id, { tr: e.target.value })}
                  />
                </div>

                <div>
                  <label className="alan-etiket" htmlFor={`en-${id}`}>
                    İngilizce tarif
                  </label>
                  <textarea
                    id={`en-${id}`}
                    className="calisma-metin mono"
                    rows={2}
                    value={enOf(kayit)}
                    onChange={(e) => ogeGuncelle(sekme, id, { en: e.target.value })}
                  />
                </div>

                <div className="row">
                  <button
                    type="button"
                    className="btn main small"
                    disabled={kartMesgul}
                    onClick={() =>
                      void sureklilikKaydet(continuity, `kaydet-${id}`, `${id} kaydedildi.`)
                    }
                  >
                    {mesgul === `kaydet-${id}` ? 'Kaydediliyor...' : 'Kaydet'}
                  </button>
                  <button
                    type="button"
                    className="btn small"
                    disabled={kartMesgul}
                    onClick={() => void onizlemeUret(sekme, id)}
                  >
                    {mesgul === `onizleme-${id}` ? 'Üretiliyor...' : 'Önizleme üret'}
                  </button>
                  {ref && (
                    <button
                      type="button"
                      className="btn small tehlike"
                      disabled={kartMesgul}
                      onClick={() => void kilidiAc(sekme, id)}
                    >
                      {mesgul === `ac-${id}` ? 'Açılıyor...' : 'Kilidi aç'}
                    </button>
                  )}
                </div>

                {adaylar.length > 0 && (
                  <div className="alt-kutu">
                    <span className="alan-etiket">Adaylar ({adaylar.length})</span>
                    <div className="grid2">
                      {adaylar.map((aday) => {
                        const buKilitli = ref === aday.rel_path;
                        return (
                          <div key={aday.rel_path} className="alt-kart card">
                            <img
                              src={mediaUrl(slug, aday.rel_path)}
                              alt={`${id} adayı ${aday.name}`}
                              style={{ width: '100%', aspectRatio: '16 / 9', objectFit: 'cover' }}
                            />
                            <div className="panel-baslik">
                              <span className="kucuk mono muted">{aday.name}</span>
                              <button
                                type="button"
                                className="btn small"
                                disabled={buKilitli || kartMesgul}
                                onClick={() => void kilitle(sekme, id, aday.rel_path)}
                              >
                                {buKilitli ? 'Kilitli' : 'Kilitle'}
                              </button>
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                )}
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}
