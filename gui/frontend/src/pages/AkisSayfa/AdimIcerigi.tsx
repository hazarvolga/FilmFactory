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
type Acilis = { alt: string; hikaye_sekmesi?: string; n: number };
const SEKMELER: Sekme[] = ['brief', 'mimari'];
const yok = () => undefined;

interface Kancalar { notify: (m: string) => void; onKirli: (k: boolean) => void; onPilotChanged: () => void; onSaved: () => void }

/** Her örneğe kimliği hiç değişmeyen geri çağrılar verir (BriefView `notify` değişince yeniden yükler). */
function useKararliKancalar(props: Kancalar, etkin: Sekme | null) {
  const son = useRef({ props, etkin });
  son.current = { props, etkin };
  const kirli = useRef<Record<Sekme, boolean>>({ brief: false, mimari: false });
  const [kancalar] = useState(() => {
    const yap = (s: Sekme) => ({
      notify: (m: string) => { if (son.current.etkin === s) son.current.props.notify(m); },
      onKirli: (k: boolean) => { kirli.current = { ...kirli.current, [s]: k }; son.current.props.onKirli(kirli.current.brief || kirli.current.mimari); },
      onPilotChanged: () => son.current.props.onPilotChanged(),
      onSaved: () => son.current.props.onSaved(),
    });
    return { brief: yap('brief'), mimari: yap('mimari') };
  });
  return kancalar;
}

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
  const kancalar = useKararliKancalar({ notify, onKirli, onPilotChanged, onSaved }, etkin);
  // Gizli örnek son `acilis`ını korur; altağacı yer değiştirmez.
  const sonAcilis = useRef<Partial<Record<Sekme, Acilis>>>({});
  if (hedef) sonAcilis.current[hedef.sekme] = { alt: hedef.alt, hikaye_sekmesi: hedef.hikaye_sekmesi, n };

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
              acilis={sonAcilis.current[s]} onMode={yok} {...kancalar[s]} />
          </div>
        );
      })}
    </div>
  );
}
