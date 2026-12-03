import { useCallback, useEffect, useRef, useState, type FormEvent, type JSX } from 'react';
import { SkorSesEskiGorunum } from './EskiGorunumler';
import { isGunluguneAboneOl, mediaUrl } from '../api';
import type { Approvals, AudioData, MusicData } from '../../types';

export interface EkranBilesenProps {
  slug: string;
  onDegisti?: () => void;
}

interface MeasureYaniti {
  ok: boolean;
  measurement?: Record<string, unknown> | null;
  raw?: string;
}

async function jsonIstek<T>(url: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(url, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers ?? {}),
    },
  });
  const text = await resp.text();
  let veri: Record<string, unknown> = {};
  try {
    veri = text ? (JSON.parse(text) as Record<string, unknown>) : {};
  } catch {
    veri = { detail: text };
  }
  if (!resp.ok) {
    const detail = typeof veri.detail === 'string' && veri.detail.trim()
      ? veri.detail.trim()
      : resp.statusText || `HTTP ${resp.status}`;
    throw new Error(detail);
  }
  return veri as T;
}

export function SkorSesEkrani({ slug, onDegisti }: EkranBilesenProps): JSX.Element {
  const enc = encodeURIComponent(slug);
  const [music, setMusic] = useState<MusicData | null>(null);
  const [audio, setAudio] = useState<AudioData | null>(null);
  const [approvals, setApprovals] = useState<Approvals | null>(null);

  const [aktifCueId, setAktifCueId] = useState('');
  const [temaNotu, setTemaNotu] = useState('');
  const [olcumCikti, setOlcumCikti] = useState<string>('');
  const [yukleniyor, setYukleniyor] = useState(true);
  const [mesgul, setMesgul] = useState<string | null>(null);
  const [hata, setHata] = useState<string | null>(null);
  const [bildirim, setBildirim] = useState<string | null>(null);

  const aboneKapatRef = useRef<(() => void)[]>([]);

  const abonelikleriKapat = useCallback(() => {
    for (const kapat of aboneKapatRef.current) {
      kapat();
    }
    aboneKapatRef.current = [];
  }, []);

  useEffect(() => {
    setAktifCueId('');
    setOlcumCikti('');
    return () => abonelikleriKapat();
  }, [slug, abonelikleriKapat]);

  const yukle = useCallback(async () => {
    setYukleniyor(true);
    setHata(null);
    try {
      const [musicRes, audioRes, appRes] = await Promise.all([
        jsonIstek<MusicData>(`/api/projects/${enc}/music`),
        jsonIstek<AudioData>(`/api/projects/${enc}/audio`),
        jsonIstek<Approvals>(`/api/projects/${enc}/approvals`).catch(() => null),
      ]);
      setMusic(musicRes);
      setAudio(audioRes);
      if (appRes) setApprovals(appRes);
      if (musicRes.cues.length > 0) {
        setAktifCueId((onceki) =>
          musicRes.cues.some((c) => c.id === onceki) ? onceki : musicRes.cues[0].id,
        );
      }
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Skor ve ses verisi yüklenemedi');
    } finally {
      setYukleniyor(false);
    }
  }, [enc]);

  useEffect(() => {
    void yukle();
  }, [yukle]);

  const iseAboneOl = useCallback(
    (jobId: string, basariMetni: string) => {
      if (typeof EventSource === 'undefined') return;
      const kapat = isGunluguneAboneOl(jobId, (ev) => {
        if (ev.type === 'done') {
          setBildirim(basariMetni);
          void yukle();
          onDegisti?.();
        } else if (ev.type === 'error') {
          setHata(ev.line || 'Ses/müzik işi hata ile sonlandı.');
        }
      });
      aboneKapatRef.current.push(kapat);
    },
    [yukle, onDegisti],
  );

  const aktifCue = music?.cues.find((c) => c.id === aktifCueId) ?? music?.cues[0] ?? null;
  const temaAdi = aktifCue?.tema || 'A';
  const temaKapiAdi = `tema ${temaAdi}`;
  const temaKapi = approvals?.kapilar?.find((k) => k.ad === temaKapiAdi);
  const temaOnayli = Boolean(
    (temaKapi && !temaKapi.sorun) || approvals?.kaynak?.tema?.[temaAdi],
  );

  const muzikPlaniOlustur = async () => {
    setMesgul('auto-plan');
    setHata(null);
    setBildirim(null);
    try {
      const res = await jsonIstek<{ music: MusicData }>(`/api/projects/${enc}/music/auto-plan`, {
        method: 'POST',
      });
      setMusic(res.music);
      if (res.music.cues.length > 0) {
        setAktifCueId(res.music.cues[0].id);
      }
      setBildirim('Müzik planı ve cue sayfası oluşturuldu.');
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Müzik planı oluşturulamadı');
    } finally {
      setMesgul(null);
    }
  };

  const temaOnayla = async (e: FormEvent) => {
    e.preventDefault();
    if (!temaNotu.trim()) return;
    setMesgul('tema');
    setHata(null);
    setBildirim(null);
    try {
      const res = await jsonIstek<Approvals>(`/api/projects/${enc}/approvals/tema`, {
        method: 'POST',
        body: JSON.stringify({ tema: temaAdi, note: temaNotu.trim() }),
      });
      setApprovals(res);
      setTemaNotu('');
      setBildirim(`Tema ${temaAdi} onaylandı.`);
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Tema onaylanamadı');
    } finally {
      setMesgul(null);
    }
  };

  const yeniAdayUret = async () => {
    if (!aktifCue) return;
    setMesgul('music-gen');
    setHata(null);
    setBildirim(null);
    try {
      const dry = await jsonIstek<{ confirm_token: string | null; gate_error?: string }>(
        `/api/projects/${enc}/music/cues/${encodeURIComponent(aktifCue.id)}/generate`,
        {
          method: 'POST',
          body: JSON.stringify({ mod: 'metin', aday: 1, dry_run: true }),
        },
      );
      if (!dry.confirm_token) {
        setHata(dry.gate_error || `Tema ${temaAdi} onayı gerekiyor.`);
        return;
      }
      const started = await jsonIstek<{ job_id: string }>(
        `/api/projects/${enc}/music/cues/${encodeURIComponent(aktifCue.id)}/generate`,
        {
          method: 'POST',
          body: JSON.stringify({
            mod: 'metin',
            aday: 1,
            dry_run: false,
            confirm_token: dry.confirm_token,
          }),
        },
      );
      setBildirim(`${aktifCue.id} için yeni müzik adayı üretimi başlatıldı.`);
      if (started.job_id) {
        iseAboneOl(started.job_id, `${aktifCue.id} yeni müzik adayı hazır.`);
      }
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Müzik adayı üretilemedi');
    } finally {
      setMesgul(null);
    }
  };

  const adaySec = async (dosya: string) => {
    if (!aktifCue) return;
    setMesgul(`sec-${dosya}`);
    setHata(null);
    setBildirim(null);
    try {
      const res = await jsonIstek<{ music: MusicData }>(
        `/api/projects/${enc}/music/cues/${encodeURIComponent(aktifCue.id)}/select`,
        {
          method: 'POST',
          body: JSON.stringify({ dosya }),
        },
      );
      setMusic(res.music);
      setBildirim(`${aktifCue.id} için aday seçildi.`);
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Müzik adayı seçilemedi');
    } finally {
      setMesgul(null);
    }
  };

  const muzikQc = async () => {
    if (!aktifCue) return;
    setMesgul('music-qc');
    setHata(null);
    try {
      const res = await jsonIstek<{ output: string; music: MusicData }>(
        `/api/projects/${enc}/music/cues/${encodeURIComponent(aktifCue.id)}/qc`,
        { method: 'POST' },
      );
      setMusic(res.music);
      setOlcumCikti(res.output || 'Müzik QC tamamlandı.');
      setBildirim(`${aktifCue.id} müzik QC tamamlandı.`);
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Müzik QC başarısız');
    } finally {
      setMesgul(null);
    }
  };

  const skoruBirlestir = async () => {
    setMesgul('merge');
    setHata(null);
    try {
      const res = await jsonIstek<{ music: MusicData }>(`/api/projects/${enc}/music/merge`, {
        method: 'POST',
      });
      setMusic(res.music);
      setBildirim('Tüm cue seçimleri birleştirildi (MX).');
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Skor birleştirilemedi');
    } finally {
      setMesgul(null);
    }
  };

  const topluVoUret = async () => {
    setMesgul('tts');
    setHata(null);
    try {
      const res = await jsonIstek<{ job_id: string }>(`/api/projects/${enc}/audio/tts`, {
        method: 'POST',
        body: JSON.stringify({ mode: 'toplu' }),
      });
      setBildirim('Toplu seslendirme (VO) başlatıldı.');
      if (res.job_id) {
        iseAboneOl(res.job_id, 'Toplu seslendirme (VO) tamamlandı.');
      }
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Toplu VO başlatılamadı');
    } finally {
      setMesgul(null);
    }
  };

  const miksRender = async () => {
    setMesgul('mix-render');
    setHata(null);
    try {
      const res = await jsonIstek<{ output: string; audio: AudioData }>(
        `/api/projects/${enc}/audio/mix/render`,
        { method: 'POST' },
      );
      setAudio(res.audio);
      if (res.output) setOlcumCikti(res.output);
      setBildirim('Miks planı (mix.json) ve stem dosyaları üretildi.');
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Miks render başarısız');
    } finally {
      setMesgul(null);
    }
  };

  const lufsOlc = async () => {
    if (!audio?.latest_mix_rel) return;
    setMesgul('measure');
    setHata(null);
    try {
      const res = await jsonIstek<MeasureYaniti>(`/api/projects/${enc}/audio/measure`, {
        method: 'POST',
        body: JSON.stringify({ rel_path: audio.latest_mix_rel }),
      });
      setOlcumCikti(
        res.raw || (res.measurement ? JSON.stringify(res.measurement, null, 2) : 'Ölçüm tamamlandı.'),
      );
      setBildirim('EBU R128 / LUFS ölçümü tamamlandı.');
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'LUFS ölçümü başarısız');
    } finally {
      setMesgul(null);
    }
  };

  const lufsMaster = async () => {
    if (!audio?.latest_mix_rel) return;
    setMesgul('mix-master');
    setHata(null);
    try {
      const res = await jsonIstek<{ output: string; audio: AudioData }>(
        `/api/projects/${enc}/audio/mix/master`,
        {
          method: 'POST',
          body: JSON.stringify({
            in_rel_path: audio.latest_mix_rel,
            out_rel_path: '06_ses/mix/mix_youtube_14lufs.wav',
            target: 'youtube',
          }),
        },
      );
      setAudio(res.audio);
      if (res.output) setOlcumCikti(res.output);
      setBildirim('-14 LUFS yayın miks masterı hazır.');
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : '-14 LUFS master başarısız');
    } finally {
      setMesgul(null);
    }
  };

  if (yukleniyor && !music && !audio) {
    return (
      <section className="studyo-bolum" aria-label="Skor ve ses ekranı">
        <div className="card">
          <p className="muted">Skor ve ses verisi yükleniyor...</p>
        </div>
      </section>
    );
  }

  return (
    <>
    <section className="studyo-bolum" aria-label="Skor ve ses ekranı">
      <div className="panel-baslik">
        <div>
          <h2>Skor ve Ses Miksi</h2>
          <p className="sub">
            Müzik adaylarını dinleyip seçin, tema onayını verin, SFX/VO kanallarını ve -14 LUFS yayın miksini yönetin.
          </p>
        </div>
        <button
          type="button"
          className="btn small"
          disabled={yukleniyor || mesgul !== null}
          onClick={() => void yukle()}
        >
          Yenile
        </button>
      </div>

      {hata && (
        <div className="uyari-kutu bad-kutu" role="alert">
          {hata}
        </div>
      )}
      {bildirim && (
        <div className="uyari-kutu ok-kutu" role="status">
          {bildirim}
        </div>
      )}

      <article className="card calisma-form" aria-label="Tema onayı ve müzik adayları">
        <div className="panel-baslik">
          <strong>Müzik Adayları ve Tema Onayı</strong>
          <div className="row">
            {(!music || music.cues.length === 0) && (
              <button
                type="button"
                className="btn main small"
                disabled={mesgul !== null}
                onClick={() => void muzikPlaniOlustur()}
              >
                Müzik Planı Oluştur
              </button>
            )}
            {aktifCue && (
              <>
                <button
                  type="button"
                  className="btn small"
                  disabled={mesgul !== null}
                  onClick={() => void muzikQc()}
                >
                  Müzik QC
                </button>
                <button
                  type="button"
                  className="btn small"
                  disabled={mesgul !== null}
                  onClick={() => void yeniAdayUret()}
                >
                  Yeni Aday Üret
                </button>
                <button
                  type="button"
                  className="btn main small"
                  disabled={mesgul !== null}
                  onClick={() => void skoruBirlestir()}
                >
                  Skoru Birleştir
                </button>
              </>
            )}
          </div>
        </div>

        {(music?.cues.length ?? 0) > 0 && (
          <div className="sekme-seridi" role="tablist" aria-label="Müzik cue listesi">
            {music?.cues.map((c) => (
              <button
                key={c.id}
                type="button"
                role="tab"
                aria-selected={c.id === aktifCue?.id}
                className={`btn small${c.id === aktifCue?.id ? ' main' : ''}`}
                onClick={() => setAktifCueId(c.id)}
              >
                {c.id} {c.bpm ? `· ${c.bpm} BPM` : ''}
              </button>
            ))}
          </div>
        )}

        {aktifCue ? (
          <>
            <div className="uyari-kutu">
              <div className="panel-baslik">
                <span>
                  <strong>Tema {temaAdi}</strong> — {aktifCue.gorev || aktifCue.sahne || aktifCue.id}
                </span>
                <span className={`rozet ${temaOnayli ? 'ok' : 'vurgu'}`}>
                  {temaOnayli ? 'Onaylı' : 'Onay bekliyor'}
                </span>
              </div>
              {!temaOnayli && (
                <form className="row ust-bosluk" onSubmit={(e) => void temaOnayla(e)}>
                  <input
                    className="giris"
                    style={{ flex: 1, minWidth: 220 }}
                    aria-label="Tema onay notu"
                    placeholder={`Tema ${temaAdi} için onay notunuz`}
                    value={temaNotu}
                    onChange={(e) => setTemaNotu(e.target.value)}
                  />
                  <button
                    type="submit"
                    className="btn main small"
                    disabled={mesgul !== null || !temaNotu.trim()}
                  >
                    {mesgul === 'tema' ? 'Onaylanıyor...' : `Tema ${temaAdi} Onayla`}
                  </button>
                </form>
              )}
            </div>

            {aktifCue.adaylar.length === 0 ? (
              <p className="kucuk muted">Bu cue için henüz müzik adayı üretilmedi.</p>
            ) : (
              <div className="is-listesi">
                {aktifCue.adaylar.map((aday) => (
                  <div key={aday.rel_path} className="is-satir" style={{ flexWrap: 'wrap' }}>
                    <div className="is-bilgi">
                      <div className="mono kucuk">
                        {aday.name}
                        {aday.selected && <span className="rozet ok" style={{ marginLeft: 8 }}>Seçili</span>}
                      </div>
                      <div className="kucuk muted">
                        {aday.puan != null ? `Puan: ${aday.puan}` : 'Puan yok'}
                        {aday.bpm != null ? ` · ${aday.bpm} BPM` : ''}
                        {aday.lufs != null ? ` · ${aday.lufs} LUFS` : ''}
                      </div>
                    </div>
                    <audio
                      controls
                      preload="none"
                      src={mediaUrl(slug, aday.rel_path)}
                      aria-label={`Müzik adayı: ${aday.name}`}
                    />
                    <button
                      type="button"
                      className={`btn small${aday.selected ? '' : ' main'}`}
                      disabled={mesgul !== null || aday.selected}
                      onClick={() => void adaySec(aday.rel_path)}
                    >
                      {aday.selected ? 'Seçili' : 'Seç'}
                    </button>
                  </div>
                ))}
              </div>
            )}
          </>
        ) : (
          <p className="kucuk muted">Henüz müzik cue planı yok.</p>
        )}

        {music?.mx_tam_rel && (
          <div className="alt-kart card">
            <span className="kucuk mono muted">Birleştirilmiş Skor: {music.mx_tam_rel}</span>
            <audio
              controls
              preload="none"
              style={{ width: '100%' }}
              src={mediaUrl(slug, music.mx_tam_rel)}
              aria-label="Birleştirilmiş skor"
            />
          </div>
        )}
      </article>

      <article className="card calisma-form" aria-label="Ses miksi ve LUFS ölçümü">
        <div className="panel-baslik">
          <strong>Miks ve -14 LUFS Ölçümü</strong>
          <div className="row">
            <button
              type="button"
              className="btn small"
              disabled={mesgul !== null}
              onClick={() => void topluVoUret()}
            >
              Toplu VO Üret
            </button>
            <button
              type="button"
              className="btn small"
              disabled={mesgul !== null || !audio?.latest_mix_rel}
              onClick={() => void lufsOlc()}
            >
              EBU R128 / LUFS Ölç
            </button>
            <button
              type="button"
              className="btn small"
              disabled={mesgul !== null || !audio?.latest_mix_rel}
              onClick={() => void lufsMaster()}
            >
              -14 LUFS Master
            </button>
            <button
              type="button"
              className="btn main small"
              disabled={mesgul !== null}
              onClick={() => void miksRender()}
            >
              {mesgul === 'mix-render' ? 'İşleniyor...' : 'Miks Render'}
            </button>
          </div>
        </div>

        {audio?.latest_mix_rel ? (
          <div className="alt-kart card">
            <span className="kucuk mono muted">Güncel Miks: {audio.latest_mix_rel}</span>
            <audio
              controls
              style={{ width: '100%' }}
              src={mediaUrl(slug, audio.latest_mix_rel)}
              aria-label="Güncel ses miksi"
            />
          </div>
        ) : (
          <p className="kucuk muted">Henüz miks çıktısı yok. Miks Render ile üretebilirsiniz.</p>
        )}

        {olcumCikti && (
          <pre className="gunluk-icerik" role="status">
            {olcumCikti}
          </pre>
        )}
      </article>

      <div className="grid2">
        <article className="card calisma-form" aria-label="SFX kanalları">
          <strong>SFX ve Ortam Kanalları ({audio?.sfx_items?.length ?? 0})</strong>
          {(audio?.sfx_items?.length ?? 0) === 0 ? (
            <p className="kucuk muted">Kayıtlı SFX öğesi yok.</p>
          ) : (
            <div className="is-listesi">
              {audio?.sfx_items.map((sfx) => (
                <div key={sfx.id} className="is-satir" style={{ flexWrap: 'wrap' }}>
                  <span className="rozet">{sfx.rol}</span>
                  <span className="is-bilgi kucuk">
                    {sfx.not_tr || sfx.id}
                  </span>
                  {sfx.rel_path && (
                    <audio
                      controls
                      preload="none"
                      src={mediaUrl(slug, sfx.rel_path)}
                      aria-label={`SFX: ${sfx.id}`}
                    />
                  )}
                </div>
              ))}
            </div>
          )}
        </article>

        <article className="card calisma-form" aria-label="VO ve stem kayıtları">
          <strong>
            VO ({audio?.vo_files?.length ?? 0}) ve Stemler ({audio?.stems?.length ?? 0})
          </strong>
          {(audio?.vo_files?.length ?? 0) === 0 && (audio?.stems?.length ?? 0) === 0 ? (
            <p className="kucuk muted">Henüz VO veya stem dosyası yok.</p>
          ) : (
            <div className="is-listesi">
              {(audio?.stems ?? []).map((st) => (
                <div key={st.rel_path} className="is-satir" style={{ flexWrap: 'wrap' }}>
                  <span className="rozet vurgu">STEM</span>
                  <span className="is-bilgi mono kucuk">{st.name}</span>
                  <audio
                    controls
                    preload="none"
                    src={mediaUrl(slug, st.rel_path)}
                    aria-label={`Stem: ${st.name}`}
                  />
                </div>
              ))}
              {(audio?.vo_files ?? []).map((vo) => (
                <div key={vo.rel_path} className="is-satir" style={{ flexWrap: 'wrap' }}>
                  <span className="rozet">VO</span>
                  <span className="is-bilgi mono kucuk">{vo.name}</span>
                  <audio
                    controls
                    preload="none"
                    src={mediaUrl(slug, vo.rel_path)}
                    aria-label={`VO: ${vo.name}`}
                  />
                </div>
              ))}
            </div>
          )}
        </article>
      </div>
    </section>
    <SkorSesEskiGorunum slug={slug} onDegisti={onDegisti} />
    </>
  );
}
