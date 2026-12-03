import { useCallback, useEffect, useState, type JSX } from 'react';
import type { Approvals, EditOverview, PickupListesi } from '../../types';
import { mediaUrl } from '../api';
import { PlanListesi, type PlanSatiri } from '../hub/PlanListesi';
import { Rozet } from '../hub/Rozet';
import { SagPanel } from '../hub/SagPanel';
import { UcKolon } from '../hub/UcKolon';
import { YerTutucu } from '../hub/YerTutucu';
import { usePlanSecimi } from '../hub/usePlanSecimi';
import { sureYaz } from './AnimatikHub';
import { KurguEkrani } from './KurguEkrani';
import type { HubEkranProps } from './StoryboardHub';

type DisaAktarim = EditOverview['exports'][number];
interface Klip {
  id: string;
  shot: string;
  sureSn: number;
  gorsel: string | null;
  not: string;
}

const VIDEO_UZANTILARI: ReadonlySet<string> = new Set(['mp4', 'mov', 'm4v', 'webm']);
const VARSAYILAN_FPS = 24;
/** Eski ekranın ilk durum değerleri: Kaba kurgu çıkar aynı gövdeyi gönderir. */
const KABA_KURGU_GOVDESI = { render_yok: false, katman_bindir: false, mute_clip_audio: true } as const;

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

/** Dışa aktarımlardan en yeni video; kurgu yazılımı dosyaları (zaman çizelgesi biçimleri) atlanır. */
export function sonKurguVideosu(disaAktarimlar: ReadonlyArray<DisaAktarim>): DisaAktarim | null {
  const videolar = disaAktarimlar.filter((d) => VIDEO_UZANTILARI.has(d.ext.replace(/^\./, '').toLowerCase()));
  return videolar.reduce<DisaAktarim | null>((en, d) => (!en || (d.mtime ?? 0) > (en.mtime ?? 0) ? d : en), null);
}

function resimKilitli(onay: Approvals | null): boolean {
  if (!onay) return false;
  const kaynak = onay.kaynak as { picture_lock?: string } | undefined;
  if (kaynak && 'picture_lock' in kaynak) return Boolean(kaynak.picture_lock);
  const kapi = onay.kapilar?.find((k) => k.ad === 'picture_lock' || k.ad === 'picture-lock' || k.ad === 'kilit_2');
  return Boolean(kapi && !kapi.sorun);
}

function klipleriTopla(edit: EditOverview | null): Klip[] {
  const fps = edit?.edit_json.fps || VARSAYILAN_FPS;
  return (edit?.edit_json.klipler ?? []).map((k, i) => {
    const meta = edit?.clip_meta?.find((m) => m.shot === k.shot);
    return {
      id: `${k.shot ?? 'klip'}-${i}`,
      shot: k.shot ?? `Klip ${i + 1}`,
      sureSn: Math.max(((k.cikis ?? 0) - (k.giris ?? 0)) / fps, 0),
      gorsel: meta?.thumb_rel_path ?? null,
      not: meta?.notes_tr ?? '',
    };
  });
}

/** Kurgu HUB: solda klipler, ortada son kurgu videosu ve klip şeridi, sağda kurgu eylemleri ve resim kilidi. */
export function KurguHub({ slug, onDegisti, saltOkunur = false }: HubEkranProps): JSX.Element {
  const [edit, setEdit] = useState<EditOverview | null>(null);
  const [onay, setOnay] = useState<Approvals | null>(null);
  const [pickup, setPickup] = useState<PickupListesi | null>(null);
  const [hata, setHata] = useState<string | null>(null);
  const [okunamadi, setOkunamadi] = useState(false);
  const [bildirim, setBildirim] = useState<string | null>(null);
  const [islem, setIslem] = useState(false);
  const [kilitNotu, setKilitNotu] = useState('');
  const base = `/api/projects/${encodeURIComponent(slug)}`;

  const yukle = useCallback(async () => {
    const [e, o, p] = await Promise.allSettled([
      istekJson<EditOverview>(`${base}/edit`),
      istekJson<Approvals>(`${base}/approvals`),
      istekJson<PickupListesi>(`${base}/pickup`),
    ]);
    if (e.status === 'fulfilled') {
      setEdit(e.value);
      setOkunamadi(false);
      setHata(null);
    } else {
      setOkunamadi(true);
      setHata(e.reason instanceof Error ? e.reason.message : 'Kurgu bilgisi okunamadı.');
    }
    setOnay(o.status === 'fulfilled' ? o.value : null);
    setPickup(p.status === 'fulfilled' ? p.value : null);
  }, [base]);

  useEffect(() => {
    void yukle();
  }, [yukle]);

  const klipler = klipleriTopla(edit);
  const { secili, sec } = usePlanSecimi(klipler.map((k) => k.id));
  const video = sonKurguVideosu(edit?.exports ?? []);
  const kilitli = resimKilitli(onay);
  const toplamSn = klipler.reduce((t, k) => t + k.sureSn, 0);
  const bekleyenEkCekim = (pickup?.pickups ?? []).filter((p) => p.durum === 'bekliyor').length;

  const calistir = async (is: () => Promise<void>, hataMetni: string) => {
    setIslem(true);
    setHata(null);
    setBildirim(null);
    try {
      await is();
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : hataMetni);
    } finally {
      setIslem(false);
    }
  };

  const doldur = () =>
    calistir(async () => {
      const res = await istekJson<{ clip_count: number; edit: EditOverview }>(`${base}/edit/sync-selected`, { method: 'POST' });
      setEdit(res.edit);
      setBildirim(`Kurgu seçili take'lerle dolduruldu (${res.clip_count} klip).`);
    }, "Seçili take'ler kurguya alınamadı.");

  const kabaKurgu = () =>
    calistir(async () => {
      await istekJson(`${base}/edit/rough`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(KABA_KURGU_GOVDESI),
      });
      setBildirim('Kaba kurgu başladı. İlerlemeyi iş kuyruğundan izleyebilirsiniz.');
    }, 'Kaba kurgu başlatılamadı.');

  const kilitle = () =>
    calistir(async () => {
      const res = await istekJson<Approvals & { kilit_uyarisi?: string }>(`${base}/approvals/picture-lock`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ note: kilitNotu.trim() }),
      });
      setOnay(res);
      setKilitNotu('');
      setBildirim(res.kilit_uyarisi ? `Resim kilidi onaylandı. ${res.kilit_uyarisi}` : 'Resim kilidi onaylandı.');
    }, 'Resim kilidi onaylanamadı.');

  const kilidiKaldir = () =>
    calistir(async () => {
      setOnay(await istekJson<Approvals>(`${base}/approvals/picture-lock`, { method: 'DELETE' }));
      setBildirim('Resim kilidi kaldırıldı.');
    }, 'Resim kilidi kaldırılamadı.');

  const satirlar: PlanSatiri[] = klipler.map((k) => ({
    id: k.id,
    baslik: k.shot,
    altBaslik: k.not ? `${sureYaz(k.sureSn)} · ${k.not}` : sureYaz(k.sureSn),
    gorselUrl: k.gorsel ? mediaUrl(slug, k.gorsel) : null,
  }));

  const orta = (
    <div className="hub-sb-orta">
      {hata ? <p className="hub-ozet-hata" role="alert">{hata}</p> : null}
      {video ? (
        <video key={video.rel_path} controls src={mediaUrl(slug, video.rel_path)} className="hub-master-video" aria-label={`Kurgu ${video.name}`} />
      ) : edit ? (
        <YerTutucu baslik="Henüz kurgu videosu yok" aciklama="Seçili take'leri kurguya alıp kaba kurgu çıkarınca burada izlersiniz." />
      ) : null}
      {klipler.length > 0 ? (
        <div role="group" aria-label="Klip şeridi" className="hub-anim-serit">
          {klipler.map((k) => (
            <button
              key={k.id}
              type="button"
              title={`${k.shot} · ${sureYaz(k.sureSn)}`}
              className={`hub-anim-plan${k.id === secili ? ' on' : ''}`}
              style={{ flexGrow: Math.max(k.sureSn, 0.5) }}
              onClick={() => sec(k.id)}
            >
              {k.gorsel ? <img src={mediaUrl(slug, k.gorsel)} alt="" /> : <small>{k.shot}</small>}
            </button>
          ))}
        </div>
      ) : null}
    </div>
  );

  const ayrinti = (
    <div className="hub-master-ayar">
      <dl className="hub-sb-dl">
        <dt>Klip</dt>
        <dd>{klipler.length}</dd>
        <dt>Süre</dt>
        <dd>{sureYaz(toplamSn)}</dd>
        <dt>Ek çekim</dt>
        <dd>{pickup ? `${bekleyenEkCekim} bekliyor` : 'Okunamadı'}</dd>
        <dt>Resim kilidi</dt>
        <dd>{kilitli ? <Rozet durum="hazir">Onaylı</Rozet> : <Rozet durum="bekliyor">Bekliyor</Rozet>}</dd>
      </dl>
      {kilitli ? (
        <button type="button" className="btn" disabled={saltOkunur || islem} onClick={() => void kilidiKaldir()}>
          Kilidi kaldır
        </button>
      ) : (
        <div className="hub-kurgu-kilit">
          <label htmlFor="kurgu-kilit-notu">Kilit notunuz</label>
          <textarea id="kurgu-kilit-notu" rows={2} value={kilitNotu} disabled={saltOkunur} placeholder="Kesim son hâlinde, çünkü..." onChange={(e) => setKilitNotu(e.target.value)} />
          <button type="button" className="btn" disabled={saltOkunur || islem || !kilitNotu.trim()} onClick={() => void kilitle()}>
            Resim kilidini onayla
          </button>
          <p className="hub-ses-not">Skor ve son miks kilitli kesime oturur.</p>
        </div>
      )}
      <p className="hub-ses-not">Kurgu stili, kinetik fragman ve ek çekim kayıtları Gelişmiş sekmesinde.</p>
      {bildirim ? <p role="status" className="hub-sb-eylem">{bildirim}</p> : null}
    </div>
  );

  return (
    <UcKolon
      sol={
        <PlanListesi
          baslik="Klipler"
          satirlar={satirlar}
          secili={secili}
          onSec={sec}
          bos={<p className="hub-ozet-bos">{okunamadi ? 'Klipler okunamadı' : 'Klip yok'}</p>}
        />
      }
      solBaslik="Klipler"
      orta={orta}
      ortaBaslik="Kurgu önizleme"
      sag={
        <SagPanel
          baslik="Kurgu"
          ayrinti={ayrinti}
          gelismis={
            <fieldset className="calisma-fieldset" disabled={saltOkunur}>
              <KurguEkrani slug={slug} onDegisti={onDegisti} />
            </fieldset>
          }
          eylem={
            <>
              <button type="button" className="btn main" disabled={saltOkunur || islem || klipler.length === 0} onClick={() => void kabaKurgu()}>
                Kaba kurgu çıkar
              </button>
              <button type="button" className="btn" disabled={saltOkunur || islem} onClick={() => void doldur()}>
                Seçili take'lerden doldur
              </button>
            </>
          }
        />
      }
    />
  );
}
