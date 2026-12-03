import { useCallback, useEffect, useState, type JSX } from 'react';
import { isGunluguneAboneOl, mediaUrl } from '../api';
import { AnimatikMuzikKarti } from './AnimatikMuzikKarti';

export interface EkranBilesenProps {
  slug: string;
  onDegisti?: () => void;
}

interface AnimatikKayit {
  name: string;
  rel_path: string;
  mtime?: number;
}

interface AnimatikPlan {
  id: string;
  duration_s: number;
  purpose: string;
  keyframe: string | null;
}

interface StoryboardAnimatikVerisi {
  slug: string;
  aspect: string;
  fps: number;
  shots: AnimatikPlan[];
  animatics: AnimatikKayit[];
}

const ZOOM_SECENEKLERI = [
  { deger: '1.00', ad: '1.00 (Sabit)' },
  { deger: '1.04', ad: '1.04 (Hafif)' },
  { deger: '1.06', ad: '1.06 (Standart)' },
  { deger: '1.10', ad: '1.10 (Belirgin)' },
] as const;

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

export function AnimatikEkrani({ slug, onDegisti }: EkranBilesenProps): JSX.Element {
  const [veri, setVeri] = useState<StoryboardAnimatikVerisi | null>(null);
  const [seciliYol, setSeciliYol] = useState<string>('');
  const [zoom, setZoom] = useState<string>('1.06');
  const [muzikYol, setMuzikYol] = useState<string>('');
  const [yukleniyor, setYukleniyor] = useState(true);
  const [uretiyor, setUretiyor] = useState(false);
  const [hata, setHata] = useState<string | null>(null);
  const [bildirim, setBildirim] = useState<string | null>(null);
  const [gunluk, setGunluk] = useState<string[]>([]);

  const base = `/api/projects/${encodeURIComponent(slug)}`;

  const yukle = useCallback(async () => {
    setYukleniyor(true);
    setHata(null);
    try {
      const sb = await istekJson<StoryboardAnimatikVerisi>(`${base}/storyboard`);
      setVeri(sb);
      setSeciliYol((onceki) => {
        if (onceki && sb.animatics.some((a) => a.rel_path === onceki)) return onceki;
        return sb.animatics[0]?.rel_path ?? '';
      });
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Animatik bilgisi okunamadı.');
    } finally {
      setYukleniyor(false);
    }
  }, [base]);

  useEffect(() => {
    void yukle();
  }, [yukle]);

  const animatikUret = async () => {
    setUretiyor(true);
    setHata(null);
    setBildirim(null);
    const zoomSayi = Number(zoom);
    const gecerliZoom = Number.isFinite(zoomSayi) && zoomSayi >= 1.0 && zoomSayi <= 1.5 ? zoomSayi : 1.06;
    const govde: { zoom: number; muzik_rel_path?: string } = { zoom: gecerliZoom };
    if (muzikYol.trim()) {
      govde.muzik_rel_path = muzikYol.trim();
    }
    try {
      const res = await istekJson<{ job_id: string }>(`${base}/storyboard/animatic`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(govde),
      });
      setBildirim(`Animatik üretimi başlatıldı (İş: ${res.job_id}).`);
      setGunluk([`Animatik işi başlatıldı: ${res.job_id}`]);
      if (typeof EventSource !== 'undefined') {
        isGunluguneAboneOl(res.job_id, (ev) => {
          if (ev.line) setGunluk((onceki) => [...onceki.slice(-30), ev.line!]);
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
      setUretiyor(false);
    }
  };

  if (yukleniyor && !veri) {
    return (
      <div className="card">
        <p className="muted">Animatik yükleniyor...</p>
      </div>
    );
  }

  const planlar = veri?.shots ?? [];
  const animatikler = veri?.animatics ?? [];
  const seciliAnimatik = animatikler.find((a) => a.rel_path === seciliYol) ?? animatikler[0] ?? null;
  const kfHazir = planlar.filter((p) => Boolean(p.keyframe)).length;
  const toplamSure = planlar.reduce((t, p) => t + (Number(p.duration_s) || 0), 0);

  return (
    <section className="studyo-bolum calisma-alani" aria-label="Animatik çalışma alanı">
      <div className="panel-baslik">
        <div>
          <strong>Animatik Önizleme ve Ritim Kontrolü</strong>
          <div className="kucuk mono muted">
            {veri?.aspect ?? '16:9'} · {veri?.fps ?? 24} fps · 03_previz/animatic
          </div>
        </div>
        <button
          type="button"
          className="btn small"
          disabled={yukleniyor || uretiyor}
          onClick={() => void yukle()}
        >
          Yenile
        </button>
      </div>

      {hata && <div className="uyari-kutu bad-kutu">{hata}</div>}
      {bildirim && <div className="uyari-kutu ok-kutu">{bildirim}</div>}

      <div className="stats stats4">
        <div className="stat">
          <span className="kucuk muted">Durum</span>
          <b className={seciliAnimatik ? 'ok' : ''}>
            {seciliAnimatik ? 'Hazır' : 'Üretilmedi'}
          </b>
        </div>
        <div className="stat">
          <span className="kucuk muted">Toplam süre</span>
          <b>{toplamSure.toFixed(1)} sn</b>
        </div>
        <div className="stat">
          <span className="kucuk muted">Keyframe hazır</span>
          <b>
            {kfHazir} / {planlar.length}
          </b>
        </div>
        <div className="stat">
          <span className="kucuk muted">Animatik dosyası</span>
          <b>{animatikler.length}</b>
        </div>
      </div>

      <div className="card calisma-form">
        <div className="panel-baslik">
          <strong>Animatik Video Önizlemesi</strong>
          {animatikler.length > 1 && (
            <div className="sekme-seridi">
              {animatikler.map((a) => (
                <button
                  key={a.rel_path}
                  type="button"
                  className={`nav-sekme${a.rel_path === seciliAnimatik?.rel_path ? ' aktif' : ''}`}
                  onClick={() => setSeciliYol(a.rel_path)}
                >
                  {a.name}
                </button>
              ))}
            </div>
          )}
        </div>

        {seciliAnimatik ? (
          <>
            <div className="take">
              <video
                key={seciliAnimatik.rel_path}
                controls
                src={mediaUrl(slug, seciliAnimatik.rel_path)}
                aria-label={`Animatik video: ${seciliAnimatik.name}`}
              />
            </div>
            <div className="kucuk mono muted">
              {seciliAnimatik.rel_path}
              {seciliAnimatik.mtime
                ? ` · Güncelleme: ${new Date(seciliAnimatik.mtime * 1000).toLocaleString('tr-TR')}`
                : ''}
            </div>
          </>
        ) : (
          <div className="uyari-kutu">
            Henüz 03_previz/animatic altında üretilmiş bir animatik videosu yok. Aşağıdan yeniden
            üretebilirsiniz.
          </div>
        )}
      </div>

      <div className="card calisma-form">
        <strong>Animatik Üret / Yeniden Üret</strong>
        <div className="form-izgara">
          <div>
            <label className="alan-etiket" htmlFor="animatik-zoom">
              Kamera yakınlaştırma (Ken Burns)
            </label>
            <div className="secenek yan" role="radiogroup" id="animatik-zoom" aria-label="Kamera yakınlaştırma (Ken Burns)">
              {ZOOM_SECENEKLERI.map((s) => (
                <button
                  key={s.deger}
                  type="button"
                  className="pick"
                  role="radio"
                  aria-checked={zoom === s.deger}
                  onClick={() => setZoom(s.deger)}
                >
                  <div className="cap">
                    <div className="name">{s.ad}</div>
                  </div>
                </button>
              ))}
            </div>
          </div>
          <div>
            <label className="alan-etiket" htmlFor="animatik-muzik">
              Müzik dosyası (isteğe bağlı, proje içi yol)
            </label>
            <input
              id="animatik-muzik"
              className="giris mono"
              placeholder="06_ses/muzik/MX_tam.wav"
              value={muzikYol}
              onChange={(e) => setMuzikYol(e.target.value)}
            />
          </div>
          <div className="form-eylem">
            <button
              type="button"
              className="btn main"
              disabled={uretiyor}
              onClick={() => void animatikUret()}
            >
              {uretiyor
                ? 'Başlatılıyor...'
                : seciliAnimatik
                  ? 'Animatiği yeniden üret'
                  : 'Animatik üret'}
            </button>
          </div>
        </div>
      </div>

      <AnimatikMuzikKarti slug={slug} onDegisti={onDegisti} />

      {planlar.length > 0 && (
        <div className="card tablo-kap">
          <table className="veri-tablo">
            <thead>
              <tr>
                <th>Plan</th>
                <th>Süre</th>
                <th>Keyframe</th>
                <th>Amaç</th>
              </tr>
            </thead>
            <tbody>
              {planlar.map((p) => (
                <tr key={p.id}>
                  <td className="mono">{p.id}</td>
                  <td className="mono">{p.duration_s} sn</td>
                  <td>
                    <span className={`rozet ${p.keyframe ? 'ok' : 'bad'}`}>
                      {p.keyframe ? 'Hazır' : 'Eksik'}
                    </span>
                  </td>
                  <td className="kucuk muted">{p.purpose || '-'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {gunluk.length > 0 && (
        <div className="gunluk-kutu">
          <span className="kucuk muted">İş günlüğü</span>
          <pre className="gunluk-icerik">{gunluk.join('\n')}</pre>
        </div>
      )}
    </section>
  );
}
