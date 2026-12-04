import { useCallback, useEffect, useState, type JSX } from 'react';
import { apiFetch } from '../../api';
import { MusicCueTools } from '../../components/actions/MusicCueTools';
import { MuzikModuAnahtari } from '../../pages/AkisSayfa/onUcAdim/MuzikModuAnahtari';
import { uretimDurumGetir, type MuzikModu } from '../../lib/uretimDurum';
import type { MusicData } from '../../types';
import { EskiUyum } from '../eskiUyum';

interface Props {
  slug: string;
  onDegisti?: () => void;
}

/**
 * Animatik adımının eski Studio kartları (K6.1): müzik sırası anahtarı (Brief'teki aynı bileşen) ile cue başına
 * tempo haritası ve maket (click track). Eski bileşenler olduğu gibi kullanılır; veriyi kendi uçlarından okur.
 */
export function AnimatikMuzikKarti({ slug, onDegisti }: Props): JSX.Element {
  const [mod, setMod] = useState<MuzikModu | null>(null);
  const [music, setMusic] = useState<MusicData | null>(null);
  const [aktifCue, setAktifCue] = useState('');
  const [bildirim, setBildirim] = useState<string | null>(null);
  const [hata, setHata] = useState<string | null>(null);

  const oku = useCallback(async () => {
    try {
      const [durum, m] = await Promise.all([
        uretimDurumGetir(slug),
        apiFetch<MusicData>(`/api/projects/${encodeURIComponent(slug)}/music`),
      ]);
      setMod(durum.muzik_modu ?? 'music_first');
      setMusic(m);
      const cueler = m.cues ?? [];
      setAktifCue((onceki) => (cueler.some((c) => c.id === onceki) ? onceki : (cueler[0]?.id ?? '')));
      setHata(null);
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Müzik bilgisi okunamadı.');
    }
  }, [slug]);

  useEffect(() => {
    void oku();
  }, [oku]);

  const cueler = music?.cues ?? [];
  const cue = cueler.find((c) => c.id === aktifCue) ?? null;

  return (
    <div className="card calisma-form" aria-label="Geçici müzik ve tempo haritası">
      <strong>Geçici müzik ve tempo haritası</strong>
      <p className="kucuk muted">
        Animatik bu taslaklarla kurulur. Son skor, picture lock sonrası Skor ve ses adımında yazılır.
      </p>
      {hata && <div className="uyari-kutu bad-kutu">{hata}</div>}
      {bildirim && (
        <div className="uyari-kutu ok-kutu" role="status">
          {bildirim}
        </div>
      )}
      <EskiUyum>
        {mod && (
          <MuzikModuAnahtari
            slug={slug}
            mod={mod}
            onDegisti={() => {
              void oku();
              onDegisti?.();
            }}
            notify={setBildirim}
          />
        )}
        {cueler.length > 1 && (
          <div className="secenek yan" role="radiogroup" aria-label="Müzik cue'su">
            {cueler.map((c) => (
              <button
                key={c.id}
                type="button"
                className="pick"
                role="radio"
                aria-checked={c.id === cue?.id}
                onClick={() => setAktifCue(c.id)}
              >
                <div className="cap">
                  <div className="name">{c.id}</div>
                </div>
              </button>
            ))}
          </div>
        )}
        {cue ? (
          <MusicCueTools
            slug={slug}
            cue={cue}
            notify={setBildirim}
            onMusic={(m) => {
              setMusic(m);
              onDegisti?.();
            }}
          />
        ) : (
          music && (
            <p className="kucuk muted">
              Henüz müzik cue'su yok. Cue'lar Skor ve ses adımında müzik planından oluşturulur; sonra tempo haritası ve maket
              burada da kullanılabilir.
            </p>
          )
        )}
      </EskiUyum>
    </div>
  );
}
