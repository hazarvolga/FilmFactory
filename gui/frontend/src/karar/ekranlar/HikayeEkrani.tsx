import { useCallback, useEffect, useMemo, useState, type JSX } from 'react';
import { anlatimKaydet, briefOku } from '../api';
import { CalismaMesaji, CalismaSekmeleri } from '../CalismaBilesenleri';
import {
  DURUM_ETIKET,
  TUR_AD,
  turAciklamasi,
  type AnlatimTurAd,
  type PlanIceAktarSonuc,
  turRozetMetni,
  type Durum,
  type Scene,
  type Story,
} from '../../lib/story';

export interface EkranBilesenProps {
  slug: string;
  onDegisti?: () => void;
}

export type HikayeSekme = 'anlatim' | 'sinopsis' | 'senaryo' | 'sekanslar';

const DURUM_ROZET_SINIF: Record<string, string> = {
  onayli: 'ok',
  taslak: 'vurgu',
  bayat: 'bad',
  yok: '',
};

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

function durumEtiketi(durum: string | undefined): { metin: string; sinif: string } {
  const d = (durum || 'yok') as Durum;
  if (d in DURUM_ETIKET) {
    return { metin: DURUM_ETIKET[d], sinif: DURUM_ROZET_SINIF[d] ?? '' };
  }
  if (durum?.startsWith('atlandi')) {
    return { metin: 'Atlandı', sinif: 'ok' };
  }
  return { metin: durum || 'Henüz yok', sinif: '' };
}

function perdeBasligi(perde: number | string | undefined): string {
  if (perde === undefined || perde === null || String(perde).trim() === '') {
    return 'Perde belirtilmemiş';
  }
  const metin = String(perde).trim();
  return /^\d+$/.test(metin) ? `Perde ${metin}` : metin;
}

export function HikayeEkrani({ slug, onDegisti, onKirli, onSekme, acilis, saltOkunur = false }: EkranBilesenProps & {
  acilis?: { sekme: HikayeSekme; secim?: string };
  onSekme?: (sekme: HikayeSekme) => void;
  onKirli?: (kirli: boolean) => void;
  saltOkunur?: boolean;
}): JSX.Element {
  const base = `/api/projects/${encodeURIComponent(slug)}`;
  const [sekme, setIcSekme] = useState<HikayeSekme>(acilis?.sekme ?? 'anlatim');
  const [aktarim, setAktarim] = useState<PlanIceAktarSonuc | null>(null);
  const setSekme = (yeni: HikayeSekme) => {
    setIcSekme(yeni);
    onSekme?.(yeni);
  };
  const [story, setStory] = useState<Story | null>(null);
  const [anlatim, setAnlatim] = useState('');
  const [kayitliAnlatim, setKayitliAnlatim] = useState('');
  const [sinopsisMetin, setSinopsisMetin] = useState('');
  const [sinopsisOnayNotu, setSinopsisOnayNotu] = useState('');
  const [sahneler, setSahneler] = useState<Scene[]>([]);
  const [senaryoOnayNotu, setSenaryoOnayNotu] = useState('');
  const [yenidenYazNo, setYenidenYazNo] = useState<number | null>(null);
  const [yenidenYazNotu, setYenidenYazNotu] = useState('');
  const [yukleniyor, setYukleniyor] = useState(true);
  const [mesgul, setMesgul] = useState<string | null>(null);
  const [hata, setHata] = useState<string | null>(null);
  const [bildirim, setBildirim] = useState<string | null>(null);

  const hikayeUygula = useCallback((s: Story) => {
    setStory(s);
    setSinopsisMetin(s.sinopsis_metin ?? '');
    setSahneler(Array.isArray(s.sahneler) ? s.sahneler : []);
  }, []);

  const yukle = useCallback(async () => {
    setYukleniyor(true);
    setHata(null);
    setAktarim(null);
    try {
      const [storyVeri, briefVeri] = await Promise.all([
        istekJson<Story>(`${base}/story`),
        briefOku(slug),
      ]);
      hikayeUygula(storyVeri);
      if (briefVeri) {
        const metin = briefVeri.anlatim ?? '';
        setAnlatim(metin);
        setKayitliAnlatim(metin);
      }
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Hikâye verisi okunamadı');
    } finally {
      setYukleniyor(false);
    }
  }, [base, slug, hikayeUygula]);

  useEffect(() => {
    void yukle();
  }, [yukle]);

  const anlatimKirli = anlatim.trim() !== kayitliAnlatim.trim();
  const sinopsisKirli =
    story !== null && sinopsisMetin.trim() !== (story.sinopsis_metin ?? '').trim();
  const senaryoKirli =
    story !== null && JSON.stringify(sahneler) !== JSON.stringify(story.sahneler ?? []);

  const kirli = anlatimKirli || sinopsisKirli || senaryoKirli;
  useEffect(() => { onKirli?.(kirli || mesgul !== null); }, [kirli, mesgul, onKirli]);

  const sinopsisDurum = String(story?.sinopsis?.durum ?? 'yok');
  const dogrudan = sinopsisDurum.startsWith('atlandi');
  const sonrakiSekme = dogrudan ? 'senaryo' : 'sinopsis';
  const senaryoDurum = story?.senaryo?.durum ?? 'yok';
  const sinopsisHazir =
    sinopsisDurum === 'onayli' || dogrudan;

  const sekansGruplari = useMemo(() => {
    const harita = new Map<string, Scene[]>();
    for (const s of sahneler) {
      const anahtar = perdeBasligi(s.perde);
      const mevcut = harita.get(anahtar);
      if (mevcut) {
        mevcut.push(s);
      } else {
        harita.set(anahtar, [s]);
      }
    }
    return Array.from(harita.entries()).map(([perde, liste]) => ({
      perde,
      sahneler: liste,
      toplamSure: liste.reduce((acc, s) => acc + (typeof s.sure_sn === 'number' ? s.sure_sn : 0), 0),
    }));
  }, [sahneler]);

  const calistir = async (
    anahtar: string,
    islem: () => Promise<void>,
    basariMesaji: string,
    degisti = true,
  ) => {
    if (saltOkunur || mesgul !== null) return;
    setMesgul(anahtar);
    setHata(null);
    setBildirim(null);
    try {
      await islem();
      if (basariMesaji) setBildirim(basariMesaji);
      if (degisti) onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'İşlem başarısız');
    } finally {
      setMesgul(null);
    }
  };

  const anlatimiKaydet = () =>
    calistir('anlatim', async () => {
      await anlatimKaydet(slug, anlatim);
      setKayitliAnlatim(anlatim);
      setAktarim(null);
      setBildirim('Anlatım kaydedildi.');
      onDegisti?.();
      try {
        setStory(await istekJson<Story>(`${base}/story`));
      } catch {
        setHata('Anlatım kaydedildi. Girdi türü okunamadı, Yenile ile yeniden deneyin.');
        setStory(null);
      }
    }, '', false);

  const turSec = (tur: AnlatimTurAd) =>
    calistir('tur', async () => {
      const yanit = await istekJson<Pick<Story, 'anlatim_tur'>>(`${base}/story/anlatim-tur`, {
        method: 'POST',
        body: JSON.stringify({ tur }),
      });
      setStory((onceki) => onceki && { ...onceki, ...yanit });
      setAktarim(null);
      setStory(await istekJson<Story>(`${base}/story`));
    }, 'Anlatım türü güncellendi.');

  const planAktar = (yaz: boolean) => calistir('aktar', async () => {
    const sonuc = await istekJson<PlanIceAktarSonuc>(`${base}/story/plan-ice-aktar`, {
      method: 'POST',
      body: JSON.stringify({ yaz }),
    });
    setAktarim(yaz ? null : sonuc);
    if (!yaz) return;
    setBildirim(sonuc.yazildi
      ? `${sonuc.planlar.length} plan ve ${sonuc.sahneler} sahne aktarıldı. Sahneleri gözden geçirin.`
      : 'Aktarılacak yeni plan veya sahne yok.');
    onDegisti?.();
    try {
      hikayeUygula(await istekJson<Story>(`${base}/story`));
    } catch {
      setHata('Aktarım tamamlandı. Sahne durumu okunamadı, Yenile ile yeniden deneyin.');
      setStory(null);
    }
  }, '', false);

  const sinopsisUret = (yeniden: boolean) =>
    calistir(
      'sinopsis-uret',
      async () => {
        const guncel = await istekJson<Story>(`${base}/story/sinopsis`, {
          method: 'POST',
          body: JSON.stringify({ yeniden }),
        });
        hikayeUygula(guncel);
      },
      'Sinopsis taslağı üretildi.',
    );

  const sinopsisKaydet = () =>
    calistir(
      'sinopsis-kaydet',
      async () => {
        const guncel = await istekJson<Story>(`${base}/story/sinopsis`, {
          method: 'PUT',
          body: JSON.stringify({ metin: sinopsisMetin }),
        });
        hikayeUygula(guncel);
      },
      'Sinopsis kaydedildi.',
    );

  const sinopsisOnayla = () =>
    calistir(
      'sinopsis-onayla',
      async () => {
        const guncel = await istekJson<Story>(`${base}/story/sinopsis/approve`, {
          method: 'POST',
          body: JSON.stringify({ not_: sinopsisOnayNotu.trim() }),
        });
        hikayeUygula(guncel);
        setSinopsisOnayNotu('');
        setSekme('senaryo');
      },
      'Sinopsis onaylandı.',
    );

  const sahneListesiUret = (yeniden = false) =>
    calistir(
      'sahneler-uret',
      async () => {
        const guncel = await istekJson<Story>(`${base}/story/sahneler`, {
          method: 'POST',
          body: JSON.stringify({ yeniden }),
        });
        hikayeUygula(guncel);
      },
      'Sahne listesi üretildi.',
    );

  const senaryoAyrintiUret = (yeniden = false) =>
    calistir(
      'senaryo-uret',
      async () => {
        const guncel = await istekJson<Story>(`${base}/story/senaryo`, {
          method: 'POST',
          body: JSON.stringify({ gecis: 1, yeniden }),
        });
        hikayeUygula(guncel);
      },
      'Sahne ayrıntıları üretildi.',
    );

  const sahneYenidenYaz = (sahneNo: number) =>
    calistir(
      `sahne-${sahneNo}`,
      async () => {
        const guncel = await istekJson<Story>(`${base}/story/senaryo`, {
          method: 'POST',
          body: JSON.stringify({ gecis: 1, sahne: sahneNo, not_: yenidenYazNotu.trim() }),
        });
        hikayeUygula(guncel);
        setYenidenYazNo(null);
        setYenidenYazNotu('');
      },
      `Sahne ${sahneNo} yeniden yazıldı.`,
    );

  const senaryoKaydet = () =>
    calistir(
      'senaryo-kaydet',
      async () => {
        const guncel = await istekJson<Story>(`${base}/story/senaryo`, {
          method: 'PUT',
          body: JSON.stringify({ sahneler }),
        });
        hikayeUygula(guncel);
      },
      'Senaryo kaydedildi.',
    );

  const senaryoOnayla = () =>
    calistir(
      'senaryo-onayla',
      async () => {
        const guncel = await istekJson<Story>(`${base}/story/senaryo/approve`, {
          method: 'POST',
          body: JSON.stringify({ not_: senaryoOnayNotu.trim() }),
        });
        hikayeUygula(guncel);
        setSenaryoOnayNotu('');
      },
      'Senaryo onaylandı.',
    );

  const sahneGuncelle = (indeks: number, yama: Partial<Scene>) => {
    setSahneler((onceki) => onceki.map((s, i) => (i === indeks ? { ...s, ...yama } : s)));
  };

  const sahneTasi = (indeks: number, yon: -1 | 1) => {
    const hedef = indeks + yon;
    if (hedef < 0 || hedef >= sahneler.length) return;
    setSahneler((onceki) => {
      const kopya = [...onceki];
      [kopya[indeks], kopya[hedef]] = [kopya[hedef], kopya[indeks]];
      return kopya.map((s, k) => ({ ...s, no: k + 1 }));
    });
  };

  const sahneSil = (indeks: number) => {
    setSahneler((onceki) =>
      onceki.filter((_, i) => i !== indeks).map((s, k) => ({ ...s, no: k + 1 })),
    );
  };

  const yenile = (
    <button type="button" className="btn small"
      disabled={yukleniyor || mesgul !== null || kirli} onClick={() => void yukle()}>
      Yenile
    </button>
  );
  if (!story) {
    return (
      <div className="card calisma-form">
        <CalismaMesaji hata={hata} bildirim={bildirim} />
        {yukleniyor ? <p role="status">Hikâye verisi yükleniyor…</p> : (
          <button className="btn" type="button" onClick={() => void yukle()}>Yenile</button>
        )}
      </div>
    );
  }

  const sinRozet = durumEtiketi(sinopsisDurum);
  const senRozet = durumEtiketi(senaryoDurum);
  const turRozet = turRozetMetni(story.anlatim_tur);
  const panel = (icerik: JSX.Element) => (
    <fieldset className="calisma-fieldset" disabled={saltOkunur || mesgul !== null}>{icerik}</fieldset>
  );

  const anlatimPaneli = (
        <div className="card calisma-form">
          <div className="panel-baslik">
            <strong>Hikâye girdisi</strong>
            {turRozet && <span className="chip">{turRozet}</span>}
          </div>
          <label className="alan-etiket" htmlFor="hikaye-anlatim-metin">
            Yönetmenin hikâye anlatımı
          </label>
          <textarea
            id="hikaye-anlatim-metin"
            className="calisma-metin"
            rows={10}
            placeholder="Filmin hikâyesini, karakterlerini ve atmosferini buraya yazın..."
            value={anlatim}
            onChange={(e) => { setAnlatim(e.target.value); setAktarim(null); }}
          />
          {!anlatimKirli && story.anlatim.var && (
            <div className="row">
              <label>
                Anlatım türü
                <select className="giris" value={story.anlatim_tur?.tur ?? ''} onChange={(e) => void turSec(e.target.value as AnlatimTurAd)}>
                  <option value="" disabled>Tür seçin</option>
                  {Object.entries(TUR_AD).map(([id, ad]) => <option key={id} value={id}>{ad}</option>)}
                </select>
              </label>
              <span className="muted">{dogrudan ? turAciklamasi(story.anlatim_tur?.tur) : 'Sıradaki iş sinopsisi hazırlamak.'}</span>
            </div>
          )}
          <div className="row">
            <button
              type="button"
              className="btn main"
              disabled={!anlatim.trim() || !anlatimKirli || mesgul !== null}
              onClick={() => void anlatimiKaydet()}
            >
              {mesgul === 'anlatim' ? 'Kaydediliyor...' : 'Anlatımı kaydet'}
            </button>
            {story.anlatim.var && !anlatimKirli && (
              <button type="button" className="btn" onClick={() => setSekme(sonrakiSekme)}>
                {dogrudan ? 'Sahneler ve Senaryo’ya geç' : 'Sinopsis’e geç'}
              </button>
            )}
          </div>
        </div>
  );

  const sinopsisPaneli = dogrudan ? (
    <div className="card calisma-form">
      <p>Bu anlatım doğrudan plan ve sahnelere aktarılıyor.</p>
      <div><button className="btn main" type="button" onClick={() => setSekme('senaryo')}>Sahneler ve Senaryo’ya geç</button></div>
    </div>
  ) : (
        <div className="card calisma-form">
          <div className="panel-baslik">
            <strong>Sinopsis metni</strong>
            <span className={`rozet${sinRozet.sinif ? ` ${sinRozet.sinif}` : ''}`}>
              {sinRozet.metin}
            </span>
          </div>

          {sinopsisDurum === 'bayat' && (
            <div className="uyari-kutu">
              Anlatım değiştiği için sinopsis bayat. Yeniden üretin veya gözden geçirip kaydedin.
            </div>
          )}

          <label className="alan-etiket" htmlFor="hikaye-sinopsis-metin">
            Sinopsis metni
          </label>
          <textarea
            id="hikaye-sinopsis-metin"
            className="calisma-metin"
            rows={10}
            placeholder="Henüz sinopsis yok. Anlatımdan üretebilir veya doğrudan yazabilirsiniz."
            value={sinopsisMetin}
            onChange={(e) => setSinopsisMetin(e.target.value)}
          />

          <div className="row">
            <button
              type="button"
              className="btn"
              disabled={kirli || mesgul !== null || !story.anlatim.var}
              onClick={() => void sinopsisUret(sinopsisDurum !== 'yok')}
            >
              {mesgul === 'sinopsis-uret'
                ? 'Üretiliyor...'
                : sinopsisDurum === 'yok'
                  ? 'Sinopsis üret'
                  : 'Yeniden üret'}
            </button>
            <button
              type="button"
              className="btn main"
              disabled={!sinopsisKirli || !sinopsisMetin.trim() || anlatimKirli || senaryoKirli || mesgul !== null}
              onClick={() => void sinopsisKaydet()}
            >
              {mesgul === 'sinopsis-kaydet' ? 'Kaydediliyor...' : 'Sinopsisi kaydet'}
            </button>
          </div>

          {sinopsisDurum === 'taslak' && !sinopsisKirli && (
            <div className="alt-kutu">
              <label className="alan-etiket" htmlFor="hikaye-sinopsis-onay">
                Yönetmen onay notu
              </label>
              <input
                id="hikaye-sinopsis-onay"
                className="not"
                placeholder="Örn. Akış ve ton uygun, onaylıyorum"
                value={sinopsisOnayNotu}
                onChange={(e) => setSinopsisOnayNotu(e.target.value)}
              />
              <button
                type="button"
                className="btn main"
                disabled={kirli || !sinopsisOnayNotu.trim() || mesgul !== null}
                onClick={() => void sinopsisOnayla()}
              >
                {mesgul === 'sinopsis-onayla' ? 'Onaylanıyor...' : 'Sinopsisi onayla'}
              </button>
            </div>
          )}

          {sinopsisDurum === 'onayli' && story?.sinopsis?.onay?.not && (
            <p className="kucuk ok">Onay notu: {story.sinopsis.onay.not}</p>
          )}
        </div>
  );

  const senaryoPaneli = (
        <div className="studyo-bolum">
          <div className="card panel-baslik">
            <div>
              <strong>Senaryo sahneleri</strong>
              <div className="kucuk muted">
                {story?.senaryo
                  ? `${story.senaryo.detayli}/${story.senaryo.sahne} sahne ayrıntılı`
                  : 'Henüz sahne yok'}
              </div>
            </div>
            <div className="row">
              <span className={`rozet${senRozet.sinif ? ` ${senRozet.sinif}` : ''}`}>
                {senRozet.metin}
              </span>
              {sahneler.length === 0 && dogrudan ? (
                <button type="button" className="btn main small" disabled={kirli || mesgul !== null}
                  onClick={() => void planAktar(false)}>Plan ve sahneleri önizle</button>
              ) : sahneler.length === 0 ? (
                <button
                  type="button"
                  className="btn main small"
                  disabled={kirli || !sinopsisHazir || mesgul !== null}
                  onClick={() => void sahneListesiUret(false)}
                >
                  {mesgul === 'sahneler-uret' ? 'Üretiliyor...' : 'Sahne listesi üret'}
                </button>
              ) : (
                <>
                  {story && (story.senaryo.detayli < story.senaryo.sahne || senaryoDurum === 'bayat') && (
                    <button
                      type="button"
                      className="btn main small"
                      disabled={kirli || !sinopsisHazir || mesgul !== null}
                      onClick={() => void senaryoAyrintiUret(senaryoDurum === 'bayat')}
                    >
                      {mesgul === 'senaryo-uret' ? 'Üretiliyor…' : senaryoDurum === 'bayat' ? 'İlk geçişi yeniden üret' : 'İlk geçiş ayrıntılarını üret'}
                    </button>
                  )}
                  <button
                    type="button"
                    className="btn small"
                    disabled={!senaryoKirli || mesgul !== null}
                    onClick={() => void senaryoKaydet()}
                  >
                    {mesgul === 'senaryo-kaydet' ? 'Kaydediliyor...' : 'Senaryoyu kaydet'}
                  </button>
                </>
              )}
            </div>
          </div>

          {!sinopsisHazir && sahneler.length === 0 && (
            <div className="uyari-kutu row">
              <span>{anlatimKirli || !story.anlatim.var ? 'Önce anlatımı kaydedin.' : 'Sahne listesi için sinopsisi onaylayın.'}</span>
              <button type="button" className="btn small" onClick={() => setSekme(anlatimKirli || !story.anlatim.var ? 'anlatim' : 'sinopsis')}>
                {anlatimKirli || !story.anlatim.var ? 'Anlatım’ı aç' : 'Sinopsis’i aç'}
              </button>
            </div>
          )}

          {aktarim && (
            <div className="card calisma-form" role="status">
              <strong>Önizleme · {aktarim.planlar.length} plan, {aktarim.sahneler} sahne</strong>
              {aktarim.planlar.length > 0 && <p className="mono">{aktarim.planlar.join(', ')}</p>}
              {aktarim.atlanan.map((a) => <p key={a.id}>{a.id} · {a.neden}</p>)}
              {aktarim.planlar.length || aktarim.sahneler ? (
                <div><button className="btn main" type="button" disabled={kirli || mesgul !== null}
                  onClick={() => void planAktar(true)}>Plan ve sahneleri aktar</button></div>
              ) : <p>Aktarılacak yeni plan veya sahne yok.</p>}
            </div>
          )}

          {senaryoDurum === 'bayat' && (
            <div className="uyari-kutu">
              Hikâye girdisi değiştiği için senaryo bayat. Sahneleri gözden geçirip kaydedin veya yeniden
              üretin.
            </div>
          )}

          {sahneler.length === 0 ? (
            <div className="card">
              <p className="muted">Henüz sahne bulunmuyor.</p>
            </div>
          ) : (
            <div className="adim-kart-listesi">
              {sahneler.map((s, idx) => (
                <article key={s.id || `sahne-${s.no}-${idx}`} className="card calisma-form">
                  <div className="panel-baslik">
                    <div className="row" style={{ flex: 1 }}>
                      <span className="chip mono">#{s.no}</span>
                      <input
                        className="giris"
                        style={{ flex: 1, minWidth: 200 }}
                        aria-label={`Sahne ${s.no} başlığı`}
                        value={s.baslik}
                        onChange={(e) => sahneGuncelle(idx, { baslik: e.target.value })}
                      />
                    </div>
                    <div className="row">
                      <button
                        type="button"
                        className="btn small"
                        aria-label={`Sahne ${s.no} yukarı`}
                        disabled={idx === 0 || mesgul !== null}
                        onClick={() => sahneTasi(idx, -1)}
                      >
                        ↑
                      </button>
                      <button
                        type="button"
                        className="btn small"
                        aria-label={`Sahne ${s.no} aşağı`}
                        disabled={idx === sahneler.length - 1 || mesgul !== null}
                        onClick={() => sahneTasi(idx, 1)}
                      >
                        ↓
                      </button>
                      <button
                        type="button"
                        className="btn small tehlike"
                        aria-label={`Sahne ${s.no} sil`}
                        disabled={mesgul !== null}
                        onClick={() => sahneSil(idx)}
                      >
                        Sil
                      </button>
                    </div>
                  </div>

                  <div className="row">
                    {s.perde !== undefined && s.perde !== '' && (
                      <span className="rozet vurgu">{perdeBasligi(s.perde)}</span>
                    )}
                    {s.mekan && <span className="rozet">Mekân: {s.mekan}</span>}
                    {s.saat && <span className="rozet">Saat: {s.saat}</span>}
                    {(s.karakterler ?? []).map((k) => (
                      <span key={`k-${k}`} className="rozet">
                        {k}
                      </span>
                    ))}
                    {(s.nesneler ?? []).map((n) => (
                      <span key={`n-${n}`} className="rozet">
                        {n}
                      </span>
                    ))}
                  </div>

                  {s.detay ? (
                    <>
                      <label className="alan-etiket" htmlFor={`sahne-olay-${s.no}`}>
                        Sahne olayı
                      </label>
                      <textarea
                        id={`sahne-olay-${s.no}`}
                        className="calisma-metin"
                        rows={3}
                        aria-label={`Sahne ${s.no} olayı`}
                        value={s.olay ?? ''}
                        onChange={(e) => sahneGuncelle(idx, { olay: e.target.value })}
                      />
                      {(s.replik ?? []).length > 0 && (
                        <ul className="adimlar">
                          {(s.replik ?? []).map((r, ri) => (
                            <li key={`${s.no}-r-${ri}`}>
                              <strong>{r.kim}</strong>
                              <span>{r.soz}</span>
                            </li>
                          ))}
                        </ul>
                      )}
                    </>
                  ) : (
                    <p className="kucuk muted">{s.ozet || 'Sahne ayrıntısı henüz yazılmadı.'}</p>
                  )}

                  {yenidenYazNo === s.no ? (
                    <div className="alt-kutu">
                      <input
                        className="not"
                        aria-label={`Sahne ${s.no} yeniden yazma notu`}
                        placeholder="Örn. Diyalogsuz olsun, gerilim daha erken başlasın"
                        value={yenidenYazNotu}
                        onChange={(e) => setYenidenYazNotu(e.target.value)}
                      />
                      <div className="row">
                        <button
                          type="button"
                          className="btn main small"
                          disabled={!yenidenYazNotu.trim() || mesgul !== null}
                          onClick={() => void sahneYenidenYaz(s.no)}
                        >
                          {mesgul === `sahne-${s.no}` ? 'Yazılıyor...' : 'Notla yeniden yaz'}
                        </button>
                        <button
                          type="button"
                          className="btn small"
                          onClick={() => {
                            setYenidenYazNo(null);
                            setYenidenYazNotu('');
                          }}
                        >
                          Vazgeç
                        </button>
                      </div>
                    </div>
                  ) : (
                    <div className="row">
                      <button
                        type="button"
                        className="btn small"
                        disabled={!sinopsisHazir || senaryoKirli || mesgul !== null}
                        onClick={() => {
                          setYenidenYazNo(s.no);
                          setYenidenYazNotu('');
                        }}
                      >
                        Notla yeniden yaz
                      </button>
                    </div>
                  )}
                </article>
              ))}
            </div>
          )}

          {sahneler.length > 0 &&
            senaryoDurum !== 'onayli' &&
            !kirli &&
            story &&
            story.senaryo.detayli === story.senaryo.sahne && (
              <details className="card">
                <summary>Senaryoyu ayrıca onayla</summary>
                <label className="alan-etiket" htmlFor="hikaye-senaryo-onay">
                  Senaryo yönetmen onay notu
                </label>
                <input
                  id="hikaye-senaryo-onay"
                  className="not"
                  placeholder="Örn. Sahneler ve tempo onaylı"
                  value={senaryoOnayNotu}
                  onChange={(e) => setSenaryoOnayNotu(e.target.value)}
                />
                <button
                  type="button"
                  className="btn main"
                  disabled={!senaryoOnayNotu.trim() || mesgul !== null}
                  onClick={() => void senaryoOnayla()}
                >
                  {mesgul === 'senaryo-onayla' ? 'Onaylanıyor...' : 'Senaryoyu onayla'}
                </button>
              </details>
            )}

          {senaryoDurum === 'onayli' && story?.senaryo?.onay?.not && (
            <p className="kucuk ok">Senaryo onay notu: {story.senaryo.onay.not}</p>
          )}
        </div>
  );

  const sekanslarPaneli = (
        <div className="studyo-bolum" aria-label="Perdelere göre sekans özeti">
          {sekansGruplari.length === 0 ? (
            <div className="card">
              <p className="muted">Sekans görünümü için önce senaryo sahneleri oluşturulmalıdır.</p>
            </div>
          ) : (
            sekansGruplari.map((grup) => (
              <article key={grup.perde} className="card">
                <div className="panel-baslik alt-bosluk">
                  <strong>{grup.perde}</strong>
                  <span className="chip">
                    {grup.sahneler.length} sahne
                    {grup.toplamSure > 0 ? ` · ${grup.toplamSure} sn` : ''}
                  </span>
                </div>
                <ul className="adimlar">
                  {grup.sahneler.map((s) => (
                    <li key={s.id || `sek-${s.no}`}>
                      <span className="mono">
                        #{s.no} · {s.baslik}
                      </span>
                      <span className="muted">
                        {[s.mekan, s.saat, s.ozet || s.olay].filter(Boolean).join(' · ') ||
                          'Özet yok'}
                      </span>
                    </li>
                  ))}
                </ul>
              </article>
            ))
          )}
        </div>
  );

  return (
    <section className={`studyo-bolum${saltOkunur ? ' calisma-okuma' : ''}`} aria-label="Hikâye çalışma ekranı">
      <CalismaMesaji hata={hata} bildirim={bildirim} />
      {mesgul && <p role="status" className="muted">{mesgul.includes('uret') ? 'Hikâye işi yürütülüyor…' : 'İşlem sürüyor…'}</p>}
      <CalismaSekmeleri ad="Hikâye sekmeleri" secili={sekme} onSec={setSekme} yanIslem={yenile}
        sekmeler={[
          ['anlatim', 'Anlatım', panel(anlatimPaneli)],
          ['sinopsis', 'Sinopsis', panel(sinopsisPaneli)],
          ['senaryo', `Sahneler ve Senaryo (${sahneler.length})`, panel(senaryoPaneli)],
          ['sekanslar', `Sekanslar (${sekansGruplari.length})`, sekanslarPaneli],
        ]}
      />
    </section>
  );
}
