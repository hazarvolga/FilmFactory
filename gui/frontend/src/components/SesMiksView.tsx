import { useCallback, useEffect, useState } from 'react';
import { apiFetch, mediaUrl } from '../api';
import { useJobSubscription } from '../hooks/useJob';
import type { AudioData } from '../types';
import { AudioTools } from './actions/AudioTools';
import { SfxList } from './SfxList';
import { SoundTimeline } from './SoundTimeline';
import { YuklemeSeridi } from './YuklemeSeridi';
import { ViewTitle } from './ViewTitle';

interface Props {
  slug: string;
  refreshTick?: number;
  notify: (msg: string) => void;
  onJobStarted?: (jobId: string) => void;
}

export function SesMiksView({ slug, refreshTick = 0, notify, onJobStarted }: Props) {
  const { subscribe: subscribeJob } = useJobSubscription();
  const [data, setData] = useState<AudioData | null>(null);
  const [yukHata, setYukHata] = useState<string | null>(null);
  const [measureOut, setMeasureOut] = useState<string>('');
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const res = await apiFetch<AudioData>(`/api/projects/${slug}/audio`);
      setData(res);
      setYukHata(null);
    } catch (err: unknown) {
      const ileti = err instanceof Error ? err.message : 'Ses verisi yuklenemedi';
      setYukHata(ileti);
      notify(ileti);
    }
  }, [slug, notify]);

  useEffect(() => {
    load();
  }, [load, refreshTick]);

  const handleRenderMix = async () => {
    setBusy(true);
    try {
      const res = await apiFetch<{ output: string; audio: AudioData }>(`/api/projects/${slug}/audio/mix/render`, {
        method: 'POST',
      });
      setData(res.audio);
      setMeasureOut(res.output);
      notify('Miks plani (mix.json) ve stem dosyalari uretildi.');
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Miks render hatasi');
    } finally {
      setBusy(false);
    }
  };

  const handleMeasureLatest = async () => {
    if (!data?.latest_mix_rel) return;
    try {
      const res = await apiFetch<{ raw: string }>(`/api/projects/${slug}/audio/measure`, {
        method: 'POST',
        body: JSON.stringify({ rel_path: data.latest_mix_rel }),
      });
      setMeasureOut(res.raw);
      notify('EBU R128 gurultu olcumu tamamlandi.');
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Olcum hatasi');
    }
  };

  const handleMasterYoutube = async () => {
    if (!data?.latest_mix_rel) return;
    setBusy(true);
    try {
      const res = await apiFetch<{ output: string; audio: AudioData }>(`/api/projects/${slug}/audio/mix/master`, {
        method: 'POST',
        body: JSON.stringify({
          in_rel_path: data.latest_mix_rel,
          out_rel_path: '06_ses/mix/mix_youtube_14lufs.wav',
          target: 'youtube',
        }),
      });
      setData(res.audio);
      setMeasureOut(res.output);
      notify('Iki gecisli -14 LUFS yayin masteri hazir.');
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Master hatasi');
    } finally {
      setBusy(false);
    }
  };

  const handleBatchTTS = async () => {
    try {
      const res = await apiFetch<{ job_id: string }>(`/api/projects/${slug}/audio/tts`, {
        method: 'POST',
        body: JSON.stringify({ mode: 'toplu' }),
      });
      onJobStarted?.(res.job_id);
      notify('Toplu seslendirme (TTS) isi baslatildi...');
      subscribeJob(res.job_id, (ev) => {
        if (ev.type === 'done') load();
      });
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'TTS baslatilamadi');
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <YuklemeSeridi yukleniyor={!data && !yukHata} hata={yukHata} onTekrar={() => { void load(); }} />
      <div className="view-header" style={{ marginBottom: 0 }}>
        <div>
          <ViewTitle className="view-title">Seslendirme, Stemler ve -14 LUFS Yayin Miksi</ViewTitle>
          <p className="view-subtitle">
            DX / MX / FX / AMB veri yollari, 48 kHz 24-bit stem ciktilari ve iki gecisli EBU R128 loudnorm.
          </p>
        </div>
        <div className="actions-row">
          <button className="btn" onClick={handleBatchTTS}>Toplu VO Uret</button>
          <button className="btn" onClick={handleMeasureLatest} disabled={!data?.latest_mix_rel}>
            EBU R128 Olc
          </button>
          <button className="btn" onClick={handleMasterYoutube} disabled={!data?.latest_mix_rel || busy}>
            -14 LUFS Master
          </button>
          <button className="btn btn-primary" onClick={handleRenderMix} disabled={busy}>
            {busy ? 'Isleniyor...' : 'Miks Render (mix.json)'}
          </button>
        </div>
      </div>

      {data?.latest_mix_rel && (
        <div className="panel">
          <div className="panel-title">
            <span>Guncel Miks Onizleme: {data.latest_mix_rel}</span>
          </div>
          <audio controls style={{ width: '100%' }} src={mediaUrl(slug, data.latest_mix_rel)} />
        </div>
      )}

      {measureOut && <div className="log-console">{measureOut}</div>}

      {data && <AudioTools slug={slug} audio={data} notify={notify} onAudio={setData} />}

      {data && <SoundTimeline timeline={data.timeline || { katmanlar: [], toplam_sn: 0 }} />}
      {data && <SfxList slug={slug} items={data.sfx_items || []} />}

      <div className="two-col">
        <div className="panel">
          <div className="panel-title"><span>Miks plani katmanlari (elle, mix.json) ({data?.mix_plan?.katmanlar?.length || 0})</span></div>
          <div className="queue-list">
            {(data?.mix_plan?.katmanlar || []).map((k, idx) => (
              <div key={`${k.file}-${idx}`} className="queue-row" style={{ gridTemplateColumns: '76px 1fr 56px 56px' }}>
                <span className="gate-chip gate-next">{k.bus}</span>
                <span className="mono" style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                  {k.file}
                </span>
                <span className="mono">{k.at}s</span>
                <span className="mono">{k.gain_db ?? 0} dB</span>
              </div>
            ))}
          </div>
        </div>

        <div className="panel">
          <div className="panel-title"><span>Stemler ve VO Kayitlari</span></div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            {(data?.stems || []).map((s) => (
              <div key={s.rel_path} className="setting-row" style={{ padding: '6px 0' }}>
                <span className="mono">{s.name}</span>
                <audio controls preload="none" style={{ height: 30, maxWidth: 260 }} src={mediaUrl(slug, s.rel_path)} />
              </div>
            ))}
            {(data?.vo_files || []).slice(0, 8).map((v) => (
              <div key={v.rel_path} className="setting-row" style={{ padding: '6px 0' }}>
                <span className="mono" style={{ fontSize: 11.5 }}>{v.name}</span>
                <audio controls preload="none" style={{ height: 30, maxWidth: 260 }} src={mediaUrl(slug, v.rel_path)} />
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
