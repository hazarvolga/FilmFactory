import { useCallback, useEffect, useMemo, useRef, useState, type JSX } from 'react';
import type { AudioData, MusicData } from '../../types';
import { mediaUrl } from '../api';
import { PlanListesi, type PlanSatiri } from '../hub/PlanListesi';
import { SagPanel } from '../hub/SagPanel';
import { UcKolon } from '../hub/UcKolon';
import { YerTutucu } from '../hub/YerTutucu';
import { usePlanSecimi } from '../hub/usePlanSecimi';
import { sureYaz } from './AnimatikHub';
import { SkorSesEkrani } from './SkorSesEkrani';
import { DalgaFormu, KanalSeridi, MikserKanali } from './SkorSesKanal';
import type { HubEkranProps } from './StoryboardHub';

export interface BusDurum {
  gain_db: number;
  mute: boolean;
  solo: boolean;
}
export interface SesKatmani {
  bus: string;
  ad: string;
  dosya: string | null;
  at: number;
  sureSn: number | null;
}
export interface SesKanali {
  bus: string;
  ad: string;
  katmanlar: SesKatmani[];
}
type MiksPlani = AudioData['mix_plan'];
interface OlcumYaniti {
  measurement?: { integrated_lufs?: number; target_lufs?: number } | null;
}

const KANALLAR: ReadonlyArray<{ bus: string; ad: string; hepGorunur: boolean }> = [
  { bus: 'dialogue', ad: 'Diyalog', hepGorunur: true },
  { bus: 'effects', ad: 'Efekt', hepGorunur: true },
  { bus: 'foley', ad: 'Foley', hepGorunur: false },
  { bus: 'ambience', ad: 'Ortam', hepGorunur: true },
  { bus: 'music', ad: 'Müzik', hepGorunur: true },
];
const ROL_KANALI: Readonly<Record<string, string>> = { vo: 'dialogue', sfx: 'effects', muzik: 'music' };
const DIGER = 'diger';
const VARSAYILAN_BUS: BusDurum = { gain_db: 0, mute: false, solo: false };
const KAYIT_GECIKMESI_MS = 300;
const HEDEF_LUFS = -14;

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

function kanalKimligi(ham: string): string {
  const bus = ROL_KANALI[ham] ?? ham;
  return KANALLAR.some((k) => k.bus === bus) ? bus : DIGER;
}

/** Miks planı katmanları varsa onları, yoksa kurgu ses şeridini tek biçime çevirir. */
export function katmanlariTopla(ses: AudioData | null): SesKatmani[] {
  const plan = ses?.mix_plan?.katmanlar ?? [];
  if (plan.length > 0) {
    return plan.map((k) => ({
      bus: kanalKimligi(k.bus || 'effects'),
      ad: k.file.split('/').pop() ?? k.file,
      dosya: k.file,
      at: Number(k.at) || 0,
      sureSn: null,
    }));
  }
  return (ses?.timeline?.katmanlar ?? []).map((k) => ({
    bus: kanalKimligi(k.rol),
    ad: k.ad,
    dosya: k.var ? k.rel_path : null,
    at: Number(k.at) || 0,
    sureSn: k.sure,
  }));
}

/** Katmanları kanal satırlarına böler; ana kanallar boş olsa da listede kalır. */
export function kanallaraAyir(katmanlar: SesKatmani[]): SesKanali[] {
  const satirlar = KANALLAR.map((k) => ({ ...k, katmanlar: katmanlar.filter((x) => x.bus === k.bus) }))
    .filter((k) => k.hepGorunur || k.katmanlar.length > 0)
    .map(({ bus, ad, katmanlar: ks }) => ({ bus, ad, katmanlar: ks }));
  const diger = katmanlar.filter((x) => x.bus === DIGER);
  return diger.length > 0 ? [...satirlar, { bus: DIGER, ad: 'Diğer', katmanlar: diger }] : satirlar;
}

function busDurumlari(plan: MiksPlani | undefined): Record<string, BusDurum> {
  return Object.fromEntries(
    Object.entries(plan?.bus_durum ?? {}).map(([bus, d]) => [bus, { ...VARSAYILAN_BUS, ...d }]),
  );
}

/** Skor ve ses HUB: cue listesi, oynatıcı, dalga formlu kanal şeridi ve mikser. Eski ekran Gelişmiş sekmesinde. */
export function SkorSesHub({ slug, onDegisti, saltOkunur = false }: HubEkranProps): JSX.Element {
  const [muzik, setMuzik] = useState<MusicData | null>(null);
  const [ses, setSes] = useState<AudioData | null>(null);
  const [muzikHata, setMuzikHata] = useState<string | null>(null);
  const [hata, setHata] = useState<string | null>(null);
  const [bildirim, setBildirim] = useState<string | null>(null);
  const [islem, setIslem] = useState(false);
  const [olcum, setOlcum] = useState<number | null>(null);
  const [bus, setBus] = useState<Record<string, BusDurum>>({});
  const [sureler, setSureler] = useState<Record<string, number>>({});
  const kayitli = useRef<Record<string, BusDurum>>({});
  const bekleyen = useRef<Record<string, Partial<BusDurum>>>({});
  const zamanlayici = useRef<Record<string, number>>({});
  const base = `/api/projects/${encodeURIComponent(slug)}`;

  const sesiUygula = useCallback((veri: AudioData) => {
    setSes(veri);
    kayitli.current = busDurumlari(veri.mix_plan);
  }, []);

  const yukle = useCallback(async () => {
    try {
      setMuzik(await istekJson<MusicData>(`${base}/music`));
      setMuzikHata(null);
    } catch (err: unknown) {
      setMuzikHata(err instanceof Error ? err.message : 'Müzik bilgisi okunamadı.');
    }
    try {
      const veri = await istekJson<AudioData>(`${base}/audio`);
      sesiUygula(veri);
      setBus(busDurumlari(veri.mix_plan));
      setHata(null);
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Ses bilgisi okunamadı.');
    }
  }, [base, sesiUygula]);

  useEffect(() => {
    void yukle();
  }, [yukle]);

  useEffect(() => () => Object.values(zamanlayici.current).forEach((z) => window.clearTimeout(z)), []);

  const cueler = muzik?.cues ?? [];
  const { secili, sec } = usePlanSecimi(cueler.map((c) => c.id));
  const seciliCue = cueler.find((c) => c.id === secili) ?? null;
  const cueSesi = seciliCue?.secili || seciliCue?.maket || null;

  const katmanlar = useMemo(() => katmanlariTopla(ses), [ses]);
  const kanallar = useMemo(() => kanallaraAyir(katmanlar), [katmanlar]);
  const toplamSn = Math.max(
    Number(ses?.mix_plan?.sure) || 0,
    ses?.timeline?.toplam_sn ?? 0,
    ...katmanlar.map((k) => k.at + (k.sureSn ?? (k.dosya ? sureler[k.dosya] : 0) ?? 0)),
    1,
  );

  const sureGeldi = useCallback((dosya: string, sn: number) => {
    setSureler((onceki) => (onceki[dosya] === sn ? onceki : { ...onceki, [dosya]: sn }));
  }, []);

  const kanaliGonder = async (kanal: string) => {
    const govde = bekleyen.current[kanal];
    if (!govde) return;
    bekleyen.current = { ...bekleyen.current, [kanal]: undefined } as Record<string, Partial<BusDurum>>;
    try {
      const res = await istekJson<{ audio: AudioData }>(`${base}/audio/mix-plan/bus/${encodeURIComponent(kanal)}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(govde),
      });
      sesiUygula(res.audio);
      setHata(null);
      onDegisti?.();
    } catch (err: unknown) {
      setBus((onceki) => ({ ...onceki, [kanal]: kayitli.current[kanal] ?? VARSAYILAN_BUS }));
      setHata(err instanceof Error ? err.message : 'Kanal ayarı kaydedilemedi.');
    }
  };

  const kanaliDegistir = (kanal: string, degisiklik: Partial<BusDurum>, gecikmeMs: number) => {
    setBus((onceki) => ({ ...onceki, [kanal]: { ...(onceki[kanal] ?? VARSAYILAN_BUS), ...degisiklik } }));
    bekleyen.current = { ...bekleyen.current, [kanal]: { ...bekleyen.current[kanal], ...degisiklik } };
    window.clearTimeout(zamanlayici.current[kanal]);
    zamanlayici.current = { ...zamanlayici.current, [kanal]: window.setTimeout(() => void kanaliGonder(kanal), gecikmeMs) };
  };

  const miksiOnizle = async () => {
    setIslem(true);
    setHata(null);
    setBildirim(null);
    try {
      const res = await istekJson<{ audio: AudioData }>(`${base}/audio/mix/render`, { method: 'POST' });
      sesiUygula(res.audio);
      setOlcum(null);
      setBildirim('Miks hazır. Son miks oynatıcısından dinleyebilirsiniz.');
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Miks oluşturulamadı.');
    } finally {
      setIslem(false);
    }
  };

  const olcumYap = async () => {
    if (!ses?.latest_mix_rel) return;
    setIslem(true);
    setHata(null);
    try {
      const res = await istekJson<OlcumYaniti>(`${base}/audio/measure`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ rel_path: ses.latest_mix_rel }),
      });
      const deger = res.measurement?.integrated_lufs;
      setOlcum(typeof deger === 'number' ? deger : null);
      if (typeof deger !== 'number') setHata('Ölçüm sonucu okunamadı.');
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Ölçüm yapılamadı.');
    } finally {
      setIslem(false);
    }
  };

  const satirlar: PlanSatiri[] = cueler.map((c) => ({
    id: c.id,
    baslik: c.sahne ? `${c.id} · ${c.sahne}` : c.id,
    altBaslik: sureYaz((Number(c.cikis) || 0) - (Number(c.giris) || 0)),
    rozet: c.secili ? { durum: 'hazir', metin: 'Seçili' } : c.maket ? { durum: 'bekliyor', metin: 'Maket' } : undefined,
  }));

  const orta = (
    <div className="hub-sb-orta">
      {muzikHata ? <p className="hub-ozet-hata" role="alert">{muzikHata}</p> : null}
      {hata ? <p className="hub-ozet-hata" role="alert">{hata}</p> : null}
      {muzik !== null && cueler.length === 0 ? (
        <YerTutucu baslik="Henüz müzik cue'su yok" aciklama="Cue listesi oluşunca burada dinleyebilirsiniz." oran="4/3" />
      ) : seciliCue && cueSesi ? (
        <audio key={cueSesi} controls src={mediaUrl(slug, cueSesi)} aria-label={`Cue ${seciliCue.id}`} className="hub-ses-oynatici" />
      ) : seciliCue ? (
        <p className="hub-ses-cuebos"><strong>Bu cue için ses yok</strong> Maket ya da aday üretilince burada çalınır.</p>
      ) : null}
      {ses?.latest_mix_rel ? (
        <label className="hub-ses-sonmiks">
          <span>Son miks</span>
          <audio key={ses.latest_mix_rel} controls src={mediaUrl(slug, ses.latest_mix_rel)} aria-label="Son miks" className="hub-ses-oynatici" />
        </label>
      ) : null}
      {ses !== null ? (
        <KanalSeridi
          kanallar={kanallar}
          toplamSn={toplamSn}
          sureler={sureler}
          durumlar={bus}
          dalga={(dosya) => <DalgaFormu slug={slug} dosya={dosya} onSure={sureGeldi} />}
        />
      ) : null}
    </div>
  );

  const mikser = (
    <div className="hub-ses-mikser">
      <dl className="hub-sb-dl">
        <dt>Hedef</dt><dd>{`${HEDEF_LUFS} LUFS (yayın hedefi)`}</dd>
        <dt>Son ölçüm</dt><dd>{olcum === null ? 'Ölçülmedi' : `${olcum} LUFS`}</dd>
      </dl>
      <div className="hub-ses-fader-sira">
        {kanallar.filter((k) => k.bus !== DIGER).map((k) => (
          <MikserKanali
            key={k.bus}
            ad={k.ad}
            durum={bus[k.bus] ?? VARSAYILAN_BUS}
            devreDisi={saltOkunur || ses === null}
            onSeviye={(db) => kanaliDegistir(k.bus, { gain_db: db }, KAYIT_GECIKMESI_MS)}
            onSessiz={(acik) => kanaliDegistir(k.bus, { mute: acik }, 0)}
            onSolo={(acik) => kanaliDegistir(k.bus, { solo: acik }, 0)}
          />
        ))}
      </div>
      <p className="hub-ses-not">Seviye, sessiz ve solo bir sonraki miks önizlemesinde duyulur.</p>
      {bildirim ? <p role="status" className="hub-sb-eylem">{bildirim}</p> : null}
    </div>
  );

  return (
    <UcKolon
      sol={
        <PlanListesi
          baslik="Müzik cue'ları"
          satirlar={satirlar}
          secili={secili}
          onSec={sec}
          bos={<p className="hub-ozet-bos">{muzikHata && muzik === null ? "Cue'lar okunamadı" : 'Cue yok'}</p>}
        />
      }
      solBaslik="Müzik cue'ları"
      orta={orta}
      ortaBaslik="Skor ve ses"
      sag={
        <SagPanel
          baslik="Mikser"
          ayrinti={mikser}
          gelismis={
            <fieldset className="calisma-fieldset" disabled={saltOkunur}>
              <SkorSesEkrani slug={slug} onDegisti={onDegisti} />
            </fieldset>
          }
          eylem={
            <>
              <button type="button" className="btn main" disabled={saltOkunur || islem || katmanlar.length === 0} onClick={() => void miksiOnizle()}>
                Miksi önizle
              </button>
              <button type="button" className="btn" disabled={saltOkunur || islem || !ses?.latest_mix_rel} onClick={() => void olcumYap()}>
                Ölçüm yap
              </button>
            </>
          }
        />
      }
    />
  );
}
