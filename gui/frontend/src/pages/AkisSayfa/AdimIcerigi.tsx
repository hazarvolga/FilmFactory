import { useRef, useState } from 'react';
import { BriefView } from '../../components/BriefView';
import type { SayfaAdim } from '../../lib/akisSayfa';

export interface Hedef {
  sekme: 'brief' | 'mimari';
  alt: string;
  hikaye_sekmesi?: string;
}

/** Sunucudan gelen hedefi doğrular; tanınmayan her şey null. */
export function hedefCozumle(h: unknown): Hedef | null {
  if (typeof h !== 'object' || h === null) return null;
  const { sekme, alt, hikaye_sekmesi: hs } = h as Record<string, unknown>;
  if (sekme !== 'brief' && sekme !== 'mimari') return null;
  if (typeof alt !== 'string' || !alt) return null;
  if (hs === undefined) return { sekme, alt };
  if (typeof hs !== 'string') return null;
  return { sekme, alt, hikaye_sekmesi: hs };
}

interface Props {
  slug: string;
  adim: SayfaAdim;
  notify: (msg: string) => void;
  refreshTick: number;
  onKirli: (kirli: boolean) => void;
  onPilotChanged: () => void;
  onSaved: () => void;
}

type Sekme = Hedef['sekme'];
const SEKMELER: Sekme[] = ['brief', 'mimari'];
const yok = () => undefined;

/**
 * Adımın gerçek aracı. Brief ve mimari örnekleri ilk ihtiyaçta bağlanır, sonra bağlı kalır
 * (adımlar arası geçişte yazılan metin korunur); etkin olmayan örnek `hidden` + `inert` taşır.
 */
export function AdimIcerigi({ slug, adim, notify, refreshTick, onKirli, onPilotChanged, onSaved }: Props) {
  const hedef = hedefCozumle(adim.hedef);
  const [baglanan, setBaglanan] = useState<Sekme[]>(hedef ? [hedef.sekme] : []);
  const [n, setN] = useState(1);
  const sonAdim = useRef(adim.id);
  // Seçili adım değişince n artar (render sırasında türetilir; efekt gecikmesi yok).
  if (sonAdim.current !== adim.id) { sonAdim.current = adim.id; setN(n + 1); }
  if (hedef && !baglanan.includes(hedef.sekme)) setBaglanan([...baglanan, hedef.sekme]);

  const etkin = hedef?.sekme ?? null;
  return (
    <div className="akis-adim-icerigi">
      {!hedef && (
        <p className="akis-not" role="status">
          Bu adımın aracı bulunamadı.{' '}
          <a href={`#/film/${encodeURIComponent(slug)}/akis`}>Eski ekranda aç</a>
        </p>
      )}
      {SEKMELER.filter((s) => baglanan.includes(s)).map((s) => {
        const aktif = s === etkin;
        return (
          <div key={s} data-ornek={s} hidden={!aktif} inert={!aktif}>
            <BriefView slug={slug} mode={s} refreshTick={refreshTick} gomulu
              acilis={aktif && hedef ? { alt: hedef.alt, hikaye_sekmesi: hedef.hikaye_sekmesi, n } : undefined}
              notify={aktif ? notify : yok} onMode={yok}
              onKirli={aktif ? onKirli : undefined}
              onPilotChanged={onPilotChanged} onSaved={onSaved} />
          </div>
        );
      })}
    </div>
  );
}
