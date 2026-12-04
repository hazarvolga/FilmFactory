import { useCallback, useEffect, useState, type JSX } from 'react';
import { DailiesEskiGorunum } from './DailiesEskiGorunum';
import { mediaUrl } from '../api';

export interface EkranBilesenProps {
  slug: string;
  onDegisti?: () => void;
}

interface DailiesTake {
  take: string;
  shot: string;
  katman: string;
  genislik: string;
  yukseklik: string;
  seed: string;
  sure_sn: string;
  kapi: string;
  gurultu: string;
  orta_akis: string;
  karar: string;
  not: string;
  izlendi?: string;
  mp4_rel: string | null;
  sheet_rel: string | null;
}

interface DailiesGrup {
  shot_id: string;
  purpose: string;
  priority: string;
  selected_take: string | null;
  takes: DailiesTake[];
}

interface DailiesVerisi {
  slug: string;
  total_takes: number;
  dur_active: boolean;
  groups: DailiesGrup[];
}

type Filtre = 'tumu' | 'secili' | 'bekleyen' | 'red';

function izlendiMi(deger?: string): boolean {
  const temiz = (deger ?? '').trim().toLowerCase();
  return temiz === 'evet' || temiz === '1' || temiz === 'true';
}

async function istekJson<T>(url: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(url, init);
  const text = await resp.text();
  let veri: Record<string, unknown> = {};
  try {
    veri = text ? (JSON.parse(text) as Record<string, unknown>) : {};
  } catch {
    veri = { detail: text };
  }
  if (!resp.ok) {
    throw new Error(typeof veri.detail === 'string' && veri.detail.trim() ? veri.detail.trim() : `HTTP ${resp.status}`);
  }
  return veri as T;
}

export function DailiesEkrani({ slug, onDegisti }: EkranBilesenProps): JSX.Element {
  const [veri, setVeri] = useState<DailiesVerisi | null>(null);
  const [filtre, setFiltre] = useState<Filtre>('tumu');
  const [oynatilanTake, setOynatilanTake] = useState<string | null>(null);
  const [redFormTake, setRedFormTake] = useState<string | null>(null);
  const [redGerekce, setRedGerekce] = useState<string>('');
  const [yukleniyor, setYukleniyor] = useState(true);
  const [islem, setIslem] = useState<string | null>(null);
  const [hata, setHata] = useState<string | null>(null);
  const [bildirim, setBildirim] = useState<string | null>(null);

  const base = `/api/projects/${encodeURIComponent(slug)}`;

  const yukle = useCallback(async () => {
    setYukleniyor(true);
    setHata(null);
    try {
      const res = await istekJson<DailiesVerisi>(`${base}/dailies`);
      setVeri(res);
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Dailies verisi okunamadı.');
    } finally {
      setYukleniyor(false);
    }
  }, [base]);

  useEffect(() => {
    void yukle();
  }, [yukle]);

  const izledimIsaretle = async (takeId: string) => {
    setIslem(`izle:${takeId}`);
    setHata(null);
    setBildirim(null);
    try {
      const res = await istekJson<{ dailies: DailiesVerisi }>(
        `${base}/takes/${encodeURIComponent(takeId)}/watched`,
        { method: 'POST' },
      );
      if (res.dailies) setVeri(res.dailies);
      setBildirim(`${takeId} izlendi olarak işaretlendi.`);
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'İzlendi işareti kaydedilemedi.');
    } finally {
      setIslem(null);
    }
  };

  const oyVer = async (takeId: string, karar: 'SECILDI' | 'YEDEK' | 'RED', gerekce?: string) => {
    setIslem(`oy:${takeId}`);
    setHata(null);
    setBildirim(null);
    try {
      const govde: { karar: string; not_?: string } = { karar };
      if (gerekce && gerekce.trim()) {
        govde.not_ = gerekce.trim();
      }
      const res = await istekJson<{ dailies: DailiesVerisi }>(
        `${base}/dailies/${encodeURIComponent(takeId)}/vote`,
        {
          method: 'PATCH',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(govde),
        },
      );
      if (res.dailies) setVeri(res.dailies);
      if (karar === 'RED') {
        setRedFormTake(null);
        setRedGerekce('');
      }
      setBildirim(`${takeId} -> ${karar}`);
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Take kararı kaydedilemedi.');
    } finally {
      setIslem(null);
    }
  };

  const otomatikOner = async () => {
    setIslem('oner');
    setHata(null);
    setBildirim(null);
    try {
      const res = await istekJson<{ selected_count: number; dailies: DailiesVerisi }>(
        `${base}/dailies/recommend`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ force: false }),
        },
      );
      if (res.dailies) setVeri(res.dailies);
      setBildirim(
        res.selected_count > 0
          ? `${res.selected_count} plan için en uygun take otomatik seçildi.`
          : 'Tüm planlarda zaten seçili take bulunuyor.',
      );
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Otomatik öneri başarısız.');
    } finally {
      setIslem(null);
    }
  };

  const redleriTemizle = async () => {
    setIslem('temizle');
    setHata(null);
    setBildirim(null);
    try {
      const res = await istekJson<{ purged_count: number; dailies: DailiesVerisi }>(
        `${base}/dailies/purge-rejected`,
        { method: 'POST' },
      );
      if (res.dailies) setVeri(res.dailies);
      setOynatilanTake(null);
      setBildirim(`${res.purged_count} RED take Çöp Sepeti'ne taşındı.`);
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'RED take temizliği başarısız.');
    } finally {
      setIslem(null);
    }
  };

  if (yukleniyor && !veri) {
    return (
      <div className="card">
        <p className="muted">Dailies yükleniyor...</p>
      </div>
    );
  }

  const gruplar = veri?.groups ?? [];
  const tumTakeler = gruplar.flatMap((g) => g.takes);
  const seciliPlanSayisi = gruplar.filter((g) => Boolean(g.selected_take)).length;
  const izlenenSayisi = tumTakeler.filter((t) => izlendiMi(t.izlendi)).length;
  const redSayisi = tumTakeler.filter((t) => (t.karar || '').toUpperCase() === 'RED').length;

  const filtrelenmisGruplar = gruplar
    .map((g) => {
      const takeler = g.takes.filter((t) => {
        const karar = (t.karar || '').toUpperCase();
        if (filtre === 'secili') return karar === 'SECILDI';
        if (filtre === 'red') return karar === 'RED';
        if (filtre === 'bekleyen') return karar !== 'SECILDI' && karar !== 'RED';
        return true;
      });
      return { ...g, takes: takeler };
    })
    .filter((g) => g.takes.length > 0);

  return (
    <>
    <section className="studyo-bolum calisma-alani" aria-label="Dailies çalışma alanı">
      <div className="panel-baslik">
        <div>
          <strong>Dailies · Take İnceleme ve Seçim</strong>
          <div className="kucuk mono muted">
            {veri?.total_takes ?? 0} take · {seciliPlanSayisi}/{gruplar.length} plan seçili
          </div>
        </div>
        <div className="row">
          {tumTakeler.length > 0 && (
            <button
              type="button"
              className="btn small main"
              disabled={islem !== null}
              onClick={() => void otomatikOner()}
            >
              Otomatik Öner
            </button>
          )}
          {redSayisi > 0 && (
            <button
              type="button"
              className="btn small tehlike"
              disabled={islem !== null}
              onClick={() => void redleriTemizle()}
            >
              RED&apos;leri Temizle ({redSayisi})
            </button>
          )}
          <button
            type="button"
            className="btn small"
            disabled={yukleniyor || islem !== null}
            onClick={() => void yukle()}
          >
            Yenile
          </button>
        </div>
      </div>

      {hata && <div className="uyari-kutu bad-kutu">{hata}</div>}
      {bildirim && <div className="uyari-kutu ok-kutu">{bildirim}</div>}
      {veri?.dur_active && (
        <div className="uyari-kutu">
          Çekim durdurma bayrağı (04_cekim/DUR) etkin. Yeni çekim başlatıldığında otomatik temizlenir.
        </div>
      )}

      <div className="stats stats4">
        <div className="stat">
          <span className="kucuk muted">Toplam take</span>
          <b>{veri?.total_takes ?? 0}</b>
        </div>
        <div className="stat">
          <span className="kucuk muted">Seçili plan</span>
          <b className={seciliPlanSayisi > 0 ? 'ok' : ''}>
            {seciliPlanSayisi} / {gruplar.length}
          </b>
        </div>
        <div className="stat">
          <span className="kucuk muted">İzlenen</span>
          <b>
            {izlenenSayisi} / {tumTakeler.length}
          </b>
        </div>
        <div className="stat">
          <span className="kucuk muted">RED</span>
          <b className={redSayisi > 0 ? 'bad' : ''}>{redSayisi}</b>
        </div>
      </div>

      <div className="arac-cubugu">
        <div className="sekme-seridi" role="tablist" aria-label="Take filtresi">
          {(
            [
              ['tumu', 'Tümü'],
              ['secili', 'Seçili'],
              ['bekleyen', 'Bekleyen / Yedek'],
              ['red', 'RED'],
            ] as [Filtre, string][]
          ).map(([deger, etiket]) => (
            <button
              key={deger}
              type="button"
              role="tab"
              aria-selected={filtre === deger}
              className={`nav-sekme${filtre === deger ? ' aktif' : ''}`}
              onClick={() => setFiltre(deger)}
            >
              {etiket}
            </button>
          ))}
        </div>
      </div>

      {filtrelenmisGruplar.length === 0 ? (
        <div className="card">
          <p className="muted">
            {tumTakeler.length === 0
              ? 'Henüz çekilmiş take bulunmuyor.'
              : 'Bu filtreye uyan take bulunmuyor.'}
          </p>
        </div>
      ) : (
        filtrelenmisGruplar.map((grup) => (
          <div className="card calisma-form" key={grup.shot_id}>
            <div className="panel-baslik">
              <div>
                <strong className="mono">{grup.shot_id}</strong>
                {grup.purpose && <div className="kucuk muted">{grup.purpose}</div>}
              </div>
              <div className="row">
                {grup.priority && <span className="rozet">{grup.priority}</span>}
                <span className={`rozet ${grup.selected_take ? 'ok' : 'vurgu'}`}>
                  {grup.selected_take ? `Seçili: ${grup.selected_take}` : 'Seçim bekliyor'}
                </span>
              </div>
            </div>

            <div className="grid2">
              {grup.takes.map((t) => {
                const karar = (t.karar || '').toUpperCase();
                const izlendi = izlendiMi(t.izlendi);
                const videoAcik = oynatilanTake === t.take || (!t.sheet_rel && Boolean(t.mp4_rel));
                const redAcik = redFormTake === t.take;

                return (
                  <article className="alt-kart card" key={t.take}>
                    <div className="panel-baslik">
                      <span className="mono kucuk">{t.take}</span>
                      <div className="row">
                        <span
                          className={`rozet ${
                            karar === 'SECILDI'
                              ? 'ok'
                              : karar === 'RED'
                                ? 'bad'
                                : karar === 'YEDEK'
                                  ? 'vurgu'
                                  : ''
                          }`}
                        >
                          {karar || 'BEKLİYOR'}
                        </span>
                        {izlendi && <span className="rozet ok">İzlendi</span>}
                      </div>
                    </div>

                    <div className="take">
                      {videoAcik && t.mp4_rel ? (
                        <video
                          controls
                          src={mediaUrl(slug, t.mp4_rel)}
                          aria-label={`Take video: ${t.take}`}
                        />
                      ) : t.sheet_rel ? (
                        <img
                          src={mediaUrl(slug, t.sheet_rel)}
                          alt={`Take paftası: ${t.take}`}
                        />
                      ) : (
                        <div className="uyari-kutu">Önizleme dosyası bulunamadı.</div>
                      )}
                      <span className="tag mono">
                        {t.katman || 'take'}
                        {t.genislik && t.yukseklik ? ` · ${t.genislik}×${t.yukseklik}` : ''}
                        {t.sure_sn ? ` · ${t.sure_sn} sn` : ''}
                      </span>
                    </div>

                    <div className="kucuk muted">
                      Kapı: <span className="mono">{t.kapi || '-'}</span> · Seed:{' '}
                      <span className="mono">{t.seed || '-'}</span>
                    </div>

                    {t.not && <div className="kucuk muted">Not: {t.not}</div>}

                    <div className="row">
                      {t.mp4_rel && t.sheet_rel && (
                        <button
                          type="button"
                          className="btn small ghost"
                          onClick={() =>
                            setOynatilanTake(oynatilanTake === t.take ? null : t.take)
                          }
                        >
                          {oynatilanTake === t.take ? 'Paftayı göster' : 'Videoyu oynat'}
                        </button>
                      )}
                      <button
                        type="button"
                        className="btn small"
                        disabled={izlendi || islem !== null}
                        onClick={() => void izledimIsaretle(t.take)}
                      >
                        {izlendi ? 'İzlendi' : 'İzledim'}
                      </button>
                      <button
                        type="button"
                        className={`btn small${karar === 'SECILDI' ? ' main' : ''}`}
                        disabled={islem !== null}
                        onClick={() => void oyVer(t.take, 'SECILDI')}
                      >
                        SECILDI
                      </button>
                      <button
                        type="button"
                        className="btn small"
                        disabled={islem !== null}
                        onClick={() => void oyVer(t.take, 'YEDEK')}
                      >
                        YEDEK
                      </button>
                      <button
                        type="button"
                        className="btn small tehlike"
                        disabled={islem !== null}
                        onClick={() => {
                          if (redAcik) {
                            setRedFormTake(null);
                            setRedGerekce('');
                          } else {
                            setRedFormTake(t.take);
                            setRedGerekce(t.not || '');
                          }
                        }}
                      >
                        RED
                      </button>
                    </div>

                    {redAcik && (
                      <div className="row ust-bosluk">
                        <input
                          className="giris"
                          style={{ flex: 1, minWidth: 160 }}
                          aria-label={`${t.take} RED gerekçesi`}
                          placeholder="RED gerekçesi (ör. El anatomisi bozuk)"
                          value={redGerekce}
                          onChange={(e) => setRedGerekce(e.target.value)}
                        />
                        <button
                          type="button"
                          className="btn small tehlike"
                          disabled={!redGerekce.trim() || islem !== null}
                          onClick={() => void oyVer(t.take, 'RED', redGerekce)}
                        >
                          RED kaydet
                        </button>
                        <button
                          type="button"
                          className="btn small ghost"
                          onClick={() => {
                            setRedFormTake(null);
                            setRedGerekce('');
                          }}
                        >
                          Vazgeç
                        </button>
                      </div>
                    )}
                  </article>
                );
              })}
            </div>
          </div>
        ))
      )}
    </section>
    <DailiesEskiGorunum slug={slug} onDegisti={onDegisti} />
    </>
  );
}
