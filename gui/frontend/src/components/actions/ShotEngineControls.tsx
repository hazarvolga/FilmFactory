import { useEffect, useRef, useState } from 'react';
import { apiFetch } from '../../api';
import { useJobSubscription } from '../../hooks/useJob';
import { bitisBildirimi } from '../../hooks/jobBitis';
import type { MimariParams, Sahne3DParams, ShotYazi, StoryboardData } from '../../types';
import { ConfirmJobModal } from '../ConfirmJobModal';
import { KodSablonSecici } from './KodSablonSecici';
import { MimariParamsForm } from './MimariParamsForm';
import { Sahne3DNesneAyarlari } from './Sahne3DNesneAyarlari';
import { Select } from '../ui/Select';

export type KodSablon = 'pafta' | 'baslik' | 'veri' | 'jenerik' | 'mimari' | 'sahne3d';
type KodSeviye = '1080p' | '1440p' | '4k';

interface Props {
  slug: string;
  shotId: string;
  engine: string;
  kodSablon?: KodSablon;
  /** true ise şablon planın içeriğine göre otomatik seçilmiştir (kayıtlı açık seçim yok). */
  kodSablonOtomatik?: boolean;
  mimari?: MimariParams;
  sahne3d?: Sahne3DParams;
  durationS?: number;
  yazi?: ShotYazi | null;
  compact?: boolean;
  showTemplateSelect?: boolean;
  notify: (msg: string) => void;
  onUpdated: (storyboard: StoryboardData) => void;
  onJobStarted?: (jobId: string) => void;
}

const SEVIYELER: KodSeviye[] = ['1080p', '1440p', '4k'];

type RenderTuru = 'kod' | 'yazi';
interface BekleyenRender {
  tur: RenderTuru;
  govde: Record<string, unknown>;
  token: string;
  dry: { estimate?: string; stdout?: string };
}

/** Per-shot engine selector (`AI ile üret` vs `Kodla üret`) + CPU HTML Canvas render trigger. */
export function ShotEngineControls({
  slug,
  shotId,
  engine,
  kodSablon,
  kodSablonOtomatik = false,
  mimari,
  sahne3d,
  durationS,
  yazi,
  compact = false,
  showTemplateSelect = false,
  notify,
  onUpdated,
  onJobStarted,
}: Props) {
  const { subscribe: subscribeJob } = useJobSubscription();
  const [saving, setSaving] = useState(false);
  const [rendering, setRendering] = useState(false);
  const [bekleyen, setBekleyen] = useState<BekleyenRender | null>(null);
  const [sablon, setSablon] = useState<KodSablon>(kodSablon || 'pafta');
  const [sablonHata, setSablonHata] = useState<string | null>(null);
  const [sahne3dHata, setSahne3dHata] = useState<string | null>(null);
  const [seviye, setSeviye] = useState<KodSeviye>('1080p');
  const [fps, setFps] = useState<24 | 30 | 60>(24);
  const [durText, setDurText] = useState<string>(durationS != null ? String(durationS) : '');
  const sonSure = useRef<number | null>(durationS ?? null);   // blur ve 'Süreyi kaydet' çift istek atmasın
  const [yaziBaslik, setYaziBaslik] = useState<string>(yazi?.baslik || '');
  const [yaziAlt, setYaziAlt] = useState<string>(yazi?.alt || '');
  const [yaziKonum, setYaziKonum] = useState<'sol' | 'sag'>(yazi?.konum === 'sag' ? 'sag' : 'sol');

  const isMimari = sablon === 'mimari';
  const isSahne3d = sablon === 'sahne3d';
  const isThree = isMimari || isSahne3d;
  const isKod = engine === 'kod';
  const isBlender = engine === 'blender';
  const hasYazi = Boolean(yazi?.baslik?.trim());
  // Yazı bindirmesi yalnız AI/kod planlarında anlamlı; Blender planında (yazısı yoksa) gösterilmez: süre kaydıyla karışmasın.
  const showYazi = !isBlender || hasYazi;

  useEffect(() => {
    if (kodSablon) setSablon(kodSablon);
  }, [kodSablon]);

  useEffect(() => {
    setDurText(durationS != null ? String(durationS) : '');
    sonSure.current = durationS ?? null;
  }, [durationS]);

  useEffect(() => {
    setYaziBaslik(yazi?.baslik || '');
    setYaziAlt(yazi?.alt || '');
    setYaziKonum(yazi?.konum === 'sag' ? 'sag' : 'sol');
  }, [yazi?.baslik, yazi?.alt, yazi?.konum]);

  const patchSahne3d = async (next: Sahne3DParams) => {
    if (next.suru_sayisi !== undefined && (!Number.isFinite(next.suru_sayisi) || next.suru_sayisi < 1)) {
      notify('Geçersiz sürü sayısı.');
      return;
    }
    if (
      next.anim_baslangic_s !== undefined &&
      (!Number.isFinite(next.anim_baslangic_s) || next.anim_baslangic_s < 0 || next.anim_baslangic_s > 3600)
    ) {
      notify('Animasyon başlangıç saniyesi 0..3600 arasında geçerli bir sayı olmalı.');
      return;
    }
    try {
      const res = await apiFetch<{ storyboard: StoryboardData }>(
        `/api/projects/${slug}/shots/${shotId}/meta`,
        {
          method: 'PATCH',
          body: JSON.stringify({ sahne3d: next }),
        },
      );
      setSahne3dHata(null);
      onUpdated?.(res.storyboard);
    } catch (err: unknown) {
      const mesaj = err instanceof Error ? err.message : '3B sahne parametresi kaydedilemedi';
      setSahne3dHata(mesaj);
      notify(mesaj);
    }
  };

  const saveDuration = async () => {
    const raw = durText.trim();
    if (raw === '') {
      setDurText(durationS != null ? String(durationS) : '');
      return;
    }
    const val = Number(raw);
    if (!Number.isFinite(val) || val < 0.5 || val > 120) {
      notify('Plan süresi 0.5..120 saniye arasında geçerli bir sayı olmalı.');
      setDurText(durationS != null ? String(durationS) : '');
      return;
    }
    if (val === sonSure.current) return;
    const onceki = sonSure.current;
    sonSure.current = val;                       // istekten ÖNCE işaretle: blur + düğme aynı anda tek istek atar
    try {
      const res = await apiFetch<{ storyboard: StoryboardData }>(
        `/api/projects/${slug}/shots/${shotId}/meta`,
        {
          method: 'PATCH',
          body: JSON.stringify({ duration_s: val }),
        },
      );
      onUpdated(res.storyboard);
      notify(`${shotId} plan süresi ${val} sn olarak kaydedildi.`);
    } catch (err: unknown) {
      sonSure.current = onceki;
      notify(err instanceof Error ? err.message : 'Plan süresi kaydedilemedi');
    }
  };

  const saveYazi = async () => {
    const baslik = yaziBaslik.trim();
    const alt = yaziAlt.trim();
    if (!baslik) {
      notify('Yazı başlığı boş olamaz.');
      return;
    }
    try {
      const res = await apiFetch<{ storyboard: StoryboardData }>(
        `/api/projects/${slug}/shots/${shotId}/meta`,
        {
          method: 'PATCH',
          body: JSON.stringify({ yazi: { baslik, alt, konum: yaziKonum } }),
        },
      );
      onUpdated(res.storyboard);
      notify(`${shotId} yazı bindirmesi kaydedildi.`);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Yazı bindirmesi kaydedilemedi');
    }
  };

  const clearYazi = async () => {
    try {
      const res = await apiFetch<{ storyboard: StoryboardData }>(
        `/api/projects/${slug}/shots/${shotId}/meta`,
        {
          method: 'PATCH',
          body: JSON.stringify({ yazi: {} }),
        },
      );
      onUpdated(res.storyboard);
      notify(`${shotId} yazı bindirmesi kaldırıldı.`);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Yazı bindirmesi kaldırılamadı');
    }
  };

  const changeSablon = async (next: KodSablon) => {
    setSablon(next);
    try {
      const res = await apiFetch<{ storyboard: StoryboardData }>(
        `/api/projects/${slug}/shots/${shotId}/meta`,
        {
          method: 'PATCH',
          body: JSON.stringify({ kod_sablon: next }),
        },
      );
      setSablonHata(null);
      onUpdated(res.storyboard);
    } catch (err: unknown) {
      const mesaj = err instanceof Error ? err.message : 'Kod şablonu kaydedilemedi';
      setSablonHata(mesaj);
      notify(mesaj);
    }
  };

  const switchEngine = async (next: 'h3' | 'kod' | 'blender') => {
    if (next === (isKod ? 'kod' : isBlender ? 'blender' : 'h3') || saving) return;
    setSaving(true);
    try {
      const res = await apiFetch<{ storyboard: StoryboardData }>(
        `/api/projects/${slug}/shots/${shotId}/meta`,
        {
          method: 'PATCH',
          body: JSON.stringify({ engine: next }),
        },
      );
      onUpdated(res.storyboard);
      notify(`${shotId} motoru: ${next === 'kod' ? 'Kodla üret (CPU Canvas)' : next === 'blender' ? 'Blender ile üret (headless, H3 gerekmez)' : 'AI ile üret (MiniMax H3)'}.`);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Motor guncellenemedi');
    } finally {
      setSaving(false);
    }
  };

  const kodGovde = (): Record<string, unknown> => ({
    plan: shotId,
    sablon: showTemplateSelect ? sablon : undefined,
    seviye: showTemplateSelect ? seviye : undefined,
    fps: showTemplateSelect ? fps : undefined,
  });

  /** Paket1 G1: render önce denetlenir (dry-run belirteci); iş yalnız onay penceresindeki "Başlat" ile başlar. */
  const denetle = async (tur: RenderTuru, govde: Record<string, unknown>) => {
    if (rendering || bekleyen) return;
    try {
      const dry = await apiFetch<{ confirm_token?: string | null; estimate?: string; stdout?: string; stderr?: string }>(
        `/api/projects/${slug}/kod/render`,
        { method: 'POST', body: JSON.stringify({ ...govde, dry_run: true }) },
      );
      if (!dry.confirm_token) {
        notify(dry.stderr?.trim() || 'Render denetimi onay belirteci döndürmedi.');
        return;
      }
      setBekleyen({ tur, govde, token: dry.confirm_token, dry: { estimate: dry.estimate, stdout: dry.stdout } });
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Render denetimi başarısız');
    }
  };

  const triggerKodRender = async (govde: Record<string, unknown>, token: string) => {
    if (rendering) return;
    setRendering(true);
    try {
      const res = await apiFetch<{ job_id: string }>(`/api/projects/${slug}/kod/render`, {
        method: 'POST',
        body: JSON.stringify({ ...govde, dry_run: false, confirm_token: token }),
      });
      onJobStarted?.(res.job_id);
      notify(isSahne3d
        ? `${shotId} 3B Sahne (.glb · Three.js · ${seviye} · ${fps}fps) render ediliyor...`
        : isMimari
          ? `${shotId} mimari 3B render (three.js · ${seviye} · ${fps}fps)...`
          : `${shotId} kodla uretiliyor (CPU / HTML Canvas · ${seviye === '4k' ? '4K' : seviye} · ${fps}fps)...`);
      subscribeJob(res.job_id, (ev) => {
        if (ev.type === 'done' || ev.type === 'error') {
          setRendering(false);
          notify(bitisBildirimi(`${shotId} kodla uretim`, ev));
        }
      });
    } catch (err: unknown) {
      setRendering(false);
      notify(err instanceof Error ? err.message : 'Kodla uretim baslatilamadi');
    }
  };

  const triggerYaziRender = async (govde: Record<string, unknown>, token: string) => {
    if (rendering) return;
    setRendering(true);
    try {
      const res = await apiFetch<{ job_id: string }>(`/api/projects/${slug}/kod/render`, {
        method: 'POST',
        body: JSON.stringify({ ...govde, dry_run: false, confirm_token: token }),
      });
      onJobStarted?.(res.job_id);
      notify(`${shotId} kinetik yazı bindirmesi üretiliyor...`);
      subscribeJob(res.job_id, (ev) => {
        if (ev.type === 'done' || ev.type === 'error') {
          setRendering(false);
          notify(bitisBildirimi(`${shotId} yazı bindirmesi`, ev));
        }
      });
    } catch (err: unknown) {
      setRendering(false);
      notify(err instanceof Error ? err.message : 'Yazı bindirmesi başlatılamadı');
    }
  };

  const onayla = () => {
    if (!bekleyen) return;
    const { tur, govde, token } = bekleyen;
    setBekleyen(null);
    void (tur === 'yazi' ? triggerYaziRender(govde, token) : triggerKodRender(govde, token));
  };

  return (
    <div className={`engine-bar ${compact ? 'compact' : ''}`}>
      <div className="engine-seg" role="group" aria-label={`${shotId} uretim motoru`}>
        <button
          type="button"
          className={`engine-btn ${!isKod && !isBlender ? 'on' : ''}`}
          disabled={saving}
          aria-pressed={!isKod && !isBlender}
          onClick={() => switchEngine('h3')}
        >
          AI ile üret
        </button>
        <button
          type="button"
          className={`engine-btn ${isKod ? 'on kod' : ''}`}
          disabled={saving}
          aria-pressed={isKod}
          onClick={() => switchEngine('kod')}
        >
          Kodla üret
        </button>
        <button
          type="button"
          className={`engine-btn ${isBlender ? 'on' : ''}`}
          disabled={saving}
          aria-pressed={isBlender}
          onClick={() => switchEngine('blender')}
        >
          Blender ile üret
        </button>
      </div>

      {isKod && (
        <div className="kod-action-row">
          {showTemplateSelect && (
            <KodSablonSecici
              shotId={shotId}
              value={sablon}
              otomatik={kodSablonOtomatik}
              hata={sablonHata}
              onChange={(n) => void changeSablon(n)}
            />
          )}
          {showTemplateSelect && (
            <>
              <Select
                className="shot-file-select mono"
                aria-label={`${shotId} render kalitesi`}
                value={seviye}
                onChange={(v) => setSeviye(v as KodSeviye)}
              >
                {SEVIYELER.map((sv) => <option key={sv} value={sv}>{sv === '4k' ? '4K' : sv}</option>)}
              </Select>
              <Select
                className="shot-file-select mono"
                aria-label={`${shotId} kare hızı`}
                value={String(fps)}
                onChange={(v) => setFps(Number(v) as 24 | 30 | 60)}
              >
                {[24, 30, 60].map((f) => <option key={f} value={String(f)}>{f} fps</option>)}
              </Select>
            </>
          )}
          <button
            type="button"
            className="btn btn-sm btn-kod"
            disabled={rendering}
            onClick={() => void denetle('kod', kodGovde())}
          >
            {rendering ? 'Üretiliyor...' : 'Kodla üret'}
          </button>
          {isSahne3d ? (
            <span className="kod-badge" title="Projedeki .glb 3B modelleri GLTFLoader ve AnimationMixer ile render edilir">
              three.js 3B · .glb sahne · {seviye === '4k' ? '4K' : seviye} · {fps}fps
            </span>
          ) : isMimari ? (
            <span className="kod-badge" title="three.js WebGL ile gerçek 3B geometri: çizgiler kareden kareye kaymaz">
              three.js 3B · düz çizgi · {seviye === '4k' ? '4K' : seviye} · {fps}fps
            </span>
          ) : (
            <span className="kod-badge" title="HTML Canvas 2D ile CPU üzerinden render edilir">
              CPU / HTML Canvas · GPU kullanmaz · {seviye === '4k' ? '4K' : seviye} · {fps}fps
            </span>
          )}
        </div>
      )}
      {isKod && isMimari && !compact && (
        <MimariParamsForm slug={slug} shotId={shotId} value={mimari} notify={notify} onUpdated={onUpdated} />
      )}
      {isKod && isSahne3d && !compact && (
        <Sahne3DNesneAyarlari shotId={shotId} sahne3d={sahne3d} hata={sahne3dHata} onPatch={patchSahne3d} />
      )}
      {isKod && isSahne3d && !compact && (
        <div className="kod-action-row" style={{ marginTop: 6, flexWrap: 'wrap' }}>
          <Select
            className="shot-file-select mono"
            aria-label={`${shotId} 3B kamera`}
            value={sahne3d?.kamera || 'orbit'}
            onChange={(v) => void patchSahne3d({ ...sahne3d, kamera: v as Sahne3DParams['kamera'] })}
          >
            <option value="orbit">Kamera: Orbit</option>
            <option value="dolly">Kamera: Dolly</option>
            <option value="crane">Kamera: Crane</option>
            <option value="push_in">Kamera: Push-In</option>
            <option value="low_angle">Kamera: Alçak Açı</option>
          </Select>
          <Select
            className="shot-file-select mono"
            aria-label={`${shotId} 3B ortam`}
            value={sahne3d?.ortam || 'gece_sis'}
            onChange={(v) => void patchSahne3d({ ...sahne3d, ortam: v as Sahne3DParams['ortam'] })}
          >
            <option value="gece_sis">Ortam: Gece Sis</option>
            <option value="studyo_karanlik">Ortam: Karanlık Stüdyo</option>
            <option value="altin_saat">Ortam: Altın Saat</option>
            <option value="gun_isigi">Ortam: Gün Işığı</option>
          </Select>
          <Select
            className="shot-file-select mono"
            aria-label={`${shotId} sürü sayısı`}
            value={String(sahne3d?.suru_sayisi || 1)}
            onChange={(v) => void patchSahne3d({ ...sahne3d, suru_sayisi: Number(v) })}
          >
            <option value="1">Karakter: 1 (Tek)</option>
            <option value="4">Sürü: 4 (SkeletonUtils)</option>
            <option value="8">Sürü: 8 (SkeletonUtils)</option>
            <option value="12">Sürü: 12 (SkeletonUtils)</option>
            <option value="20">Sürü: 20 (Kalabalık)</option>
          </Select>
          <Select
            className="shot-file-select mono"
            aria-label={`${shotId} animasyon klibi`}
            value={sahne3d?.anim_klip || 'auto'}
            onChange={(v) => void patchSahne3d({ ...sahne3d, anim_klip: v as Sahne3DParams['anim_klip'] })}
          >
            <option value="auto">Animasyon: Otomatik</option>
            <option value="walk">Animasyon: Walk (Yürü)</option>
            <option value="run">Animasyon: Run (Koş)</option>
            <option value="idle">Animasyon: Idle (Bekle)</option>
          </Select>
          <Select
            className="shot-file-select mono"
            aria-label={`${shotId} 3B kadraj`}
            value={sahne3d?.kadraj || 'standart'}
            onChange={(v) => void patchSahne3d({ ...sahne3d, kadraj: v as Sahne3DParams['kadraj'] })}
          >
            <option value="standart">Kadraj: Standart</option>
            <option value="yuksek_yapi">Kadraj: Yüksek Yapı</option>
          </Select>
          {sahne3d?.kadraj === 'yuksek_yapi' && (
            <Select
              className="shot-file-select mono"
              aria-label={`${shotId} plan sonu ortamı`}
              title="Plan boyunca ışık, seçili ortamdan bu ortama geçer."
              value={sahne3d?.ortam_son || ''}
              onChange={(v) => {
                const { ortam_son: _eski, ...kalan } = sahne3d || {};
                const next: Sahne3DParams = v
                  ? { ...kalan, ortam_son: v as Sahne3DParams['ortam_son'] }
                  : kalan;
                void patchSahne3d(next);
              }}
            >
              <option value="">Işık geçişi: Yok</option>
              <option value="altin_saat">Geçiş: Altın Saat</option>
              <option value="gun_isigi">Geçiş: Gün Işığı</option>
              <option value="gece_sis">Geçiş: Mavi Saat</option>
              <option value="studyo_karanlik">Geçiş: Karanlık Stüdyo</option>
            </Select>
          )}
          <input
            key={`${shotId}-anim-${sahne3d?.anim_baslangic_s ?? ''}`}
            className="shot-file-select mono"
            type="number"
            min={0}
            max={3600}
            step={0.5}
            style={{ width: 150 }}
            aria-label={`${shotId} animasyon başlangıç saniyesi`}
            title="GLB animasyonunun bu planın başındaki saniyesi. Boşsa animasyon 0'dan döner."
            placeholder="Anim. başlangıç sn"
            defaultValue={sahne3d?.anim_baslangic_s ?? ''}
            onBlur={(e) => {
              const ham = e.target.value.trim();
              const { anim_baslangic_s: _eski, ...kalan } = sahne3d || {};
              const next: Sahne3DParams = ham === '' ? kalan : { ...kalan, anim_baslangic_s: Number(ham) };
              if ((next.anim_baslangic_s ?? null) === (sahne3d?.anim_baslangic_s ?? null)) return;
              void patchSahne3d(next);
            }}
          />
        </div>
      )}
      {!compact && (
        <div className="kod-action-row" style={{ marginTop: 6, flexWrap: 'wrap' }}>
          <label className="mono" style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
            <span>Plan süresi (sn)</span>
            <input
              className="shot-file-select mono"
              type="number"
              min={0.5}
              max={120}
              step={0.25}
              style={{ width: 90 }}
              aria-label={`${shotId} plan süresi (sn)`}
              title="Plan süresi (0.5..120 saniye). Enter ya da Süreyi kaydet ile kaydedilir."
              placeholder="Süre (sn)"
              value={durText}
              onChange={(e) => setDurText(e.target.value)}
              onBlur={() => void saveDuration()}
              onKeyDown={(e) => { if (e.key === 'Enter') void saveDuration(); }}
            />
          </label>
          <button type="button" className="btn btn-sm" aria-label={`${shotId} plan süresini kaydet`} onClick={() => void saveDuration()}>
            Süreyi kaydet
          </button>
          {showYazi && (
            <>
          <input
            className="shot-file-select"
            type="text"
            maxLength={80}
            style={{ width: 160 }}
            aria-label={`${shotId} yazı başlığı`}
            placeholder="Yazı başlığı"
            value={yaziBaslik}
            onChange={(e) => setYaziBaslik(e.target.value)}
          />
          <input
            className="shot-file-select"
            type="text"
            maxLength={140}
            style={{ width: 180 }}
            aria-label={`${shotId} alt yazı`}
            placeholder="Alt metin"
            value={yaziAlt}
            onChange={(e) => setYaziAlt(e.target.value)}
          />
          <Select
            className="shot-file-select mono"
            aria-label={`${shotId} yazı konumu`}
            value={yaziKonum}
            onChange={(v) => setYaziKonum(v as 'sol' | 'sag')}
          >
            <option value="sol">Konum: Sol</option>
            <option value="sag">Konum: Sağ</option>
          </Select>
          <button type="button" className="btn btn-sm" onClick={() => void saveYazi()}>
            Yazıyı kaydet
          </button>
            </>
          )}
          {hasYazi && (
            <>
              <button type="button" className="btn btn-sm btn-ghost" onClick={() => void clearYazi()}>
                Yazıyı kaldır
              </button>
              <button
                type="button"
                className="btn btn-sm btn-kod"
                disabled={rendering || !hasYazi}
                onClick={() => void denetle('yazi', { plan: shotId, yazi: true })}
              >
                {rendering ? 'Üretiliyor...' : 'Yazı bindirmesi üret'}
              </button>
            </>
          )}
        </div>
      )}
      <ConfirmJobModal
        pending={bekleyen && {
          label: bekleyen.tur === 'yazi' ? `${shotId} yazı bindirmesi` : `${shotId} kodla üretim`,
          dry: bekleyen.dry,
        }}
        hint={bekleyen?.tur === 'kod' && isThree ? undefined : 'GPU kullanmaz; CPU / HTML Canvas ile işlenir.'}
        onCancel={() => setBekleyen(null)}
        onConfirm={onayla}
      />
    </div>
  );
}
