import { useCallback, useEffect, useMemo, useState, type JSX } from 'react';
import type { MusicData } from '../../types';
import { isGunluguneAboneOl, mediaUrl } from '../api';
import { PlanListesi, type PlanSatiri } from '../hub/PlanListesi';
import { SagPanel } from '../hub/SagPanel';
import { UcKolon } from '../hub/UcKolon';
import { YerTutucu } from '../hub/YerTutucu';
import { usePlanSecimi } from '../hub/usePlanSecimi';
import { AnimatikEkrani } from './AnimatikEkrani';
import type { HubEkranProps } from './StoryboardHub';

interface Plan {
  id: string;
  scene: number | null;
  duration_s: number;
  purpose: string;
  keyframe: string | null;
}
interface SbVerisi {
  fps: number;
  shots: Plan[];
  animatics: { name: string; rel_path: string }[];
}
export interface Sekans {
  id: string;
  baslik: string;
  sureSn: number;
  kapak: string | null;
  planIdleri: string[];
}

const ZOOMLAR = ['1.00', '1.04', '1.06', '1.10'] as const;
const CIP_SINIRI = 6;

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

export function sureYaz(sn: number): string {
  const t = Math.max(0, Math.round(sn));
  return `${String(Math.floor(t / 60)).padStart(2, '0')}:${String(t % 60).padStart(2, '0')}`;
}

/** Planları `scene` alanına göre sekanslara ayırır (sahnesizler tek grupta). */
export function sekanslaraAyir(planlar: Plan[]): Sekans[] {
  const gruplar = new Map<string, Plan[]>();
  for (const p of planlar) {
    const anahtar = p.scene === null || p.scene === undefined ? 'sahnesiz' : String(p.scene);
    gruplar.set(anahtar, [...(gruplar.get(anahtar) ?? []), p]);
  }
  return [...gruplar.entries()].map(([anahtar, ps]) => ({
    id: anahtar,
    baslik: anahtar === 'sahnesiz' ? 'Sahnesiz planlar' : `Sekans ${anahtar} · ${ps[0]?.purpose || 'Amaç yok'}`,
    sureSn: ps.reduce((t, p) => t + (Number(p.duration_s) || 0), 0),
    kapak: ps.find((p) => p.keyframe)?.keyframe ?? null,
    planIdleri: ps.map((p) => p.id),
  }));
}

/** Animatik HUB: sekans listesi, oynatıcı, plan şeridi, tempo ve süre. Eski ekran Gelişmiş sekmesinde. */
export function AnimatikHub({ slug, onDegisti, saltOkunur = false }: HubEkranProps): JSX.Element {
  const [veri, setVeri] = useState<SbVerisi | null>(null);
  const [muzik, setMuzik] = useState<MusicData | null>(null);
  const [hata, setHata] = useState<string | null>(null);
  const [bildirim, setBildirim] = useState<string | null>(null);
  const [zoom, setZoom] = useState<string>('1.06');
  const [muzikYol, setMuzikYol] = useState('');
  const [islem, setIslem] = useState(false);
  const base = `/api/projects/${encodeURIComponent(slug)}`;

  const yukle = useCallback(async () => {
    try {
      setVeri(await istekJson<SbVerisi>(`${base}/storyboard`));
      setHata(null);
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Animatik bilgisi okunamadı.');
    }
    try {
      setMuzik(await istekJson<MusicData>(`${base}/music`));
    } catch {
      setMuzik(null);
    }
  }, [base]);

  useEffect(() => {
    void yukle();
  }, [yukle]);

  const planlar = veri?.shots ?? [];
  const sekanslar = useMemo(() => sekanslaraAyir(planlar), [planlar]);
  const { secili, sec } = usePlanSecimi(sekanslar.map((s) => s.id));
  const seciliSekans = sekanslar.find((s) => s.id === secili) ?? null;
  const toplamSn = planlar.reduce((t, p) => t + (Number(p.duration_s) || 0), 0);
  const animatik = veri?.animatics?.[0] ?? null;
  const muzikSecenekleri = useMemo(
    () => [...new Set([muzik?.mx_tam_rel, ...(muzik?.cues ?? []).map((c) => c.maket)].filter((x): x is string => Boolean(x)))],
    [muzik],
  );

  const uret = async () => {
    setIslem(true);
    setHata(null);
    setBildirim(null);
    const govde: { zoom: number; muzik_rel_path?: string } = { zoom: Number(zoom) };
    if (muzikYol) govde.muzik_rel_path = muzikYol;
    try {
      const res = await istekJson<{ job_id: string }>(`${base}/storyboard/animatic`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(govde),
      });
      setBildirim(`Animatik üretimi başlatıldı (İş: ${res.job_id}).`);
      if (typeof EventSource !== 'undefined') {
        isGunluguneAboneOl(res.job_id, (ev) => {
          if (ev.type === 'done') {
            void yukle();
            onDegisti?.();
          }
        });
      }
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Animatik üretimi başlatılamadı.');
    } finally {
      setIslem(false);
    }
  };

  const satirlar: PlanSatiri[] = sekanslar.map((s) => ({
    id: s.id,
    baslik: s.baslik,
    altBaslik: `${s.planIdleri.length} plan · ${sureYaz(s.sureSn)}`,
    gorselUrl: s.kapak ? mediaUrl(slug, s.kapak) : null,
  }));

  const cip = (etiket: string, secili: boolean, tikla: () => void) => (
    <button key={etiket} type="button" role="radio" aria-checked={secili} className={secili ? 'on' : ''} onClick={tikla}>
      {etiket}
    </button>
  );

  const ayrinti = (
    <div className="hub-sb-ayrinti">
      <dl className="hub-sb-dl">
        <dt>FPS</dt><dd>{veri?.fps ?? 24} fps</dd>
        <dt>Süre</dt><dd>{sureYaz(toplamSn)}</dd>
      </dl>
      <h3 className="hub-sb-alt">Kamera yakınlaştırma</h3>
      <div role="radiogroup" aria-label="Kamera yakınlaştırma" className="pick">
        {ZOOMLAR.map((z) => cip(z, zoom === z, () => setZoom(z)))}
      </div>
      <h3 className="hub-sb-alt">Geçici müzik</h3>
      {muzikSecenekleri.length === 0 ? (
        <p className="hub-ozet-bos">Müzik dosyası yok.</p>
      ) : muzikSecenekleri.length < CIP_SINIRI ? (
        <div role="radiogroup" aria-label="Geçici müzik" className="pick">
          {cip('Yok', muzikYol === '', () => setMuzikYol(''))}
          {muzikSecenekleri.map((m) => cip(m, muzikYol === m, () => setMuzikYol(m)))}
        </div>
      ) : (
        <select aria-label="Geçici müzik" value={muzikYol} onChange={(e) => setMuzikYol(e.target.value)}>
          <option value="">Yok</option>
          {muzikSecenekleri.map((m) => <option key={m} value={m}>{m}</option>)}
        </select>
      )}
      {bildirim ? <p role="status" className="hub-sb-eylem">{bildirim}</p> : null}
    </div>
  );

  const orta = (
    <div className="hub-sb-orta">
      {hata ? <p className="hub-ozet-hata" role="alert">{hata}</p> : null}
      {veri !== null && planlar.length === 0 ? (
        <YerTutucu baslik="Henüz plan yok" aciklama="Plan listesi oluşturulunca animatik burada görünür." />
      ) : veri !== null ? (
        <>
          {animatik ? (
            <video key={animatik.rel_path} controls src={mediaUrl(slug, animatik.rel_path)} aria-label={`Animatik: ${animatik.name}`} className="hub-dailies-video" />
          ) : (
            <YerTutucu baslik="Animatik üretilmedi" aciklama="Sağdaki düğmeyle üretebilirsiniz." />
          )}
          <div className="hub-anim-serit" aria-label="Plan şeridi">
            {planlar.map((p) => (
              <span
                key={p.id}
                className={`hub-anim-plan${seciliSekans?.planIdleri.includes(p.id) ? ' on' : ''}`}
                style={{ flexGrow: Math.max(1, Number(p.duration_s) || 1) }}
                title={`${p.id} · ${p.duration_s} sn`}
              >
                {p.keyframe ? <img src={mediaUrl(slug, p.keyframe)} alt={p.id} loading="lazy" /> : <small>{p.id}</small>}
              </span>
            ))}
          </div>
          <p className="hub-sb-eylem">Müzik maketi: {muzikYol || 'Müzik seçilmedi'}</p>
        </>
      ) : null}
    </div>
  );

  return (
    <UcKolon
      sol={
        <PlanListesi
          baslik="Sekanslar"
          satirlar={satirlar}
          secili={secili}
          onSec={sec}
          bos={hata && veri === null ? <p className="hub-ozet-bos">Sekanslar okunamadı</p> : undefined}
        />
      }
      solBaslik="Sekanslar"
      orta={orta}
      ortaBaslik="Animatik"
      sag={
        <SagPanel
          baslik="Tempo ve süre"
          ayrinti={ayrinti}
          gelismis={
            <fieldset className="calisma-fieldset" disabled={saltOkunur}>
              <AnimatikEkrani slug={slug} onDegisti={onDegisti} />
            </fieldset>
          }
          eylem={
            <button type="button" className="btn main" disabled={saltOkunur || islem || veri === null} onClick={() => void uret()}>
              {animatik ? 'Animatiği yeniden üret' : 'Animatiği üret'}
            </button>
          }
        />
      }
    />
  );
}
