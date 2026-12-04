import { useCallback, useEffect, useState, type JSX } from 'react';
import type { Approvals, MasterData } from '../../types';
import { mediaUrl } from '../api';
import { PlanListesi, type PlanSatiri } from '../hub/PlanListesi';
import { Rozet } from '../hub/Rozet';
import { SagPanel } from '../hub/SagPanel';
import { UcKolon } from '../hub/UcKolon';
import { YerTutucu } from '../hub/YerTutucu';
import { usePlanSecimi } from '../hub/usePlanSecimi';
import { MasterEkrani } from './MasterEkrani';
import type { HubEkranProps } from './StoryboardHub';

interface QcYaniti {
  ok: boolean;
  exit_code: number;
  output: string;
  stderr?: string;
}
interface Secenek {
  value: string;
  label: string;
}

/** Eski ekranın ilk durum değerleri: Master oluştur aynı gövdeyi gönderir. */
const VARSAYILAN_MOTOR = 'realesrgan';
const VARSAYILAN_SES_DUZELTME = true;
const VARSAYILAN_LUFS = -14;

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

/** En-boy oranına göre çözünürlük seçenekleri (en çok üç); bilinmeyen varsayılan boyut başa eklenir. */
export function cozunurlukSecenekleri(aspect?: string, varsayilan?: string): Secenek[] {
  const temel: Secenek[] =
    aspect === '21:9'
      ? [{ value: '1920x804', label: '1080p' }, { value: '3840x1608', label: '4K' }]
      : aspect === '9:16'
        ? [{ value: '1080x1920', label: '1080p dikey' }, { value: '2160x3840', label: '4K dikey' }]
        : [{ value: '1920x1080', label: '1080p' }, { value: '2560x1440', label: '1440p' }, { value: '3840x2160', label: '4K' }];
  return varsayilan && !temel.some((s) => s.value === varsayilan) ? [{ value: varsayilan, label: varsayilan }, ...temel] : temel;
}

export interface QcOzeti {
  sorunlar: string[];
  uyarilar: string[];
  lufs: number | null;
}

/** Araç cümlesinin ilk parçası: parantez, noktalı virgül ya da virgülden öncesi. */
function kisaCumle(metin: string): string {
  return metin.split(/\s\(|;|,/)[0]!.trim();
}

/** Kalite kontrolü çıktısını kısa sorun/uyarı listesine çevirir; ham JSON kullanıcıya gösterilmez. */
export function qcOzeti(yanit: QcYaniti): QcOzeti {
  const ham = yanit.output || yanit.stderr || '';
  const bas = ham.indexOf('{');
  const son = ham.lastIndexOf('}');
  if (bas >= 0 && son > bas) {
    try {
      const veri = JSON.parse(ham.slice(bas, son + 1)) as { failures?: unknown; warnings?: unknown; loudness?: { I?: unknown } };
      const liste = (x: unknown) => (Array.isArray(x) ? x.filter((v): v is string => typeof v === 'string').map(kisaCumle) : []);
      return { sorunlar: liste(veri.failures), uyarilar: liste(veri.warnings), lufs: typeof veri.loudness?.I === 'number' ? veri.loudness.I : null };
    } catch {
      // JSON değilse düz metin olarak ele alınır.
    }
  }
  const ilk = ham.split('\n').map((x) => x.trim()).find(Boolean);
  return { sorunlar: ilk ? [ilk] : [], uyarilar: [], lufs: null };
}

function resimKilitli(onay: Approvals | null): boolean {
  if (!onay) return false;
  const kaynak = onay.kaynak as { picture_lock?: string } | undefined;
  if (kaynak && 'picture_lock' in kaynak) return Boolean(kaynak.picture_lock);
  const kapi = onay.kapilar?.find((k) => k.ad === 'picture_lock' || k.ad === 'picture-lock' || k.ad === 'kilit_2');
  return Boolean(kapi && !kapi.sorun);
}

function uzanti(rel: string): string {
  const nokta = rel.lastIndexOf('.');
  return nokta >= 0 ? rel.slice(nokta).toLowerCase() : 'Bilinmiyor';
}

function QcSatiri({ ad, deger, gecti }: { ad: string; deger: string; gecti: boolean }): JSX.Element {
  return (
    <li className="hub-master-qc__satir">
      {gecti ? (
        <span className="hub-master-qc__isaret ok" role="img" aria-label="Geçti">✓</span>
      ) : (
        <span className="hub-master-qc__isaret" aria-hidden="true">·</span>
      )}
      <span>{ad}</span>
      <span className="hub-master-qc__deger">{deger}</span>
      {gecti ? null : <small className="hub-master-qc__not">Henüz denetlenmedi</small>}
    </li>
  );
}

/** Master HUB: solda master dosyaları, ortada önizleme, sağda ayarlar ve kalite kontrolü. Eski ekran Gelişmiş'te. */
export function MasterHub({ slug, onDegisti, saltOkunur = false }: HubEkranProps): JSX.Element {
  const [veri, setVeri] = useState<MasterData | null>(null);
  const [onay, setOnay] = useState<Approvals | null>(null);
  const [hata, setHata] = useState<string | null>(null);
  const [okunamadi, setOkunamadi] = useState(false);
  const [bildirim, setBildirim] = useState<string | null>(null);
  const [islem, setIslem] = useState(false);
  const [boyut, setBoyut] = useState('');
  const [qc, setQc] = useState<{ rel: string; yanit: QcYaniti } | null>(null);
  const base = `/api/projects/${encodeURIComponent(slug)}`;

  const yukle = useCallback(async () => {
    try {
      setVeri(await istekJson<MasterData>(`${base}/master`));
      setOkunamadi(false);
      setHata(null);
    } catch (err: unknown) {
      setOkunamadi(true);
      setHata(err instanceof Error ? err.message : 'Master bilgisi okunamadı.');
    }
    try {
      setOnay(await istekJson<Approvals>(`${base}/approvals`));
    } catch {
      setOnay(null);
    }
  }, [base]);

  useEffect(() => {
    void yukle();
  }, [yukle]);

  const masterlar = veri?.masters ?? [];
  const { secili, sec } = usePlanSecimi(masterlar.map((m) => m.rel_path));
  const seciliMaster = masterlar.find((m) => m.rel_path === secili) ?? null;
  const secenekler = cozunurlukSecenekleri(veri?.aspect, veri?.default_size);
  const seciliBoyut = boyut || veri?.default_size || secenekler[secenekler.length - 1]!.value;
  const kilitli = resimKilitli(onay);
  const sonKurgu = veri?.rough_cuts?.[0] ?? null;
  const qcGecti = qc !== null && qc.rel === secili && qc.yanit.ok;
  const qcBuMaster = qc !== null && qc.rel === secili ? qc : null;
  const ozet = qcBuMaster ? qcOzeti(qcBuMaster.yanit) : null;
  const qcSorun = qcBuMaster && !qcBuMaster.yanit.ok ? ozet : null;
  const hedefLufs = veri?.target_lufs ?? VARSAYILAN_LUFS;

  const masterOlustur = async () => {
    setIslem(true);
    setHata(null);
    setBildirim(null);
    try {
      await istekJson(`${base}/master/conform`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ size: seciliBoyut, engine: VARSAYILAN_MOTOR, loudnorm: VARSAYILAN_SES_DUZELTME }),
      });
      setBildirim('Master üretimi başladı. İlerlemeyi iş kuyruğundan izleyebilirsiniz.');
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Master üretimi başlatılamadı.');
    } finally {
      setIslem(false);
    }
  };

  const kaliteKontrolu = async () => {
    if (!seciliMaster) return;
    setIslem(true);
    setHata(null);
    try {
      const yanit = await istekJson<QcYaniti>(`${base}/master/qc`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ rel_path: seciliMaster.rel_path, target_lufs: veri?.target_lufs ?? VARSAYILAN_LUFS, master: true }),
      });
      setQc({ rel: seciliMaster.rel_path, yanit });
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Kalite kontrolü çalıştırılamadı.');
    } finally {
      setIslem(false);
    }
  };

  const satirlar: PlanSatiri[] = masterlar.map((m) => ({
    id: m.rel_path,
    baslik: m.name,
    altBaslik: typeof m.size_mb === 'number' ? `${Math.round(m.size_mb)} MB` : undefined,
  }));

  const orta = (
    <div className="hub-sb-orta">
      {hata ? <p className="hub-ozet-hata" role="alert">{hata}</p> : null}
      {qcSorun ? (
        <div className="hub-ozet-hata" role="alert">
          <strong>{`Kalite kontrolü ${Math.max(qcSorun.sorunlar.length, 1)} sorun buldu`}</strong>
          <ul className="hub-master-sorunlar">
            {[...qcSorun.sorunlar, ...qcSorun.uyarilar].map((m) => <li key={m}>{m}</li>)}
          </ul>
        </div>
      ) : null}
      {seciliMaster ? (
        <video key={seciliMaster.rel_path} controls src={mediaUrl(slug, seciliMaster.rel_path)} className="hub-master-video" aria-label={`Master ${seciliMaster.name}`} />
      ) : veri ? (
        <YerTutucu baslik="Henüz master yok" aciklama="Görüntü kilidi onaylanınca sağdaki düğmeyle master oluşturabilirsiniz." />
      ) : null}
      {veri ? (
        <dl className="hub-sb-dl">
          <dt>Kaynak kurgu</dt>
          <dd>{sonKurgu ? sonKurgu.name : 'Kurgu yok'}</dd>
        </dl>
      ) : null}
    </div>
  );

  const ayrinti = (
    <div className="hub-master-ayar">
      <h3 className="hub-sb-alt">Çözünürlük</h3>
      <div role="radiogroup" aria-label="Çözünürlük" className="pick">
        {secenekler.map((s) => (
          <button key={s.value} type="button" role="radio" aria-checked={s.value === seciliBoyut} className={s.value === seciliBoyut ? 'on' : ''} disabled={saltOkunur} onClick={() => setBoyut(s.value)}>
            {s.label}
          </button>
        ))}
      </div>
      <dl className="hub-sb-dl">
        <dt>Renk</dt>
        <dd>{veri?.color_standard || 'Rec.709'}</dd>
        <dt>Görüntü kilidi</dt>
        <dd>{kilitli ? <Rozet durum="hazir">Onaylı</Rozet> : <Rozet durum="bekliyor">Bekliyor</Rozet>}</dd>
      </dl>
      <h3 className="hub-sb-alt">Kalite kontrolü</h3>
      <ul className="hub-master-qc" aria-label="Kalite kontrolü">
        <QcSatiri ad="Çözünürlük" deger={seciliBoyut.replace('x', '×')} gecti={qcGecti} />
        <QcSatiri ad="Ses yüksekliği" deger={ozet?.lufs != null ? `${ozet.lufs.toFixed(1)} LUFS ölçüldü (hedef ${hedefLufs})` : `${hedefLufs} LUFS hedef`} gecti={qcGecti} />
        <QcSatiri ad="Dosya türü" deger={seciliMaster ? uzanti(seciliMaster.rel_path) : 'Master yok'} gecti={qcGecti} />
      </ul>
      {kilitli ? null : <p className="hub-ses-not">Görüntü kilidi onaylanmadan master oluşturulamaz.</p>}
      {bildirim ? <p role="status" className="hub-sb-eylem">{bildirim}</p> : null}
    </div>
  );

  return (
    <UcKolon
      sol={
        <PlanListesi
          baslik="Master dosyaları"
          satirlar={satirlar}
          secili={secili}
          onSec={sec}
          bos={<p className="hub-ozet-bos">{okunamadi ? 'Master listesi okunamadı' : 'Master yok'}</p>}
        />
      }
      solBaslik="Master dosyaları"
      orta={orta}
      ortaBaslik="Master önizleme"
      sag={
        <SagPanel
          baslik="Master ayarları"
          ayrinti={ayrinti}
          gelismis={
            <fieldset className="calisma-fieldset" disabled={saltOkunur}>
              <MasterEkrani slug={slug} onDegisti={onDegisti} />
            </fieldset>
          }
          eylem={
            <>
              <button type="button" className="btn main" disabled={saltOkunur || islem || !kilitli || !veri} onClick={() => void masterOlustur()}>
                Master oluştur
              </button>
              <button type="button" className="btn" disabled={saltOkunur || islem || !seciliMaster} onClick={() => void kaliteKontrolu()}>
                Kalite kontrolü çalıştır
              </button>
            </>
          }
        />
      }
    />
  );
}
