import { useCallback, useEffect, useState, type JSX } from 'react';
import { isGunluguneAboneOl } from '../api';
import { CekimEskiKuyruk } from './CekimEskiKuyruk';
import { KodRenderOnizleme, type KodRenderDryRun } from './KodRenderOnizleme';

export interface EkranBilesenProps {
  slug: string;
  onDegisti?: () => void;
}

type MotorTuru = 'h3' | 'kod' | 'blender';
type KatmanTuru = 'taslak' | 'orta' | 'kilit';
type AdimSayisi = 4 | 6 | 8;

interface CekimPlan {
  id: string;
  priority: string;
  engine: MotorTuru;
  duration_s: number;
  purpose: string;
  keyframe: string | null;
  kod_sablon?: string;
  blender_plan?: { durum?: string; kare_uygun?: boolean };
}

interface StoryboardCekimVerisi {
  slug: string;
  aspect: string;
  fps: number;
  shots: CekimPlan[];
}

interface BlenderDurum {
  ok: boolean;
  available: boolean;
  version?: string | null;
  surum?: string | null;
  engines?: string[];
  codecs?: string[];
}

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
  dur_flag_active?: boolean;
}

interface H3DryRunSonuc {
  ok: boolean;
  gates_ok: boolean;
  brief_gate_error?: string;
  h3_gate_error?: string;
  closed_gates?: { ad: string; sorun?: string }[];
  layer: KatmanTuru;
  layer_resolution: string;
  layer_steps: AdimSayisi;
  planned_count: number;
  existing_skipped_count: number;
  estimated_minutes: number;
  confirm_token: string | null;
  stdout: string;
  sadece?: string;
}

interface BlenderDryRunSonuc {
  ok: boolean;
  plan: string;
  motor: 'eevee' | 'cycles';
  codec: 'h264' | 'hevc10' | 'prores';
  kare?: number | null;
  resolution?: string | null;
  estimated_minutes?: number | null;
  confirm_token: string | null;
  stdout: string;
}

interface KuyrukDryRunSonuc {
  ok: boolean;
  confirm_token: string;
  stdout: string;
}

const KATMAN_ACIKLAMA: Record<KatmanTuru, string> = {
  taslak: 'Taslak (640×384 · hızlı prova)',
  orta: 'Orta (960×544 · dengeli)',
  kilit: 'Kilit (1344×768 · yüksek detay)',
};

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

export function CekimEkrani({ slug, onDegisti }: EkranBilesenProps): JSX.Element {
  const [storyboard, setStoryboard] = useState<StoryboardCekimVerisi | null>(null);
  const [blenderDurum, setBlenderDurum] = useState<BlenderDurum | null>(null);
  const [kuyruk, setKuyruk] = useState<KuyrukYaniti>({ items: [], pending_minutes: 0 });

  const [katman, setKatman] = useState<KatmanTuru>('taslak');
  const [adim, setAdim] = useState<AdimSayisi>(6);
  const [blenderMotor, setBlenderMotor] = useState<'eevee' | 'cycles'>('eevee');

  const [h3Onizleme, setH3Onizleme] = useState<H3DryRunSonuc | null>(null);
  const [blenderOnizleme, setBlenderOnizleme] = useState<BlenderDryRunSonuc | null>(null);
  const [kuyrukOnizleme, setKuyrukOnizleme] = useState<KuyrukDryRunSonuc | null>(null);
  const [kodOnizleme, setKodOnizleme] = useState<KodRenderDryRun | null>(null);

  const [yukleniyor, setYukleniyor] = useState(true);
  const [islem, setIslem] = useState<string | null>(null);
  const [hata, setHata] = useState<string | null>(null);
  const [bildirim, setBildirim] = useState<string | null>(null);
  const [gunluk, setGunluk] = useState<string[]>([]);

  const base = `/api/projects/${encodeURIComponent(slug)}`;

  const yukle = useCallback(async () => {
    setYukleniyor(true);
    setHata(null);
    try {
      const [sb, q, bl] = await Promise.all([
        istekJson<StoryboardCekimVerisi>(`${base}/storyboard`),
        istekJson<KuyrukYaniti>('/api/queue').catch(() => ({ items: [], pending_minutes: 0 })),
        istekJson<BlenderDurum>(`${base}/blender/status`).catch(() => null),
      ]);
      setStoryboard(sb);
      setKuyruk(q);
      setBlenderDurum(bl);
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Çekim ekranı verileri okunamadı.');
    } finally {
      setYukleniyor(false);
    }
  }, [base]);

  useEffect(() => {
    void yukle();
  }, [yukle]);

  const gunlukDinle = (jobId: string, baslik: string) => {
    setGunluk([`${baslik} başlatıldı (İş: ${jobId})`]);
    if (typeof EventSource !== 'undefined') {
      isGunluguneAboneOl(jobId, (ev) => {
        if (ev.line) setGunluk((onceki) => [...onceki.slice(-30), ev.line!]);
        if (ev.type === 'done') {
          void yukle();
          onDegisti?.();
        }
      });
    }
  };

  const katmanDegistir = (yeni: KatmanTuru) => {
    setKatman(yeni);
    if (yeni !== 'taslak' && adim === 4) {
      setAdim(6);
    }
    setH3Onizleme(null);
  };

  const motorDegistir = async (shotId: string, engine: MotorTuru) => {
    setIslem(`motor:${shotId}`);
    setHata(null);
    setBildirim(null);
    try {
      const res = await istekJson<{ storyboard?: StoryboardCekimVerisi }>(
        `${base}/shots/${encodeURIComponent(shotId)}/meta`,
        {
          method: 'PATCH',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ engine }),
        },
      );
      if (res.storyboard) {
        setStoryboard(res.storyboard);
      }
      setBildirim(`${shotId} motoru "${engine}" olarak güncellendi.`);
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Motor güncellenemedi.');
    } finally {
      setIslem(null);
    }
  };

  const h3DryRun = async (sadece?: string) => {
    setIslem('h3-dry');
    setHata(null);
    setBildirim(null);
    try {
      const govde: Record<string, unknown> = { katman, adim };
      if (sadece) govde.sadece = sadece;
      const res = await istekJson<H3DryRunSonuc>(`${base}/shoot/dry-run`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(govde),
      });
      setH3Onizleme({ ...res, sadece });
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'H3 çekim önizlemesi başarısız.');
    } finally {
      setIslem(null);
    }
  };

  const h3Baslat = async () => {
    if (!h3Onizleme?.confirm_token) return;
    setIslem('h3-start');
    setHata(null);
    setBildirim(null);
    try {
      const govde: Record<string, unknown> = {
        katman: h3Onizleme.layer,
        adim: h3Onizleme.layer_steps,
        confirm_token: h3Onizleme.confirm_token,
      };
      if (h3Onizleme.sadece) govde.sadece = h3Onizleme.sadece;
      const res = await istekJson<{ job_id: string }>(`${base}/shoot/start`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(govde),
      });
      const hedef = h3Onizleme.sadece ? `Tekil H3 çekimi (${h3Onizleme.sadece})` : 'Toplu H3 çekimi';
      setH3Onizleme(null);
      setBildirim(`${hedef} başlatıldı (İş: ${res.job_id}).`);
      gunlukDinle(res.job_id, hedef);
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'H3 çekimi başlatılamadı.');
    } finally {
      setIslem(null);
    }
  };

  const h3Durdur = async () => {
    setIslem('h3-stop');
    setHata(null);
    setBildirim(null);
    try {
      await istekJson<{ ok: boolean }>(`${base}/shoot/stop`, { method: 'POST' });
      setBildirim('Temiz durdurma sinyali (DUR) yazıldı.');
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'DUR sinyali gönderilemedi.');
    } finally {
      setIslem(null);
    }
  };

  /** Paket1 G1: once denetim (dry-run belirteci); is yalniz kartta "Render’ı başlat" ile baslar. */
  const kodDenetle = async (planId?: string) => {
    setIslem(planId ? `kod-dry:${planId}` : 'kod-dry-toplu');
    setHata(null);
    setBildirim(null);
    try {
      const govde: Record<string, unknown> = planId ? { plan: planId, dry_run: true } : { dry_run: true };
      const res = await istekJson<KodRenderDryRun>(`${base}/kod/render`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(govde),
      });
      setKodOnizleme({ ...res, plan: planId ?? null });
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Kod render denetimi alınamadı.');
    } finally {
      setIslem(null);
    }
  };

  const kodUret = async () => {
    if (!kodOnizleme?.confirm_token) return;
    const planId = kodOnizleme.plan || undefined;
    setIslem(planId ? `kod:${planId}` : 'kod-toplu');
    setHata(null);
    setBildirim(null);
    try {
      const govde: Record<string, unknown> = planId ? { plan: planId } : {};
      const res = await istekJson<{ job_id: string }>(`${base}/kod/render`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...govde, dry_run: false, confirm_token: kodOnizleme.confirm_token }),
      });
      setKodOnizleme(null);
      const etiket = planId ? `Kod render (${planId})` : 'Toplu kod render';
      setBildirim(`${etiket} başlatıldı (İş: ${res.job_id}).`);
      gunlukDinle(res.job_id, etiket);
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Kod render başlatılamadı.');
    } finally {
      setIslem(null);
    }
  };

  const blenderDryRun = async (planId: string) => {
    setIslem(`bl-dry:${planId}`);
    setHata(null);
    setBildirim(null);
    try {
      const res = await istekJson<BlenderDryRunSonuc>(`${base}/shoot/blender/dry-run`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ plan: planId, motor: blenderMotor, codec: 'h264' }),
      });
      setBlenderOnizleme(res);
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Blender önizlemesi alınamadı.');
    } finally {
      setIslem(null);
    }
  };

  const blenderBaslat = async () => {
    if (!blenderOnizleme?.confirm_token) return;
    setIslem('bl-start');
    setHata(null);
    setBildirim(null);
    try {
      const res = await istekJson<{ job_id: string }>(`${base}/shoot/blender/start`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          plan: blenderOnizleme.plan,
          motor: blenderOnizleme.motor,
          codec: blenderOnizleme.codec,
          confirm_token: blenderOnizleme.confirm_token,
        }),
      });
      const etiket = `Blender çekimi (${blenderOnizleme.plan})`;
      setBlenderOnizleme(null);
      setBildirim(`${etiket} başlatıldı (İş: ${res.job_id}).`);
      gunlukDinle(res.job_id, etiket);
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Blender çekimi başlatılamadı.');
    } finally {
      setIslem(null);
    }
  };

  const kuyrugaEkle = async (planId?: string) => {
    setIslem('q-add');
    setHata(null);
    setBildirim(null);
    const komut = ['cekim', `Filmler/${slug}`, '--katman', katman];
    if (adim !== 6) komut.push('--adim', String(adim));
    if (planId) komut.push('--sadece', planId);
    const ad = planId ? `${slug} · ${planId} (${katman})` : `${slug} · toplu çekim (${katman})`;
    const tahmin = planId ? 10 : Math.max(15, (storyboard?.shots.length ?? 4) * 5);
    try {
      const res = await istekJson<{ queue: KuyrukYaniti }>('/api/queue/items', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ad, tahmin_dk: tahmin, komut }),
      });
      if (res.queue) setKuyruk(res.queue);
      setBildirim(`"${ad}" gece çekim kuyruğuna eklendi.`);
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Kuyruğa eklenemedi.');
    } finally {
      setIslem(null);
    }
  };

  const kuyrukSil = async (itemId: number) => {
    setIslem(`q-del:${itemId}`);
    setHata(null);
    setBildirim(null);
    try {
      const res = await istekJson<{ queue: KuyrukYaniti }>(`/api/queue/items/${itemId}`, {
        method: 'DELETE',
      });
      if (res.queue) setKuyruk(res.queue);
      setBildirim(`Kuyruk öğesi #${itemId} silindi.`);
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Kuyruk öğesi silinemedi.');
    } finally {
      setIslem(null);
    }
  };

  const kuyrukOnizle = async () => {
    setIslem('q-dry');
    setHata(null);
    setBildirim(null);
    try {
      const res = await istekJson<KuyrukDryRunSonuc>('/api/queue/start', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ dry_run: true }),
      });
      setKuyrukOnizleme(res);
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Kuyruk önizlemesi alınamadı.');
    } finally {
      setIslem(null);
    }
  };

  const kuyrukBaslat = async () => {
    if (!kuyrukOnizleme?.confirm_token) return;
    setIslem('q-start');
    setHata(null);
    setBildirim(null);
    try {
      const res = await istekJson<{ job_id: string }>('/api/queue/start', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ dry_run: false, confirm_token: kuyrukOnizleme.confirm_token }),
      });
      setKuyrukOnizleme(null);
      setBildirim(`Çekim kuyruğu başlatıldı (İş: ${res.job_id}).`);
      gunlukDinle(res.job_id, 'Gece GPU kuyruğu');
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Kuyruk başlatılamadı.');
    } finally {
      setIslem(null);
    }
  };

  const kuyrukDurdur = async () => {
    setIslem('q-stop');
    setHata(null);
    setBildirim(null);
    try {
      await istekJson<{ ok: boolean }>('/api/queue/stop', { method: 'POST' });
      setBildirim('Kuyruk için temiz durdurma (DUR) sinyali gönderildi.');
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Kuyruk durdurulamadı.');
    } finally {
      setIslem(null);
    }
  };

  const kuyrukTemizle = async () => {
    setIslem('q-clean');
    setHata(null);
    setBildirim(null);
    try {
      const res = await istekJson<{ queue: KuyrukYaniti }>('/api/queue/clean', { method: 'POST' });
      if (res.queue) setKuyruk(res.queue);
      setBildirim('Tamamlanan kuyruk öğeleri temizlendi.');
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Kuyruk temizlenemedi.');
    } finally {
      setIslem(null);
    }
  };

  if (yukleniyor && !storyboard) {
    return (
      <div className="card">
        <p className="muted">Çekim ekranı yükleniyor...</p>
      </div>
    );
  }

  const planlar = storyboard?.shots ?? [];
  const h3Sayisi = planlar.filter((p) => p.engine === 'h3').length;
  const kodSayisi = planlar.filter((p) => p.engine === 'kod').length;
  const blenderSayisi = planlar.filter((p) => p.engine === 'blender').length;

  return (
    <>
    <section className="studyo-bolum calisma-alani" aria-label="Çekim çalışma alanı">
      <div className="panel-baslik">
        <div>
          <strong>Çekim Motorları ve GPU Kuyruğu</strong>
          <div className="kucuk mono muted">
            {storyboard?.aspect ?? '16:9'} · {storyboard?.fps ?? 24} fps · H3:{h3Sayisi} · Kod:
            {kodSayisi} · Blender:{blenderSayisi}
          </div>
        </div>
        <button
          type="button"
          className="btn small"
          disabled={yukleniyor || islem !== null}
          onClick={() => void yukle()}
        >
          Yenile
        </button>
      </div>

      {hata && <div className="uyari-kutu bad-kutu">{hata}</div>}
      {bildirim && <div className="uyari-kutu ok-kutu">{bildirim}</div>}

      <div className="stats stats4">
        <div className="stat">
          <span className="kucuk muted">Toplam plan</span>
          <b>{planlar.length}</b>
        </div>
        <div className="stat">
          <span className="kucuk muted">Motor dağılımı</span>
          <b>
            {h3Sayisi}/{kodSayisi}/{blenderSayisi}
          </b>
        </div>
        <div className="stat">
          <span className="kucuk muted">Blender</span>
          <b className={blenderDurum?.available ? 'ok' : ''}>
            {blenderDurum?.available ? blenderDurum.version || 'Hazır' : 'Yok'}
          </b>
        </div>
        <div className="stat">
          <span className="kucuk muted">Kuyruk bekleyen</span>
          <b>{kuyruk.pending_minutes} dk</b>
        </div>
      </div>

      <div className="card calisma-form">
        <strong>Toplu Çekim Ayarları (Katman &amp; Adım)</strong>
        <div className="form-izgara">
          <div>
            <label className="alan-etiket" htmlFor="cekim-katman">
              H3 Çekim Katmanı
            </label>
            <select
              id="cekim-katman"
              className="giris"
              value={katman}
              onChange={(e) => katmanDegistir(e.target.value as KatmanTuru)}
            >
              <option value="taslak">{KATMAN_ACIKLAMA.taslak}</option>
              <option value="orta">{KATMAN_ACIKLAMA.orta}</option>
              <option value="kilit">{KATMAN_ACIKLAMA.kilit}</option>
            </select>
          </div>
          <div>
            <label className="alan-etiket" htmlFor="cekim-adim">
              Adım sayısı
            </label>
            <select
              id="cekim-adim"
              className="giris"
              value={adim}
              onChange={(e) => {
                setAdim(Number(e.target.value) as AdimSayisi);
                setH3Onizleme(null);
              }}
            >
              {katman === 'taslak' && <option value={4}>4 adım (hızlı prova)</option>}
              <option value={6}>6 adım (standart)</option>
              <option value={8}>8 adım (yüksek kalite)</option>
            </select>
          </div>
          <div>
            <label className="alan-etiket" htmlFor="blender-motor">
              Blender Motoru
            </label>
            <select
              id="blender-motor"
              className="giris"
              value={blenderMotor}
              onChange={(e) => setBlenderMotor(e.target.value as 'eevee' | 'cycles')}
            >
              <option value="eevee">EEVEE (hızlı)</option>
              <option value="cycles">Cycles (ışın izleme)</option>
            </select>
          </div>
        </div>

        <div className="row">
          <button
            type="button"
            className="btn main"
            disabled={islem !== null}
            onClick={() => void h3DryRun()}
          >
            H3 Toplu Çekim Önizle
          </button>
          <button
            type="button"
            className="btn"
            disabled={islem !== null || kodSayisi === 0}
            onClick={() => void kodDenetle()}
          >
            Kod Planlarını Üret ({kodSayisi})
          </button>
          <button
            type="button"
            className="btn"
            disabled={islem !== null}
            onClick={() => void kuyrugaEkle()}
          >
            Gece Kuyruğuna Ekle
          </button>
          <button
            type="button"
            className="btn tehlike"
            disabled={islem !== null}
            onClick={() => void h3Durdur()}
          >
            Temiz Durdur (DUR)
          </button>
        </div>

        {h3Onizleme && (
          <div className="alt-kart card">
            <div className="panel-baslik">
              <strong>
                H3 Çekim Önizlemesi ({h3Onizleme.sadece ? h3Onizleme.sadece : 'Toplu'})
              </strong>
              <span className={`rozet ${h3Onizleme.gates_ok ? 'ok' : 'bad'}`}>
                {h3Onizleme.gates_ok ? 'Kapılar açık' : 'Kapı engeli'}
              </span>
            </div>
            <div className="kucuk mono muted">
              Katman: {h3Onizleme.layer} ({h3Onizleme.layer_resolution}, {h3Onizleme.layer_steps}{' '}
              adım) · Planlanan: {h3Onizleme.planned_count} · Atlanan:{' '}
              {h3Onizleme.existing_skipped_count} · Tahmini: {h3Onizleme.estimated_minutes} dk
            </div>
            {h3Onizleme.brief_gate_error && (
              <div className="uyari-kutu" role="status">{h3Onizleme.brief_gate_error}</div>
            )}
            {h3Onizleme.h3_gate_error && (
              <div className="uyari-kutu bad-kutu">{h3Onizleme.h3_gate_error}</div>
            )}
            {(h3Onizleme.closed_gates ?? []).length > 0 && (
              <div className="uyari-kutu bad-kutu">
                Kapalı kapılar: {(h3Onizleme.closed_gates ?? []).map((g) => g.ad).join(', ')}
              </div>
            )}
            <div className="row">
              <button
                type="button"
                className="btn main small"
                disabled={!h3Onizleme.confirm_token || islem !== null}
                onClick={() => void h3Baslat()}
              >
                H3 Çekimi Başlat
              </button>
              <button
                type="button"
                className="btn ghost small"
                onClick={() => setH3Onizleme(null)}
              >
                Vazgeç
              </button>
            </div>
          </div>
        )}

        {kodOnizleme && (
          <KodRenderOnizleme
            onizleme={kodOnizleme}
            mesgul={islem !== null}
            onBaslat={() => void kodUret()}
            onVazgec={() => setKodOnizleme(null)}
          />
        )}

        {blenderOnizleme && (
          <div className="alt-kart card">
            <div className="panel-baslik">
              <strong>Blender Çekim Önizlemesi ({blenderOnizleme.plan})</strong>
              <span className="rozet vurgu">
                {blenderOnizleme.motor} · {blenderOnizleme.codec}
              </span>
            </div>
            <div className="kucuk mono muted">
              {blenderOnizleme.resolution ? `Çözünürlük: ${blenderOnizleme.resolution} · ` : ''}
              {blenderOnizleme.kare ? `${blenderOnizleme.kare} kare · ` : ''}
              {blenderOnizleme.estimated_minutes != null
                ? `Tahmini: ${blenderOnizleme.estimated_minutes} dk`
                : 'Tahmini süre hesaplandı'}
            </div>
            <div className="row">
              <button
                type="button"
                className="btn main small"
                disabled={!blenderOnizleme.confirm_token || islem !== null}
                onClick={() => void blenderBaslat()}
              >
                Blender Çekimini Başlat
              </button>
              <button
                type="button"
                className="btn ghost small"
                onClick={() => setBlenderOnizleme(null)}
              >
                Vazgeç
              </button>
            </div>
          </div>
        )}
      </div>

      <div className="card tablo-kap">
        <table className="veri-tablo">
          <thead>
            <tr>
              <th>Plan</th>
              <th>Amaç</th>
              <th>Motor</th>
              <th>Tekil Çekim</th>
            </tr>
          </thead>
          <tbody>
            {planlar.length === 0 ? (
              <tr>
                <td colSpan={4} className="muted">
                  Henüz plan bulunmuyor.
                </td>
              </tr>
            ) : (
              planlar.map((plan) => (
                <tr key={plan.id}>
                  <td className="mono">
                    {plan.id}
                    <div className="kucuk muted">{plan.duration_s} sn</div>
                  </td>
                  <td className="kucuk muted">{plan.purpose || '-'}</td>
                  <td>
                    <select
                      className="giris"
                      style={{ width: 'auto' }}
                      aria-label={`${plan.id} motoru`}
                      value={plan.engine}
                      disabled={islem !== null}
                      onChange={(e) => void motorDegistir(plan.id, e.target.value as MotorTuru)}
                    >
                      <option value="h3">H3 (MiniMax)</option>
                      <option value="kod">Kod (Canvas/3B)</option>
                      <option value="blender">Blender</option>
                    </select>
                  </td>
                  <td>
                    <div className="row">
                      {plan.engine === 'h3' && (
                        <button
                          type="button"
                          className="btn small"
                          disabled={islem !== null}
                          onClick={() => void h3DryRun(plan.id)}
                        >
                          H3 Önizle
                        </button>
                      )}
                      {plan.engine === 'kod' && (
                        <button
                          type="button"
                          className="btn small"
                          disabled={islem !== null}
                          onClick={() => void kodDenetle(plan.id)}
                        >
                          Kod Üret
                        </button>
                      )}
                      {plan.engine === 'blender' && (
                        <button
                          type="button"
                          className="btn small"
                          disabled={islem !== null}
                          onClick={() => void blenderDryRun(plan.id)}
                        >
                          Blender Önizle
                        </button>
                      )}
                      <button
                        type="button"
                        className="btn small ghost"
                        disabled={islem !== null}
                        onClick={() => void kuyrugaEkle(plan.id)}
                      >
                        Kuyruğa ekle
                      </button>
                    </div>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      <div className="card calisma-form">
        <div className="panel-baslik">
          <div>
            <strong>Çekim Kuyruğu (Gece GPU Kuyruğu)</strong>
            <div className="kucuk muted">
              {kuyruk.items.length} iş · Bekleyen: {kuyruk.pending_minutes} dk
            </div>
          </div>
          <div className="row">
            <button
              type="button"
              className="btn small"
              disabled={islem !== null || kuyruk.items.length === 0}
              onClick={() => void kuyrukOnizle()}
            >
              Kuyruğu Önizle
            </button>
            <button
              type="button"
              className="btn small tehlike"
              disabled={islem !== null}
              onClick={() => void kuyrukDurdur()}
            >
              Kuyruğu Durdur
            </button>
            <button
              type="button"
              className="btn small ghost"
              disabled={islem !== null}
              onClick={() => void kuyrukTemizle()}
            >
              Bitenleri Temizle
            </button>
          </div>
        </div>

        {kuyrukOnizleme && (
          <div className="alt-kart card">
            <div className="kucuk mono muted">{kuyrukOnizleme.stdout || 'Kuyruk çalışmaya hazır.'}</div>
            <div className="row">
              <button
                type="button"
                className="btn main small"
                disabled={islem !== null}
                onClick={() => void kuyrukBaslat()}
              >
                Kuyruğu Başlat
              </button>
              <button
                type="button"
                className="btn ghost small"
                onClick={() => setKuyrukOnizleme(null)}
              >
                Vazgeç
              </button>
            </div>
          </div>
        )}

        {kuyruk.items.length === 0 ? (
          <p className="kucuk muted">Kuyrukta bekleyen iş bulunmuyor.</p>
        ) : (
          <div className="is-listesi">
            {kuyruk.items.map((item) => (
              <div className="is-satir" key={item.id}>
                <div className="is-bilgi">
                  <div className="mono kucuk">
                    #{item.id} · {item.ad || 'Kuyruk işi'}
                  </div>
                  <div className="kucuk muted">
                    Tahmin: {item.tahmin_dk ?? 0} dk
                  </div>
                </div>
                <span className={`rozet ${item.durum === 'tamam' ? 'ok' : item.durum === 'calisiyor' ? 'vurgu' : ''}`}>
                  {item.durum || 'bekliyor'}
                </span>
                <button
                  type="button"
                  className="btn small ghost"
                  disabled={islem !== null || item.durum === 'calisiyor'}
                  onClick={() => void kuyrukSil(item.id)}
                >
                  Sil
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      {gunluk.length > 0 && (
        <div className="gunluk-kutu">
          <span className="kucuk muted">İş günlüğü</span>
          <pre className="gunluk-icerik">{gunluk.join('\n')}</pre>
        </div>
      )}
    </section>
    <CekimEskiKuyruk slug={slug} onDegisti={onDegisti} />
    </>
  );
}
