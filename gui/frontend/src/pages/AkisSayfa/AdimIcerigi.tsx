import { useEffect, useRef, useState } from 'react';
import { BriefView } from '../../components/BriefView';
import type { LookSekme } from '../../components/LookSekmeleri';
import type { SayfaAdim } from '../../lib/akisSayfa';
import { useDevamKaydi } from './devamKaydi';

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
  /** null: üretim adımı seçili; bağlanmış örnekler gizli + inert bağlı kalır (yarım form korunur). */
  adim: SayfaAdim | null;
  notify: (msg: string) => void;
  refreshTick: number;
  onKirli: (kirli: boolean) => void;
  /** Yalnız görünen (etkin) örneğin kaydedilmemiş değişikliği; onay kutusu buna göre kilitlenir. */
  onEtkinKirli?: (kirli: boolean) => void;
  /** Gömülü aracın "Brief'e / Görsel dünyaya git" isteği; akış ilgili adımı seçer. */
  onAracaGit?: (sekme: Sekme) => void;
  /** Senaryo & Look üst şeridinden seçilen Look alt sekmesi (varsa ContinuityForm iç sekme satırını gizler). */
  lookSekme?: LookSekme | null;
  onPilotChanged: () => void;
  onSaved: () => void;
}

type Sekme = Hedef['sekme'];
type Acilis = { alt: string; hikaye_sekmesi?: string; look_sekme?: LookSekme; n: number };
const SEKMELER: Sekme[] = ['brief', 'mimari'];
interface Kancalar {
  notify: (m: string) => void; onKirli: (k: boolean) => void; onEtkinKirli?: (k: boolean) => void;
  onAracaGit?: (s: Sekme) => void; onPilotChanged: () => void; onSaved: () => void;
}

/** Her örneğe kimliği hiç değişmeyen geri çağrılar verir (BriefView `notify` değişince yeniden yükler). */
function useKararliKancalar(props: Kancalar, etkin: Sekme | null) {
  const son = useRef({ props, etkin });
  son.current = { props, etkin };
  const kirli = useRef<Record<Sekme, boolean>>({ brief: false, mimari: false });
  const kaydedici = useRef<Record<Sekme, (() => Promise<boolean>) | null>>({ brief: null, mimari: null });
  const [kancalar] = useState(() => {
    const yap = (s: Sekme) => ({
      onKaydedici: (f: (() => Promise<boolean>) | null) => { kaydedici.current = { ...kaydedici.current, [s]: f }; },
      notify: (m: string) => { if (son.current.etkin === s) son.current.props.notify(m); },
      onKirli: (k: boolean) => {
        kirli.current = { ...kirli.current, [s]: k };
        son.current.props.onKirli(kirli.current.brief || kirli.current.mimari);
        if (son.current.etkin === s) son.current.props.onEtkinKirli?.(k);
      },
      onMode: (m: Sekme) => son.current.props.onAracaGit?.(m),
      onPilotChanged: () => son.current.props.onPilotChanged(),
      onSaved: () => son.current.props.onSaved(),
    });
    return { brief: yap('brief'), mimari: yap('mimari') };
  });
  // Yalnız görünen örneğin kaydedicisi çalışır: gizli kalan (başka adımdaki) yarım form Devam'la yazılmaz.
  const devamOncesi = useState(() => () => {
    const e = son.current.etkin;
    return e ? kaydedici.current[e] : null;
  })[0];
  return { kancalar, kirli, devamOncesi };
}

/**
 * Adımın gerçek aracı. Brief ve mimari örnekleri ilk ihtiyaçta bağlanır, sonra bağlı kalır
 * (adımlar arası geçişte yazılan metin korunur); etkin olmayan örnek `hidden` + `inert` taşır.
 */
export function AdimIcerigi({ slug, adim, lookSekme = null, notify, refreshTick, onKirli, onEtkinKirli, onAracaGit, onPilotChanged, onSaved }: Props) {
  const hedef = adim ? hedefCozumle(adim.hedef) : null;
  const [baglanan, setBaglanan] = useState<Sekme[]>(hedef ? [hedef.sekme] : []);
  const [n, setN] = useState(1);
  const sonAdim = useRef(adim?.id ?? null);
  // Seçili hazırlık adımı değişince n artar (render sırasında türetilir; efekt gecikmesi yok).
  // Üretim adımına gidip aynı adıma dönmek açılışı yinelemez (null kimlik izlenmez).
  if (adim && sonAdim.current !== adim.id) { sonAdim.current = adim.id; setN(n + 1); }
  if (hedef && !baglanan.includes(hedef.sekme)) setBaglanan([...baglanan, hedef.sekme]);

  const etkin = hedef?.sekme ?? null;
  const { kancalar, kirli, devamOncesi } = useKararliKancalar({ notify, onKirli, onEtkinKirli, onAracaGit, onPilotChanged, onSaved }, etkin);
  const devamKaydi = useDevamKaydi();
  useEffect(() => {
    if (!devamKaydi) return undefined;
    devamKaydi.current = devamOncesi;
    return () => { if (devamKaydi.current === devamOncesi) devamKaydi.current = null; };
  }, [devamKaydi, devamOncesi]);
  // Etkin örnek değişince onun kirliliği bildirilir (gizli kalan kirli form onayı kilitlemez).
  useEffect(() => { onEtkinKirli?.(etkin ? kirli.current[etkin] : false); }, [etkin]); // eslint-disable-line react-hooks/exhaustive-deps
  // Gizli örnek son `acilis`ını korur; altağacı yer değiştirmez.
  const sonAcilis = useRef<Partial<Record<Sekme, Acilis>>>({});
  if (hedef) sonAcilis.current[hedef.sekme] = { alt: hedef.alt, hikaye_sekmesi: hedef.hikaye_sekmesi, look_sekme: lookSekme ?? undefined, n };

  return (
    <div className="akis-adim-icerigi" hidden={!adim}>
      {adim && !hedef && (
        <p className="akis-not" role="status">Bu adımın aracı bulunamadı.</p>
      )}
      {SEKMELER.filter((s) => baglanan.includes(s)).map((s) => {
        const aktif = s === etkin;
        return (
          <div key={s} data-ornek={s} hidden={!aktif} inert={!aktif}>
            <BriefView slug={slug} mode={s} refreshTick={refreshTick} gomulu
              acilis={sonAcilis.current[s]} {...kancalar[s]} />
          </div>
        );
      })}
    </div>
  );
}
