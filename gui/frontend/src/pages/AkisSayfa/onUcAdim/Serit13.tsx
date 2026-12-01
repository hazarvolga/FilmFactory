import { useEffect, useRef, useState, type KeyboardEvent } from 'react';
import { FAZ_ADLARI, type Adim13, type Faz4 } from './adim13';
import type { AdimDurumu } from './durumTipleri';
import { SeritOgesi } from './SeritOgesi';
import { useDarEkran } from './useDarEkran';

interface Props {
  adimlar: ReadonlyArray<Adim13>;
  durumlar: Record<string, AdimDurumu>;
  seciliId: string;
  /** "Şimdi" (sizden bekleniyor) adımı; yoksa null. */
  simdiId: string | null;
  onSec: (id: string) => void;
}

type Parca = { tur: 'faz'; faz: Faz4; adimlar: Adim13[] } | { tur: 'kapi'; adim: Adim13 };

/** Ardışık aynı fazlı adımlar bir grup; kapılar gruplar arasında tek öğe. Sıra 13 adım listesinin sırasıdır. */
function parcalar(adimlar: ReadonlyArray<Adim13>): Parca[] {
  return adimlar.reduce<Parca[]>((acc, a) => {
    if (a.kapi || a.faz === null) return [...acc, { tur: 'kapi', adim: a }];
    const son = acc[acc.length - 1];
    if (son?.tur === 'faz' && son.faz === a.faz) return [...acc.slice(0, -1), { ...son, adimlar: [...son.adimlar, a] }];
    return [...acc, { tur: 'faz', faz: a.faz, adimlar: [a] }];
  }, []);
}

const BITTI = new Set(['onayli', 'kilitli']);

/** Roving tabindex: ←/→ öğeler arası (faz başlıkları ve kapılar dahil), Home/End uçlara. */
function tusla(e: KeyboardEvent<HTMLElement>, kok: HTMLElement | null) {
  const dugmeler = Array.from(kok?.querySelectorAll<HTMLButtonElement>('button[data-serit]') ?? []);
  const i = dugmeler.indexOf(document.activeElement as HTMLButtonElement);
  if (i < 0) return;
  const hedef = { ArrowRight: Math.min(i + 1, dugmeler.length - 1), ArrowLeft: Math.max(i - 1, 0), Home: 0, End: dugmeler.length - 1 }[e.key];
  if (hedef === undefined) return;
  e.preventDefault();
  dugmeler[hedef]?.focus();
}

interface KapaliProps { ad: string; biten: number; toplam: number; id: string; odak: boolean; onOdak: (id: string) => void; onAc: () => void }

/** Daraltılmış faz: "Geliştirme ✓ 2/2" tek düğme (`aria-expanded="false"`), tıklanınca açılır. */
function KapaliFaz({ ad, biten, toplam, id, odak, onOdak, onAc }: KapaliProps) {
  return (
    <div className="akis-serit13-faz kapali" role="group" aria-label={ad}>
      <button type="button" className="akis-serit13-fazdugme" data-serit={id} aria-expanded={false}
        tabIndex={odak ? 0 : -1} onFocus={() => onOdak(id)} onClick={onAc}>
        {ad} {biten === toplam ? '✓ ' : ''}{biten}/{toplam}
      </button>
    </div>
  );
}

/**
 * 13 adım + 2 kapı, 4 faz başlıklı tek satır şerit (spec §12). Bütün adımları onaylı/kilitli ve seçili adımı içermeyen
 * faz (dar ekranda seçili olmayan her faz) tek düğmeye daralır; tıklanınca oturum içinde açılır. Yalnız seçim yapar.
 */
export function Serit13({ adimlar, durumlar, seciliId, simdiId, onSec }: Props) {
  const kok = useRef<HTMLElement>(null);
  const [acilan, setAcilan] = useState<ReadonlyArray<Faz4>>([]);
  const [odakId, setOdakId] = useState<string | null>(null);
  const dar = useDarEkran(640);
  const durak = odakId && kok.current?.querySelector(`[data-serit="${odakId}"]`) ? odakId : seciliId;
  // Açılan fazın ilk öğesi: faz düğmesi kaybolunca odak body'ye düşmesin.
  const [odaklanacak, setOdaklanacak] = useState<string | null>(null);
  useEffect(() => {
    if (!odaklanacak) return;
    kok.current?.querySelector<HTMLButtonElement>(`[data-serit="${odaklanacak}"]`)?.focus();
    setOdaklanacak(null);
  }, [odaklanacak]);
  const ac = (p: Extract<Parca, { tur: 'faz' }>) => {
    setAcilan([...acilan, p.faz]);
    setOdaklanacak(p.adimlar[0]?.id ?? null);
  };

  useEffect(() => {
    const s = kok.current?.querySelector<HTMLElement>('button[aria-current="step"]');
    if (s && typeof s.scrollIntoView === 'function') s.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  }, [seciliId]);

  const kapali = (p: Extract<Parca, { tur: 'faz' }>) => {
    if (acilan.includes(p.faz) || p.adimlar.some((a) => a.id === seciliId)) return false;
    return dar || p.adimlar.every((a) => BITTI.has(durumlar[a.id]?.durum ?? 'bos'));
  };

  return (
    <nav className="akis-serit13" aria-label="Üretim adımları" ref={kok} onKeyDown={(e) => tusla(e, kok.current)}>
      {parcalar(adimlar).map((p) => {
        if (p.tur === 'kapi') {
          return <SeritOgesi key={p.adim.id} adim={p.adim} durum={durumlar[p.adim.id]} secili={p.adim.id === seciliId}
            simdi={p.adim.id === simdiId} odak={durak === p.adim.id} onOdak={setOdakId} onSec={onSec} />;
        }
        const ad = FAZ_ADLARI[p.faz];
        if (kapali(p)) {
          const id = `faz:${p.faz}`;
          return <KapaliFaz key={p.faz} ad={ad} biten={p.adimlar.filter((a) => BITTI.has(durumlar[a.id]?.durum ?? 'bos')).length}
            toplam={p.adimlar.length} id={id} odak={durak === id} onOdak={setOdakId} onAc={() => ac(p)} />;
        }
        return (
          <div key={p.faz} className="akis-serit13-faz" role="group" aria-label={ad}>
            <span className="akis-serit13-fazad" aria-hidden="true">{ad}</span>
            <div className="akis-serit13-adimlar">
              {p.adimlar.map((a) => (
                <SeritOgesi key={a.id} adim={a} durum={durumlar[a.id]} secili={a.id === seciliId} simdi={a.id === simdiId}
                  odak={durak === a.id} onOdak={setOdakId} onSec={onSec} />
              ))}
            </div>
          </div>
        );
      })}
    </nav>
  );
}
