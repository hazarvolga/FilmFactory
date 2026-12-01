import { useEffect, useRef, useState, type KeyboardEvent } from 'react';
import type { SayfaDurum } from '../../lib/akisSayfa';
import type { BirlesikAdim, Faz, UretimDurum } from './adimModeli';

interface Props {
  adimlar: BirlesikAdim[];
  seciliId: string;
  onSec: (id: string) => void;
}

interface Gorunum { sinif: string; okunan: string; isaret: string | null; yazi: string | null; }

/** Menüde görünen durum yazısı. Yapıldı/tamam adımında görünür yazı yoktur (yalnız yeşil şerit). */
const HAZIRLIK_GORUNUR: Record<SayfaDurum, { isaret: string; yazi: string } | null> = {
  yapildi: null,
  bekleniyor: { isaret: '●', yazi: 'sizden bekleniyor' },
  eskimis: { isaret: '▲', yazi: 'eskimiş' },
  sirada: { isaret: '⊘', yazi: 'sırada' },
};

const HAZIRLIK_OKUNAN: Record<SayfaDurum, string> = {
  yapildi: 'yapıldı',
  bekleniyor: 'sizden bekleniyor',
  eskimis: 'eskimiş',
  sirada: 'sırada',
};

const URETIM_GORUNUM: Record<UretimDurum, { okunan: string; isaret: string; yazi: string } | { okunan: string; isaret: null; yazi: null }> = {
  tamam: { okunan: 'tamam', isaret: null, yazi: null },
  siradaki: { okunan: 'sıradaki', isaret: '▶', yazi: 'sıradaki' },
  bekliyor: { okunan: 'bekliyor', isaret: '○', yazi: 'bekliyor' },
  atlandi: { okunan: 'atlandı', isaret: '–', yazi: 'atlandı' },
  bilinmiyor: { okunan: 'durum bilinmiyor', isaret: null, yazi: null },
};

function gorunumu(a: BirlesikAdim): Gorunum {
  if (a.uretim) {
    const g = URETIM_GORUNUM[a.uretim.durum];
    return { sinif: `u-${a.uretim.durum}`, ...g };
  }
  const durum = a.hazirlik?.durum ?? 'sirada';
  const kilitAcik = durum === 'sirada' && a.hazirlik?.kilit === 'acik';
  const g = HAZIRLIK_GORUNUR[durum];
  return {
    sinif: `d-${durum}`,
    okunan: kilitAcik ? 'sırada, kilit açık' : HAZIRLIK_OKUNAN[durum],
    isaret: g?.isaret ?? null,
    yazi: g ? (kilitAcik ? 'kilit açık' : g.yazi) : null,
  };
}

const GRUPLAR: ReadonlyArray<{ faz: Faz; ad: string }> = [
  { faz: 'hazirlik', ad: 'Hazırlık' },
  { faz: 'uretim', ad: 'Üretim' },
];

/** Üst adım menüsü: iki fazlı (Hazırlık, Üretim); durum alt şeritle, ayrıca yazıyla/erişilebilir adla söylenir. */
export function AdimMenusu({ adimlar, seciliId, onSec }: Props) {
  const kok = useRef<HTMLElement>(null);
  const [odakId, setOdakId] = useState<string | null>(null);
  const durakId = adimlar.some((a) => a.id === odakId) ? odakId : seciliId;
  const durak = adimlar.some((a) => a.id === durakId) ? durakId : adimlar[0]?.id;

  // Seçili adım (pilot ya da ileri/geri ile değişse de) menüde görünür kalsın; jsdom'da scrollIntoView olmayabilir.
  useEffect(() => {
    const secili = kok.current?.querySelector<HTMLElement>('button.akis-adim[aria-current="step"]');
    if (secili && typeof secili.scrollIntoView === 'function') secili.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  }, [seciliId]);

  const tusa = (e: KeyboardEvent<HTMLElement>) => {
    const dugmeler = Array.from(kok.current?.querySelectorAll<HTMLButtonElement>('button.akis-adim') ?? []);
    const i = dugmeler.indexOf(document.activeElement as HTMLButtonElement);
    if (i < 0) return;
    const hedef = { ArrowRight: Math.min(i + 1, dugmeler.length - 1), ArrowLeft: Math.max(i - 1, 0), Home: 0, End: dugmeler.length - 1 }[e.key];
    if (hedef === undefined) return;
    e.preventDefault();
    dugmeler[hedef]?.focus();
  };

  return (
    <nav className="akis-menu" aria-label="Akış adımları" ref={kok} onKeyDown={tusa}>
      {GRUPLAR.map(({ faz, ad }) => {
        const grup = adimlar.filter((a) => a.faz === faz);
        if (grup.length === 0) return null;
        return (
          <div key={faz} className={`akis-grup akis-grup-${faz}`} role="group" aria-label={ad}>
            <span className="akis-grup-ad">{ad}</span>
            <div className="akis-grup-adimlar">
              {grup.map((a) => {
                const g = gorunumu(a);
                return (
                  <button key={a.id} type="button" className={`akis-adim ${g.sinif}`}
                    aria-current={a.id === seciliId ? 'step' : undefined}
                    tabIndex={a.id === durak ? 0 : -1} onFocus={() => setOdakId(a.id)}
                    title={`${a.ad}: ${g.okunan}`} onClick={() => onSec(a.id)}>
                    <span className="akis-adim-n" aria-hidden="true">{a.sira}</span>
                    <span className="akis-adim-govde">
                      <span className="akis-adim-ad">{a.ad}</span>
                      {g.yazi ? (
                        <span className="akis-adim-durum">
                          <span className="akis-isaret" aria-hidden="true">{g.isaret}</span>
                          {g.yazi}
                        </span>
                      ) : (
                        <span className="sr-only">, {g.okunan}</span>
                      )}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>
        );
      })}
    </nav>
  );
}
