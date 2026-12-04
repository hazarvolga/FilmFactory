import { useCallback, useEffect, useMemo, useState, type JSX } from 'react';
import { mediaUrl } from '../api';
import { KucukGorsel } from '../hub/KucukGorsel';
import { PlanListesi, type PlanSatiri } from '../hub/PlanListesi';
import { SagPanel } from '../hub/SagPanel';
import { UcKolon } from '../hub/UcKolon';
import { YerTutucu } from '../hub/YerTutucu';
import { usePlanSecimi } from '../hub/usePlanSecimi';
import { DailiesEkrani } from './DailiesEkrani';
import type { HubEkranProps } from './StoryboardHub';

interface Take {
  take: string;
  karar: string;
  not: string;
  mp4_rel: string | null;
}
interface Grup {
  shot_id: string;
  purpose: string;
  selected_take: string | null;
  takes: Take[];
}
interface DailiesVerisi {
  groups: Grup[];
}
interface KurtarmaSonucu {
  shot_id: string;
  plan: { diff_ozeti: string };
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

const harf = (i: number) => String.fromCharCode(65 + i);
/** "Take A'yı", "Take B'yi": Türkçe ek harfin okunuşuna göre. */
const takeAdiEkli = (h: string) => `Take ${h}'${h === 'A' ? 'yı' : 'yi'}`;

function planAltMetni(g: Grup): { alt: string; rozet?: PlanSatiri['rozet'] } {
  if (g.takes.length === 0) return { alt: 'Çekim bekliyor' };
  if (g.selected_take) return { alt: `${g.takes.length} take`, rozet: { durum: 'hazir', metin: 'Seçildi' } };
  return { alt: `${g.takes.length} take · Karar bekliyor`, rozet: { durum: 'bekliyor' } };
}

/** Dailies HUB: planlar, take oynatıcı, A/B karşılaştırma, yönetmen kararı. Eski ekran Gelişmiş sekmesinde. */
export function DailiesHub({ slug, onDegisti, saltOkunur = false }: HubEkranProps): JSX.Element {
  const [veri, setVeri] = useState<DailiesVerisi | null>(null);
  const [hata, setHata] = useState<string | null>(null);
  const [kurtarma, setKurtarma] = useState<KurtarmaSonucu | null>(null);
  const [islem, setIslem] = useState(false);
  const [istenenTake, setIstenenTake] = useState<string | null>(null);
  const [karsilastir, setKarsilastir] = useState(false);
  const base = `/api/projects/${encodeURIComponent(slug)}`;

  const yukle = useCallback(async () => {
    try {
      setVeri(await istekJson<DailiesVerisi>(`${base}/dailies`));
      setHata(null);
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Dailies verisi okunamadı.');
    }
  }, [base]);

  useEffect(() => {
    void yukle();
  }, [yukle]);

  const gruplar = veri?.groups ?? [];
  const idler = useMemo(() => gruplar.map((g) => g.shot_id), [gruplar]);
  const { secili, sec } = usePlanSecimi(idler);
  const grup = gruplar.find((g) => g.shot_id === secili) ?? null;
  const takeler = grup?.takes ?? [];
  const seciliTakeId =
    takeler.find((t) => t.take === istenenTake)?.take ?? grup?.selected_take ?? takeler[0]?.take ?? null;
  const takeIndeks = takeler.findIndex((t) => t.take === seciliTakeId);
  const takeNo = takeler[takeIndeks] ?? null;
  const takeHarf = takeIndeks >= 0 ? harf(takeIndeks) : null;
  const karsilastirAcik = karsilastir && takeler.length >= 2;
  const bekleyenPlan = gruplar.filter((g) => !g.selected_take).length;

  const planSec = (id: string) => {
    sec(id);
    setIstenenTake(null);
    setKarsilastir(false);
    setKurtarma(null);
  };

  const oyVer = async (takeId: string, karar: 'SECILDI' | 'RED'): Promise<boolean> => {
    try {
      const res = await istekJson<{ dailies?: DailiesVerisi }>(`${base}/dailies/${encodeURIComponent(takeId)}/vote`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ karar }),
      });
      if (res.dailies) setVeri(res.dailies);
      onDegisti?.();
      return true;
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Take kararı kaydedilemedi.');
      return false;
    }
  };

  const kurguyaAl = async () => {
    if (!takeNo) return;
    setIslem(true);
    setHata(null);
    await oyVer(takeNo.take, 'SECILDI');
    setIslem(false);
  };

  const yenidenCekim = async () => {
    if (!takeNo || !grup) return;
    setIslem(true);
    setHata(null);
    setKurtarma(null);
    if (await oyVer(takeNo.take, 'RED')) {
      try {
        setKurtarma(
          await istekJson<KurtarmaSonucu>(`${base}/kurtarma/plan`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ shot_id: grup.shot_id, hata_sinifi: 'genel', deneme_no: 1 }),
          }),
        );
      } catch (err: unknown) {
        setHata(err instanceof Error ? err.message : 'Kurtarma planı alınamadı.');
      }
    }
    setIslem(false);
  };

  const satirlar: PlanSatiri[] = gruplar.map((g) => {
    const { alt, rozet } = planAltMetni(g);
    const kapak = g.takes.find((t) => t.take === g.selected_take)?.mp4_rel ?? g.takes[0]?.mp4_rel ?? null;
    return {
      id: g.shot_id,
      baslik: `${g.shot_id} · ${g.purpose || 'Amaç yok'}`,
      altBaslik: alt,
      rozet,
      gorselUrl: kapak ? mediaUrl(slug, kapak) : null,
      gorselTuru: 'video',
    };
  });

  const oynatici = (t: Take, etiket: string) =>
    t.mp4_rel ? (
      <video key={t.take} controls src={mediaUrl(slug, t.mp4_rel)} aria-label={etiket} className="hub-dailies-video" />
    ) : (
      <YerTutucu baslik="Video yok" aciklama={`${etiket} için çekim dosyası bulunamadı.`} />
    );

  const orta = (
    <div className="hub-sb-orta">
      {hata ? <p className="hub-ozet-hata" role="alert">{hata}</p> : null}
      {veri !== null && gruplar.length === 0 ? (
        <YerTutucu baslik="Henüz plan yok" aciklama="Çekim yapılınca take'ler burada görünür." />
      ) : grup && takeler.length === 0 ? (
        <YerTutucu baslik="Take yok" aciklama={`${grup.shot_id} için henüz çekim yapılmadı.`} />
      ) : grup && takeNo ? (
        <>
          {takeler.length >= 2 ? (
            <button type="button" className="btn small" onClick={() => setKarsilastir((a) => !a)}>
              A/B karşılaştır
            </button>
          ) : null}
          {karsilastirAcik ? (
            <div className="hub-dailies-karsilastir">
              {[takeNo, takeler.find((t) => t.take !== takeNo.take)!].map((t) => (
                <div key={t.take}>
                  <strong>Take {harf(takeler.indexOf(t))}</strong>
                  {oynatici(t, `Take ${harf(takeler.indexOf(t))}`)}
                </div>
              ))}
            </div>
          ) : (
            oynatici(takeNo, `Take ${takeHarf}`)
          )}
          <div className="hub-dailies-serit" role="group" aria-label="Take'ler">
            {takeler.map((t, i) => (
              <button
                key={t.take}
                type="button"
                className={`hub-dailies-take${t.take === seciliTakeId ? ' on' : ''}`}
                aria-pressed={t.take === seciliTakeId}
                aria-label={`Take ${harf(i)}`}
                onClick={() => setIstenenTake(t.take)}
              >
                <KucukGorsel url={t.mp4_rel ? mediaUrl(slug, t.mp4_rel) : null} tur="video" alt={`Take ${harf(i)}`} />
                <span>Take {harf(i)}{t.take === grup.selected_take ? ' ✓' : ''}</span>
              </button>
            ))}
          </div>
        </>
      ) : null}
    </div>
  );

  const ayrinti = grup ? (
    <div className="hub-sb-ayrinti">
      <h3 className="hub-sb-alt">Çekim niyeti</h3>
      <p>{grup.purpose || '-'}</p>
      {takeNo?.not ? (
        <>
          <h3 className="hub-sb-alt">Yönetmen notu</h3>
          <p>{takeNo.not}</p>
        </>
      ) : null}
      {takeHarf ? (
        <>
          <h3 className="hub-sb-alt">Kararın etkisi</h3>
          <p>Take {takeHarf} kurguya gider.</p>
        </>
      ) : null}
      <p className="hub-sb-eylem">Görüntü kilidi: {bekleyenPlan} plan seçim bekliyor.</p>
      {kurtarma ? (
        <p role="status" className="hub-sb-eylem">
          <b>{kurtarma.shot_id}</b>: {kurtarma.plan.diff_ozeti}
        </p>
      ) : null}
    </div>
  ) : (
    <p className="hub-ozet-bos">Plan seçilmedi.</p>
  );

  const eylemEtiket = takeHarf ? `${takeAdiEkli(takeHarf)} kurguya al` : "Take'i kurguya al";
  const eylem = (
    <>
      <button type="button" className="btn main" disabled={saltOkunur || islem || !takeNo} onClick={() => void kurguyaAl()}>
        {eylemEtiket}
      </button>
      <button type="button" className="btn" disabled={saltOkunur || islem || !takeNo} onClick={() => void yenidenCekim()}>
        Yeniden çekim iste
      </button>
    </>
  );

  return (
    <UcKolon
      sol={<PlanListesi baslik="Planlar" satirlar={satirlar} secili={secili} onSec={planSec} />}
      solBaslik="Planlar"
      orta={orta}
      ortaBaslik="Take inceleme"
      sag={
        <SagPanel
          baslik="Yönetmen kararı"
          ayrinti={ayrinti}
          gelismis={
            <fieldset className="calisma-fieldset" disabled={saltOkunur}>
              <DailiesEkrani slug={slug} onDegisti={onDegisti} />
            </fieldset>
          }
          eylem={eylem}
        />
      }
    />
  );
}
