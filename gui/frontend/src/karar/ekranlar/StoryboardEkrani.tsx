import { useCallback, useEffect, useState, type JSX } from 'react';
import { plainIssue } from '../../components/ApprovalPanel';
import { StoryboardView } from '../../components/StoryboardView';
import { mediaUrl } from '../api';
import { EskiUyum } from '../eskiUyum';

export interface EkranBilesenProps {
  slug: string;
  onDegisti?: () => void;
}

interface KapiSorun {
  ad: string;
  sorun: string;
}

interface OnayVerisi {
  zorunlu?: boolean;
  kapilar?: KapiSorun[];
  kilit_uyarisi?: string;
}

interface StoryboardOzet {
  aspect: string;
  fps: number;
  shots: { id: string; keyframe: string | null }[];
  boards: { name: string; rel_path: string }[];
  approvals?: OnayVerisi;
}

interface NiyetOzeti {
  shots: { id: string; state: string }[];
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

/**
 * Storyboard: üstte Karar Odası özeti (sayaçlar, Kilit 1 onayı ve geri alma, pafta önizlemesi); altında eski Studio'nun
 * storyboard'u olduğu gibi: üçlü izleme alanı (ilk kare · önizleme · son kare), plan kartları, ayrıntı paneli, bölgesel düzeltme.
 */
export function StoryboardEkrani({ slug, onDegisti, ilkPlan, onPlanSec }: EkranBilesenProps & {
  ilkPlan?: string;
  onPlanSec?: (id: string) => void;
}): JSX.Element {
  const [ozet, setOzet] = useState<StoryboardOzet | null>(null);
  const [niyet, setNiyet] = useState<NiyetOzeti | null>(null);
  const [onaylar, setOnaylar] = useState<OnayVerisi | null>(null);
  const [islem, setIslem] = useState<string | null>(null);
  const [hata, setHata] = useState<string | null>(null);
  const [bildirim, setBildirim] = useState<string | null>(null);
  const [kilitNot, setKilitNot] = useState('');
  const [tazele, setTazele] = useState(0);

  const base = `/api/projects/${encodeURIComponent(slug)}`;

  const yukle = useCallback(async () => {
    try {
      const [sb, nt, ap] = await Promise.all([
        istekJson<StoryboardOzet>(`${base}/storyboard`),
        istekJson<NiyetOzeti>(`${base}/intent`).catch(() => null),
        istekJson<OnayVerisi>(`${base}/approvals`).catch(() => null),
      ]);
      setOzet(sb);
      setNiyet(nt);
      setOnaylar(ap ?? sb.approvals ?? null);
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Storyboard verisi okunamadı.');
    }
  }, [base]);

  useEffect(() => {
    void yukle();
  }, [yukle]);

  /** Eski görünümün her bildirimi: mesajı göster, özeti ve pilotu tazele (eski görünüm kendi verisini kendisi okur). */
  const bildir = useCallback((m: string) => {
    setBildirim(m);
    void yukle();
    onDegisti?.();
  }, [yukle, onDegisti]);

  const sbKapi = (onaylar?.kapilar ?? []).find((k) => k.ad === 'storyboard');
  const kilitAcik = Boolean(sbKapi) && !sbKapi?.sorun;

  const kilitIstegi = async (yontem: 'POST' | 'DELETE') => {
    setIslem(yontem === 'POST' ? 'kilit1-onay' : 'kilit1-geri');
    setHata(null);
    setBildirim(null);
    try {
      const res = await istekJson<OnayVerisi>(`${base}/approvals/storyboard`, yontem === 'POST'
        ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ note: kilitNot.trim() }) }
        : { method: 'DELETE' });
      setOnaylar(res);
      if (yontem === 'POST') {
        setKilitNot('');
        setBildirim(res.kilit_uyarisi ? `Kilit 1 onaylandı. Uyarı: ${res.kilit_uyarisi}` : 'Kilit 1 (Storyboard) yönetmen onayı kaydedildi.');
      } else {
        setBildirim('Kilit 1 (Storyboard) onayı geri alındı.');
      }
      setTazele((n) => n + 1);
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : yontem === 'POST' ? 'Kilit 1 onayı kaydedilemedi.' : 'Kilit 1 onayı geri alınamadı.');
    } finally {
      setIslem(null);
    }
  };

  const planlar = ozet?.shots ?? [];
  const kfHazir = planlar.filter((p) => Boolean(p.keyframe)).length;
  const niyetOnayli = (niyet?.shots ?? []).filter((s) => s.state === 'ok').length;

  return (
    <section className="studyo-bolum calisma-alani" aria-label="Storyboard çalışma alanı">
      <div className="panel-baslik">
        <div>
          <strong>Storyboard ve Plan Niyetleri</strong>
          <div className="kucuk mono muted">
            {ozet?.aspect ?? '16:9'} · {ozet?.fps ?? 24} fps · {planlar.length} plan
          </div>
        </div>
        <button type="button" className="btn small" disabled={islem !== null}
          onClick={() => { setTazele((n) => n + 1); void yukle(); }}>Yenile</button>
      </div>

      {hata && <div className="uyari-kutu bad-kutu">{hata}</div>}
      {bildirim && <div className="uyari-kutu ok-kutu" role="status">{bildirim}</div>}

      <div className="stats stats4">
        <div className="stat"><span className="kucuk muted">Plan sayısı</span><b>{planlar.length}</b></div>
        <div className="stat"><span className="kucuk muted">Keyframe hazır</span><b>{kfHazir} / {planlar.length}</b></div>
        <div className="stat"><span className="kucuk muted">Niyet onaylı</span><b>{niyetOnayli} / {planlar.length}</b></div>
        <div className="stat">
          <span className="kucuk muted">Kilit 1 (Storyboard)</span>
          <b className={kilitAcik ? 'ok' : ''}>{kilitAcik ? 'Onaylı' : 'Bekliyor'}</b>
        </div>
      </div>

      <div className="card calisma-form">
        <div className="panel-baslik">
          <div>
            <strong>Kilit 1 · Storyboard Yönetmen Onayı</strong>
            <div className="kucuk muted">
              {kilitAcik
                ? 'Storyboard kapısı açık. Çekime geçilebilir.'
                : (sbKapi?.sorun ? plainIssue(sbKapi.sorun) : '') || 'Storyboard paftası ve plan kareleri gözden geçirildikten sonra onaylayın.'}
            </div>
          </div>
          <span className={`rozet ${kilitAcik ? 'ok' : 'vurgu'}`}>{kilitAcik ? 'Onaylı' : 'Onay bekliyor'}</span>
        </div>
        {kilitAcik ? (
          <div className="row">
            <button type="button" className="btn small tehlike" disabled={islem !== null}
              onClick={() => void kilitIstegi('DELETE')}>Kilit 1 onayını geri al</button>
          </div>
        ) : (
          <div className="row">
            <input className="giris" style={{ flex: 1, minWidth: 220 }} aria-label="Storyboard onay notu"
              placeholder="Yönetmen onay notu (ör. Kareler ve akış tutarlı, çekime geçilsin)"
              value={kilitNot} onChange={(e) => setKilitNot(e.target.value)} />
            <button type="button" className="btn main" disabled={!kilitNot.trim() || islem !== null}
              onClick={() => void kilitIstegi('POST')}>Storyboard&apos;u onayla (Kilit 1)</button>
          </div>
        )}
      </div>

      {(ozet?.boards ?? []).length > 0 && (
        <details className="card calisma-form">
          <summary><strong>Storyboard Tahtası Önizlemesi</strong> <span className="kucuk muted">{ozet?.boards.length} sayfa</span></summary>
          <div className="grid2">
            {(ozet?.boards ?? []).map((b) => (
              <div className="sonuc" key={b.rel_path}>
                <img src={mediaUrl(slug, b.rel_path)} alt={b.name} />
                <div className="kucuk mono muted ust-bosluk">{b.name}</div>
              </div>
            ))}
          </div>
        </details>
      )}

      <EskiUyum>
        <StoryboardView slug={slug} refreshTick={tazele} notify={bildir} ilkPlan={ilkPlan} onPlanSec={onPlanSec}
          kfKatmanSecimi onayYazmaYeri="yukarıdaki Kilit 1 kartı" />
      </EskiUyum>
    </section>
  );
}
