import { useCallback, useEffect, useMemo, useState, type JSX } from 'react';
import type { ShotItem, StoryboardData } from '../../types';
import { mediaUrl } from '../api';
import { PlanListesi, type PlanSatiri } from '../hub/PlanListesi';
import { Rozet } from '../hub/Rozet';
import { SagPanel } from '../hub/SagPanel';
import { UcKolon } from '../hub/UcKolon';
import { YerTutucu } from '../hub/YerTutucu';
import { usePlanSecimi } from '../hub/usePlanSecimi';
import { CekimEkrani } from './CekimEkrani';
import type { HubEkranProps } from './StoryboardHub';

type Katman = 'taslak' | 'orta' | 'kilit';
const KATMANLAR: Katman[] = ['taslak', 'orta', 'kilit'];
const YOKLAMA_MS = 10_000;
const SATIR_SINIRI = 5;

interface KuyrukOgesi {
  id: number;
  ad?: string;
  durum?: string;
  tahmin_dk?: number;
  komut?: string[];
}
interface KuyrukYaniti {
  items: KuyrukOgesi[];
  pending_minutes: number;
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

function ogeninPlani(o: KuyrukOgesi): string | null {
  const k = o.komut ?? [];
  const i = k.indexOf('--sadece');
  return i >= 0 ? (k[i + 1] ?? null) : null;
}

function calisiyor(o: KuyrukOgesi): boolean {
  return /calis|çalış|running/i.test(o.durum ?? '');
}

/** Yalnız bu filmin, hâlâ sırada ya da çalışan işleri plana rozet koyar (bitmiş işler kuyrukta kalır). */
function aktifIs(o: KuyrukOgesi, slug: string): boolean {
  const aktif = calisiyor(o) || /bekli|bekle|pending|queued/i.test(o.durum ?? '');
  return aktif && (o.komut ?? [])[1] === `Filmler/${slug}`;
}

/** Çekim HUB: plan listesi, ilk kare, çekim ayarları ve iş kuyruğu. Eski ekran Gelişmiş sekmesinde. */
export function CekimHub({ slug, onDegisti, saltOkunur = false }: HubEkranProps): JSX.Element {
  const [planlar, setPlanlar] = useState<ShotItem[] | null>(null);
  const [kuyruk, setKuyruk] = useState<KuyrukYaniti>({ items: [], pending_minutes: 0 });
  const [hata, setHata] = useState<string | null>(null);
  const [kuyrukHata, setKuyrukHata] = useState<string | null>(null);
  const [katman, setKatman] = useState<Katman>('taslak');
  const [islem, setIslem] = useState(false);
  const base = `/api/projects/${encodeURIComponent(slug)}`;

  const planYukle = useCallback(async () => {
    try {
      const sb = await istekJson<StoryboardData>(`${base}/storyboard`);
      setPlanlar(sb.shots ?? []);
      setHata(null);
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Plan listesi okunamadı.');
    }
  }, [base]);

  const kuyrukYukle = useCallback(async () => {
    try {
      setKuyruk(await istekJson<KuyrukYaniti>('/api/queue'));
      setKuyrukHata(null);
    } catch (err: unknown) {
      setKuyrukHata(err instanceof Error ? err.message : 'Kuyruk okunamadı.');
    }
  }, []);

  useEffect(() => {
    void planYukle();
  }, [planYukle]);

  useEffect(() => {
    let iptal = false;
    const tik = () => {
      if (!iptal) void kuyrukYukle();
    };
    tik();
    const t = setInterval(tik, YOKLAMA_MS);
    return () => {
      iptal = true;
      clearInterval(t);
    };
  }, [kuyrukYukle]);

  const liste = planlar ?? [];
  const idler = useMemo(() => liste.map((p) => p.id), [liste]);
  const { secili, sec } = usePlanSecimi(idler);
  const plan = liste.find((p) => p.id === secili) ?? null;

  const kuyruktaki = useMemo(() => {
    const m = new Map<string, KuyrukOgesi>();
    for (const o of kuyruk.items) {
      if (!aktifIs(o, slug)) continue;
      const id = ogeninPlani(o);
      if (id) m.set(id, o);
    }
    return m;
  }, [kuyruk.items, slug]);

  const satirlar: PlanSatiri[] = liste.map((p) => {
    const o = kuyruktaki.get(p.id);
    return {
      id: p.id,
      baslik: `${p.id} · ${p.purpose || 'Amaç yok'}`,
      gorselUrl: p.keyframe ? mediaUrl(slug, p.keyframe) : null,
      rozet: o
        ? calisiyor(o)
          ? { durum: 'secili' as const, metin: 'Çalışıyor' }
          : { durum: 'bekliyor' as const, metin: 'Kuyrukta' }
        : p.keyframe
          ? { durum: 'hazir' as const }
          : undefined,
    };
  });

  const kuyrugaEkle = async () => {
    if (!plan) return;
    setIslem(true);
    const komut = ['cekim', `Filmler/${slug}`, '--katman', katman, '--sadece', plan.id];
    try {
      const res = await istekJson<{ queue?: KuyrukYaniti }>('/api/queue/items', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ad: `${slug} · ${plan.id} (${katman})`, tahmin_dk: 10, komut }),
      });
      if (res.queue) setKuyruk(res.queue);
      setKuyrukHata(null);
      onDegisti?.();
    } catch (err: unknown) {
      setKuyrukHata(err instanceof Error ? err.message : 'Kuyruğa eklenemedi.');
    } finally {
      setIslem(false);
    }
  };

  const ayrinti = plan ? (
    <div className="hub-sb-ayrinti">
      <h3 className="hub-sb-alt">Katman</h3>
      <div role="radiogroup" aria-label="Katman" className="pick">
        {KATMANLAR.map((k) => (
          <button key={k} type="button" role="radio" aria-checked={katman === k} className={katman === k ? 'on' : ''} onClick={() => setKatman(k)}>
            {k}
          </button>
        ))}
      </div>
      <dl className="hub-sb-dl">
        <dt>Motor</dt><dd>{plan.engine || '-'}</dd>
        <dt>Süre</dt><dd>{plan.duration_s} sn</dd>
      </dl>
    </div>
  ) : (
    <p className="hub-ozet-bos">Plan seçilmedi.</p>
  );

  const tablo = (
    <table className="hub-kuyruk-tablo" aria-label="İş kuyruğu">
      <thead>
        <tr><th>Plan</th><th>Açıklama</th><th>Durum</th></tr>
      </thead>
      <tbody>
        {kuyruk.items.length === 0 ? (
          <tr><td colSpan={3}>Kuyruk boş.</td></tr>
        ) : (
          kuyruk.items.slice(0, SATIR_SINIRI).map((o) => (
            <tr key={o.id}>
              <td>{ogeninPlani(o) ?? '-'}</td>
              <td>{o.ad}</td>
              <td>{calisiyor(o) ? <Rozet durum="secili">Çalışıyor</Rozet> : aktifIs(o, slug) ? <Rozet durum="bekliyor">Kuyrukta</Rozet> : <Rozet durum="hazir">{o.durum || 'Bitti'}</Rozet>}</td>
            </tr>
          ))
        )}
      </tbody>
    </table>
  );

  const orta = (
    <div className="hub-sb-orta">
      {hata ? <p className="hub-ozet-hata" role="alert">{hata}</p> : null}
      {kuyrukHata ? <p className="hub-ozet-hata" role="alert">{kuyrukHata}</p> : null}
      {planlar !== null && liste.length === 0 ? (
        <YerTutucu baslik="Henüz plan yok" aciklama="Plan listesi oluşturulunca çekim ayarları burada açılır." />
      ) : plan ? (
        <div className="hub-sb-buyuk">
          {plan.keyframe ? (
            <img src={mediaUrl(slug, plan.keyframe)} alt={`${plan.id} ilk karesi`} />
          ) : (
            <YerTutucu baslik="Kare yok" aciklama="Bu plan için keyframe üretilmedi." />
          )}
        </div>
      ) : null}
      {tablo}
    </div>
  );

  return (
    <UcKolon
      sol={<PlanListesi baslik="Plan listesi" satirlar={satirlar} secili={secili} onSec={sec} />}
      solBaslik="Plan listesi"
      orta={orta}
      ortaBaslik="Çekim"
      sag={
        <SagPanel
          baslik="Çekim ayarları"
          ayrinti={ayrinti}
          gelismis={
            <fieldset className="calisma-fieldset" disabled={saltOkunur}>
              <CekimEkrani slug={slug} onDegisti={onDegisti} />
            </fieldset>
          }
          eylem={
            <button type="button" className="btn main" disabled={saltOkunur || islem || !plan} onClick={() => void kuyrugaEkle()}>
              Kuyruğa ekle
            </button>
          }
        />
      }
    />
  );
}
