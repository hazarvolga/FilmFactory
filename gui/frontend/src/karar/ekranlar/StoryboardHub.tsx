import { useCallback, useEffect, useMemo, useState, type JSX } from 'react';
import type { ShotItem, StoryboardData } from '../../types';
import { mediaUrl } from '../api';
import { KucukGorsel } from '../hub/KucukGorsel';
import { PlanListesi, type PlanSatiri } from '../hub/PlanListesi';
import { SagPanel } from '../hub/SagPanel';
import { UcKolon } from '../hub/UcKolon';
import { YerTutucu } from '../hub/YerTutucu';
import { usePlanSecimi } from '../hub/usePlanSecimi';
import { StoryboardEkrani } from './StoryboardEkrani';

export interface HubEkranProps {
  slug: string;
  onDegisti?: () => void;
  saltOkunur?: boolean;
}

type Kapilar = ShotItem['gates'];

const ACIK = { bakis_yonu: true, anatomi: true, fizik: true } as const;
const KAPALI = { bakis_yonu: false, anatomi: false, fizik: false } as const;

function kapilarAcik(p: ShotItem): boolean {
  return Boolean(p.gates?.bakis_yonu && p.gates?.anatomi && p.gates?.fizik);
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

function satir(slug: string, p: ShotItem): PlanSatiri {
  const acik = kapilarAcik(p);
  return {
    id: p.id,
    baslik: `${p.id} · ${p.purpose || 'Amaç yok'}`,
    gorselUrl: p.keyframe ? mediaUrl(slug, p.keyframe) : null,
    rozet: !p.keyframe ? undefined : acik ? { durum: 'hazir' } : { durum: 'bekliyor' },
  };
}

/** Storyboard HUB: plan listesi, kare ızgarası, plan ayrıntısı. Eski ekran Gelişmiş sekmesinde değişmeden durur. */
export function StoryboardHub({ slug, onDegisti, saltOkunur = false, ilkPlan, onPlanSec }: HubEkranProps & {
  ilkPlan?: string;
  onPlanSec?: (id: string) => void;
}): JSX.Element {
  const [planlar, setPlanlar] = useState<ShotItem[] | null>(null);
  const [hata, setHata] = useState<string | null>(null);
  const [islem, setIslem] = useState(false);
  const base = `/api/projects/${encodeURIComponent(slug)}`;

  const yukle = useCallback(async () => {
    try {
      const sb = await istekJson<StoryboardData>(`${base}/storyboard`);
      setPlanlar(sb.shots ?? []);
      setHata(null);
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Storyboard verisi okunamadı.');
    }
  }, [base]);

  useEffect(() => {
    void yukle();
  }, [yukle]);

  const liste = planlar ?? [];
  const idler = useMemo(() => liste.map((p) => p.id), [liste]);
  const { secili, sec: secPlan } = usePlanSecimi(idler, ilkPlan);
  const sec = useCallback((id: string) => {
    secPlan(id);
    onPlanSec?.(id);
  }, [secPlan, onPlanSec]);
  const plan = liste.find((p) => p.id === secili) ?? null;

  const kapilariYaz = async (kapilar: Kapilar) => {
    if (!plan) return;
    setIslem(true);
    try {
      await istekJson(`${base}/shots/${encodeURIComponent(plan.id)}/gate`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ gates: kapilar }),
      });
      await yukle();
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Kapılar güncellenemedi.');
    } finally {
      setIslem(false);
    }
  };

  const acik = plan ? kapilarAcik(plan) : false;
  const eylem = plan ? (
    acik ? (
      <button type="button" className="btn" disabled={saltOkunur || islem} onClick={() => void kapilariYaz({ ...KAPALI })}>
        Onayı geri al
      </button>
    ) : (
      <button
        type="button"
        className="btn main"
        disabled={saltOkunur || islem || !plan.keyframe}
        onClick={() => void kapilariYaz({ ...ACIK })}
      >
        Kareyi onayla
      </button>
    )
  ) : null;

  const ayrinti = plan ? (
    <div className="hub-sb-ayrinti">
      <dl className="hub-sb-dl">
        <dt>Kamera</dt><dd>{plan.move || '-'}</dd>
        <dt>Ölçek</dt><dd>{plan.size || '-'}</dd>
        <dt>Açı</dt><dd>{plan.angle || '-'}</dd>
        <dt>Süre</dt><dd>{plan.duration_s} sn</dd>
      </dl>
      <h3 className="hub-sb-alt">Çekim niyeti</h3>
      <p>{plan.purpose}</p>
      {plan.action ? <p className="hub-sb-eylem">{plan.action}</p> : null}
    </div>
  ) : (
    <p className="hub-ozet-bos">Plan seçilmedi.</p>
  );

  const orta = (
    <div className="hub-sb-orta">
      {hata ? <p className="hub-ozet-hata" role="alert">{hata}</p> : null}
      {planlar !== null && liste.length === 0 ? (
        <YerTutucu baslik="Henüz plan yok" aciklama="Plan listesi oluşturulunca kareler burada görünür." />
      ) : plan ? (
        <>
          <div className="hub-sb-buyuk">
            {plan.keyframe ? (
              <img src={mediaUrl(slug, plan.keyframe)} alt={`${plan.id} karesi`} />
            ) : (
              <YerTutucu baslik="Kare yok" aciklama="Bu plan için keyframe üretilmedi." />
            )}
          </div>
          <ul className="hub-sb-izgara" aria-label="Plan kareleri">
            {liste.map((p) => (
              <li key={p.id}>
                <button
                  type="button"
                  className={`hub-sb-kart${p.id === secili ? ' on' : ''}`}
                  aria-label={`${p.id} planını seç`}
                  onClick={() => sec(p.id)}
                >
                  <KucukGorsel url={p.keyframe ? mediaUrl(slug, p.keyframe) : null} alt={p.id} />
                  <span>{p.id}</span>
                  <small>Süre: {p.duration_s} sn</small>
                </button>
              </li>
            ))}
          </ul>
        </>
      ) : null}
    </div>
  );

  return (
    <UcKolon
      sol={<PlanListesi baslik="Plan listesi" satirlar={liste.map((p) => satir(slug, p))} secili={secili} onSec={sec} />}
      solBaslik="Plan listesi"
      orta={orta}
      ortaBaslik="Storyboard kareleri"
      sag={
        <SagPanel
          baslik="Plan ayrıntısı"
          ayrinti={ayrinti}
          gelismis={
            <fieldset className="calisma-fieldset" disabled={saltOkunur}>
              <StoryboardEkrani slug={slug} onDegisti={onDegisti} ilkPlan={secili ?? ilkPlan} onPlanSec={onPlanSec} />
            </fieldset>
          }
          eylem={eylem}
        />
      }
    />
  );
}
