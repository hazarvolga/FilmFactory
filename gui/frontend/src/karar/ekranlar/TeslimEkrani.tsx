import { useCallback, useEffect, useState, type JSX } from 'react';
import { TeslimEskiGorunum } from './EskiGorunumler';
import { finderdaAc, mediaUrl } from '../api';
import type { MasterData } from '../../types';

export interface EkranBilesenProps {
  slug: string;
  onDegisti?: () => void;
}

interface KapiMadde {
  id: string;
  ad: string;
  durum: 'ok' | 'uyari' | 'blok';
  detay: string;
}

interface KapiBolum {
  durum: 'ok' | 'uyari' | 'blok';
  maddeler: KapiMadde[];
  blok_sayisi: number;
  uyari_sayisi: number;
  ok_sayisi: number;
}

interface KapilarRaporu {
  durum: 'ok' | 'uyari' | 'blok';
  hazir: boolean;
  script_gate: KapiBolum;
  look_gate: KapiBolum;
  production_gate: KapiBolum;
  editorial_gate: KapiBolum;
}

interface AltyaziDosya {
  name: string;
  rel_path: string;
  mtime: number;
}

interface AltyaziDurumu {
  hazir: boolean;
  kaynak_dil: string | null;
  diller: string[];
  satir_sayisi: number;
  dosyalar: AltyaziDosya[];
  uyarilar?: string[];
}

interface SosyalHazirlik {
  on_kosullar: string[];
  govde: string;
  master: string | null;
  onerilen_kind: string;
}

interface SosyalHesap {
  id: number;
  platform: string;
  ad: string;
}

const KAPI_GRUPLARI = [
  ['script_gate', 'Senaryo'],
  ['look_gate', 'Görünüm'],
  ['production_gate', 'Üretim'],
  ['editorial_gate', 'Kurgu ve Teslim'],
] as const;

const KAPI_DURUM_ETIKET: Record<string, { etiket: string; sinif: string }> = {
  ok: { etiket: 'Hazır', sinif: 'ok' },
  uyari: { etiket: 'Uyarı', sinif: 'vurgu' },
  blok: { etiket: 'Engel', sinif: 'bad' },
};

const SOSYAL_TURLER = [
  { id: 'post', label: 'Gönderi (post)' },
  { id: 'video', label: 'Video' },
  { id: 'reel', label: 'Reel (dikey)' },
  { id: 'short', label: 'Short (dikey)' },
];

async function jsonIstek<T>(url: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(url, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers ?? {}),
    },
  });
  const text = await resp.text();
  let veri: Record<string, unknown> = {};
  try {
    veri = text ? (JSON.parse(text) as Record<string, unknown>) : {};
  } catch {
    veri = { detail: text };
  }
  if (!resp.ok) {
    const d = veri.detail;
    if (d && typeof d === 'object' && !Array.isArray(d)) {
      const obj = d as { mesaj?: unknown };
      throw new Error(String(obj.mesaj || resp.statusText || `HTTP ${resp.status}`));
    }
    const detail = typeof d === 'string' && d.trim()
      ? d.trim()
      : resp.statusText || `HTTP ${resp.status}`;
    throw new Error(detail);
  }
  return veri as T;
}

export function TeslimEkrani({ slug, onDegisti }: EkranBilesenProps): JSX.Element {
  const enc = encodeURIComponent(slug);
  const [kapilar, setKapilar] = useState<KapilarRaporu | null>(null);
  const [master, setMaster] = useState<MasterData | null>(null);
  const [altyazi, setAltyazi] = useState<AltyaziDurumu | null>(null);
  const [sosyal, setSosyal] = useState<SosyalHazirlik | null>(null);

  const [yukleniyor, setYukleniyor] = useState(true);
  const [mesgul, setMesgul] = useState<string | null>(null);
  const [hata, setHata] = useState<string | null>(null);
  const [bildirim, setBildirim] = useState<string | null>(null);

  const [dil, setDil] = useState('');
  const [kelimeSenkron, setKelimeSenkron] = useState(true);
  const [altyaziUyarilar, setAltyaziUyarilar] = useState<string[]>([]);

  const [hesaplar, setHesaplar] = useState<SosyalHesap[] | null>(null);
  const [hesapId, setHesapId] = useState('');
  const [sosyalTur, setSosyalTur] = useState('');
  const [sosyalGovde, setSosyalGovde] = useState('');
  const [sosyalZaman, setSosyalZaman] = useState('');
  const [sosyalOnay, setSosyalOnay] = useState(false);
  const [sosyalSonuc, setSosyalSonuc] = useState<string | null>(null);

  const yukle = useCallback(async () => {
    setYukleniyor(true);
    setHata(null);
    try {
      const [kapiRes, masterRes, subRes, sosRes] = await Promise.all([
        jsonIstek<KapilarRaporu>(`/api/projects/${enc}/kapilar`).catch(() => null),
        jsonIstek<MasterData>(`/api/projects/${enc}/master`),
        jsonIstek<AltyaziDurumu>(`/api/projects/${enc}/subtitles`).catch(() => null),
        jsonIstek<SosyalHazirlik>(`/api/projects/${enc}/sosyal/hazirlik`).catch(() => null),
      ]);
      if (kapiRes) setKapilar(kapiRes);
      setMaster(masterRes);
      if (subRes) {
        setAltyazi(subRes);
        setDil((onceki) => onceki || subRes.kaynak_dil || 'tr');
      }
      if (sosRes) {
        setSosyal(sosRes);
        setSosyalTur((onceki) => onceki || sosRes.onerilen_kind || 'post');
        setSosyalGovde((onceki) => onceki || sosRes.govde || '');
      }
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Teslim verisi yüklenemedi');
    } finally {
      setYukleniyor(false);
    }
  }, [enc]);

  useEffect(() => {
    setAltyaziUyarilar([]);
    setSosyalSonuc(null);
    setSosyalOnay(false);
    void yukle();
  }, [slug, yukle]);

  const lisansRaporuUret = async () => {
    setMesgul('lisans');
    setHata(null);
    setBildirim(null);
    try {
      const res = await jsonIstek<{ has_critical?: boolean; master: MasterData }>(
        `/api/projects/${enc}/license/report`,
        {
          method: 'POST',
          body: JSON.stringify({ gelir_usd: 0 }),
        },
      );
      setMaster(res.master);
      setBildirim(
        res.has_critical
          ? 'Lisans raporu güncellendi (kritik uyarılar var).'
          : '08_teslim/LICENSE_REPORT.md güncellendi.',
      );
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Lisans raporu oluşturulamadı');
    } finally {
      setMesgul(null);
    }
  };

  const altyaziUret = async () => {
    if (!dil) return;
    setMesgul('subtitles');
    setHata(null);
    setBildirim(null);
    setAltyaziUyarilar([]);
    try {
      const res = await jsonIstek<AltyaziDurumu>(`/api/projects/${enc}/subtitles`, {
        method: 'POST',
        body: JSON.stringify({ dil, kelime: kelimeSenkron }),
      });
      setAltyazi(res);
      setAltyaziUyarilar(res.uyarilar ?? []);
      setBildirim('Altyazı dosyaları (.srt / .ass) üretildi.');
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Altyazı üretilemedi');
    } finally {
      setMesgul(null);
    }
  };

  const sosyalHesaplariGetir = async () => {
    setMesgul('hesaplar');
    setHata(null);
    try {
      const res = await jsonIstek<{ hesaplar: SosyalHesap[] }>('/api/sosyal/hesaplar');
      setHesaplar(res.hesaplar ?? []);
      if (res.hesaplar?.length) {
        setHesapId(String(res.hesaplar[0].id));
      }
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Sosyal hesaplar okunamadı');
    } finally {
      setMesgul(null);
    }
  };

  const sosyalTaslakGonder = async (dryRun: boolean) => {
    if (!hesapId || !sosyalGovde.trim()) return;
    setMesgul(dryRun ? 'sosyal-dry' : 'sosyal-send');
    setHata(null);
    setBildirim(null);
    setSosyalSonuc(null);
    const govde: Record<string, unknown> = {
      hesap_id: Number(hesapId),
      kind: sosyalTur || 'post',
      govde: sosyalGovde,
      dry_run: dryRun,
      onay: dryRun ? false : true,
    };
    if (sosyalZaman.trim()) {
      govde.planli_zaman = sosyalZaman.trim();
    }
    try {
      const res = await jsonIstek<{ ok: boolean; dry_run: boolean; plan?: unknown; taslak?: unknown }>(
        `/api/projects/${enc}/sosyal/taslak`,
        {
          method: 'POST',
          body: JSON.stringify(govde),
        },
      );
      if (dryRun) {
        setSosyalSonuc(JSON.stringify(res.plan ?? res, null, 2));
        setBildirim('Sosyal medya planı doğrulandı (deneme).');
      } else {
        setSosyalSonuc(JSON.stringify(res.taslak ?? res, null, 2));
        setSosyalOnay(false);
        setBildirim("Sosyal Merkez'de taslak oluşturuldu (yayınlanmadı).");
        onDegisti?.();
      }
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Sosyal medya taslağı oluşturulamadı');
    } finally {
      setMesgul(null);
    }
  };

  const finderAc = async (relPath: string) => {
    try {
      await finderdaAc(slug, relPath);
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Finder açılamadı');
    }
  };

  const diller = altyazi?.hazir && altyazi.diller.length > 0 ? altyazi.diller : ['tr', 'en'];
  const sosyalEngeller = sosyal?.on_kosullar ?? [];
  const sosyalHazir = sosyal !== null && sosyalEngeller.length === 0;

  if (yukleniyor && !master && !kapilar) {
    return (
      <section className="studyo-bolum" aria-label="Teslim ekranı">
        <div className="card">
          <p className="muted">Teslim verisi yükleniyor...</p>
        </div>
      </section>
    );
  }

  return (
    <>
    <section className="studyo-bolum" aria-label="Teslim ekranı">
      <div className="panel-baslik">
        <div>
          <h2>Teslim ve Dağıtım</h2>
          <p className="sub">
            Üretim kapıları raporu, lisans durumu, altyazı dosyaları, sosyal medya taslakları ve teslim özeti.
          </p>
        </div>
        <button
          type="button"
          className="btn small"
          disabled={yukleniyor || mesgul !== null}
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

      <div className="stats stats4" aria-label="Teslim özeti">
        <div className="stat">
          <span className="kucuk muted">Üretim Kapıları</span>
          <b className={kapilar?.hazir ? 'ok' : kapilar ? 'bad' : ''}>
            {!kapilar ? '—' : kapilar.hazir ? (kapilar.durum === 'ok' ? 'Tam hazır' : 'Uyarılı') : 'Engel var'}
          </b>
        </div>
        <div className="stat">
          <span className="kucuk muted">Lisans Raporu</span>
          <b className={master?.license_report_exists ? 'ok' : ''}>
            {master?.license_report_exists ? 'Hazır' : 'Eksik'}
          </b>
        </div>
        <div className="stat">
          <span className="kucuk muted">Master Dosyası</span>
          <b>{master?.masters?.length ?? 0}</b>
        </div>
        <div className="stat">
          <span className="kucuk muted">Altyazı Dosyası</span>
          <b>{altyazi?.dosyalar?.length ?? 0}</b>
        </div>
      </div>

      <article className="card calisma-form" aria-label="Üretim kapıları raporu">
        <div className="panel-baslik">
          <strong>Üretim Kapıları Raporu</strong>
          {kapilar && (
            <span className={`rozet ${KAPI_DURUM_ETIKET[kapilar.durum]?.sinif ?? ''}`}>
              {kapilar.hazir ? (kapilar.durum === 'ok' ? 'Tam hazır' : 'Hazır (uyarılı)') : 'Engel var'}
            </span>
          )}
        </div>

        {kapilar ? (
          <div className="grid2">
            {KAPI_GRUPLARI.map(([anahtar, baslik]) => {
              const bolum = kapilar[anahtar];
              const aciklar = bolum.maddeler.filter((m) => m.durum !== 'ok');
              const etiket = KAPI_DURUM_ETIKET[bolum.durum] ?? { etiket: bolum.durum, sinif: '' };
              return (
                <div key={anahtar} className="card alt-kart">
                  <div className="panel-baslik">
                    <strong>{baslik}</strong>
                    <span className={`rozet ${etiket.sinif}`}>{etiket.etiket}</span>
                  </div>
                  <span className="kucuk muted">
                    {bolum.ok_sayisi} tamam
                    {bolum.uyari_sayisi > 0 ? `, ${bolum.uyari_sayisi} uyarı` : ''}
                    {bolum.blok_sayisi > 0 ? `, ${bolum.blok_sayisi} engel` : ''}
                  </span>
                  {aciklar.map((m) => (
                    <div key={m.id} className={`kucuk${m.durum === 'blok' ? ' bad' : ' muted'}`}>
                      <strong>{m.ad}:</strong> {m.detay}
                    </div>
                  ))}
                </div>
              );
            })}
          </div>
        ) : (
          <p className="kucuk muted">Üretim kapıları raporu okunamadı.</p>
        )}
      </article>

      <article className="card calisma-form" aria-label="Lisans durumu">
        <div className="panel-baslik">
          <strong>Lisans Durumu (LICENSE_REPORT.md)</strong>
          <div className="row">
            {master?.license_report_exists && (
              <button
                type="button"
                className="btn small"
                onClick={() => void finderAc('08_teslim/LICENSE_REPORT.md')}
              >
                Finder&apos;da Aç
              </button>
            )}
            <button
              type="button"
              className="btn main small"
              disabled={mesgul !== null}
              onClick={() => void lisansRaporuUret()}
            >
              {mesgul === 'lisans' ? 'Oluşturuluyor...' : 'Lisans Raporu Oluştur / Yenile'}
            </button>
          </div>
        </div>
        <pre className="gunluk-icerik">
          {master?.license_report_md || 'Henüz LICENSE_REPORT.md üretilmedi.'}
        </pre>
      </article>

      <article className="card calisma-form" aria-label="Altyazı üretimi">
        <div className="panel-baslik">
          <strong>Altyazı Üretimi ve İndirme (.srt / .ass)</strong>
          {altyazi?.hazir && (
            <span className="kucuk muted">{altyazi.satir_sayisi} diyalog satırı hazır</span>
          )}
        </div>

        <div className="row">
          <select
            className="giris mono"
            style={{ width: 110 }}
            aria-label="Altyazı dili"
            value={dil}
            onChange={(e) => setDil(e.target.value)}
            disabled={mesgul !== null}
          >
            {diller.map((d) => (
              <option key={d} value={d}>
                {d.toUpperCase()}
              </option>
            ))}
          </select>
          <label className="onay-satir">
            <input
              type="checkbox"
              checked={kelimeSenkron}
              onChange={(e) => setKelimeSenkron(e.target.checked)}
              disabled={mesgul !== null}
            />
            <span>Kelime senkronu (.ass dahil)</span>
          </label>
          <button
            type="button"
            className="btn main small"
            disabled={mesgul !== null || !dil}
            onClick={() => void altyaziUret()}
          >
            {mesgul === 'subtitles' ? 'Üretiliyor...' : 'Altyazı Üret'}
          </button>
        </div>

        {altyaziUyarilar.length > 0 && (
          <pre className="gunluk-icerik" role="status">
            {altyaziUyarilar.join('\n')}
          </pre>
        )}

        {(altyazi?.dosyalar?.length ?? 0) > 0 && (
          <div className="is-listesi">
            {altyazi?.dosyalar.map((f) => (
              <div key={f.rel_path} className="is-satir">
                <span className="is-bilgi mono kucuk">{f.rel_path}</span>
                <a
                  className="btn small"
                  href={mediaUrl(slug, f.rel_path)}
                  download={f.name}
                >
                  İndir
                </a>
                <button
                  type="button"
                  className="btn small"
                  onClick={() => void finderAc(f.rel_path)}
                >
                  Finder
                </button>
              </div>
            ))}
          </div>
        )}
      </article>

      <article className="card calisma-form" aria-label="Sosyal medya taslakları">
        <div className="panel-baslik">
          <strong>Sosyal Medya Kesimleri ve Taslakları</strong>
          <button
            type="button"
            className="btn small"
            disabled={mesgul !== null}
            onClick={() => void sosyalHesaplariGetir()}
          >
            {mesgul === 'hesaplar' ? 'Yükleniyor...' : 'Hesapları Getir'}
          </button>
        </div>

        {sosyal?.master && (
          <div className="kucuk mono muted">Seçili master: {sosyal.master}</div>
        )}

        {sosyalEngeller.length > 0 && (
          <div className="uyari-kutu bad-kutu">
            {sosyalEngeller.map((engel, i) => (
              <div key={i}>{engel}</div>
            ))}
          </div>
        )}

        <div className="grid2">
          <div>
            <label className="alan-etiket" htmlFor="sosyal-hesap">
              Hesap
            </label>
            <select
              id="sosyal-hesap"
              className="giris"
              value={hesapId}
              onChange={(e) => setHesapId(e.target.value)}
              disabled={!hesaplar || hesaplar.length === 0}
            >
              {!hesaplar && <option value="">Önce hesapları getirin</option>}
              {hesaplar?.length === 0 && <option value="">Bağlı hesap yok</option>}
              {hesaplar?.map((h) => (
                <option key={h.id} value={String(h.id)}>
                  {h.platform} · {h.ad}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="alan-etiket" htmlFor="sosyal-tur">
              Format / Kesim Türü
            </label>
            <select
              id="sosyal-tur"
              className="giris"
              value={sosyalTur}
              onChange={(e) => setSosyalTur(e.target.value)}
            >
              {SOSYAL_TURLER.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.label}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div>
          <label className="alan-etiket" htmlFor="sosyal-govde">
            Açıklama metni
          </label>
          <textarea
            id="sosyal-govde"
            className="calisma-metin"
            rows={3}
            value={sosyalGovde}
            onChange={(e) => setSosyalGovde(e.target.value)}
          />
        </div>

        <div>
          <label className="alan-etiket" htmlFor="sosyal-zaman">
            Planlı zaman (isteğe bağlı)
          </label>
          <input
            id="sosyal-zaman"
            className="giris mono"
            placeholder="2026-12-10T18:00:00+03:00"
            value={sosyalZaman}
            onChange={(e) => setSosyalZaman(e.target.value)}
          />
        </div>

        <label className="onay-satir">
          <input
            type="checkbox"
            checked={sosyalOnay}
            onChange={(e) => setSosyalOnay(e.target.checked)}
          />
          <span>Bu taslağı Sosyal Merkez&apos;e göndermeyi onaylıyorum (yönetmen)</span>
        </label>

        <div className="row">
          <button
            type="button"
            className="btn small"
            disabled={mesgul !== null || !sosyalHazir || !hesapId || !sosyalGovde.trim()}
            onClick={() => void sosyalTaslakGonder(true)}
          >
            Planı Doğrula (Deneme)
          </button>
          <button
            type="button"
            className="btn main small"
            disabled={
              mesgul !== null || !sosyalHazir || !hesapId || !sosyalGovde.trim() || !sosyalOnay
            }
            onClick={() => void sosyalTaslakGonder(false)}
          >
            Taslak Oluştur
          </button>
        </div>

        {sosyalSonuc && (
          <pre className="gunluk-icerik" role="status">
            {sosyalSonuc}
          </pre>
        )}
      </article>
    </section>
    <TeslimEskiGorunum slug={slug} onDegisti={onDegisti} />
    </>
  );
}
