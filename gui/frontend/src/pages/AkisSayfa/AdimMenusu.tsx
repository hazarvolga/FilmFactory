import type { SayfaAdim, SayfaDurum } from '../../lib/akisSayfa';

interface Props {
  adimlar: SayfaAdim[];
  seciliId: string;
  onSec: (id: string) => void;
}

/** Menüde görünen durum yazısı. Yapıldı adımında görünür yazı yoktur (yalnız yeşil şerit). */
const GORUNUR: Record<SayfaDurum, { isaret: string; yazi: string } | null> = {
  yapildi: null,
  bekleniyor: { isaret: '●', yazi: 'sizden bekleniyor' },
  eskimis: { isaret: '▲', yazi: 'eskimiş' },
  sirada: { isaret: '⊘', yazi: 'sırada' },
};

const OKUNAN: Record<SayfaDurum, string> = {
  yapildi: 'yapıldı',
  bekleniyor: 'sizden bekleniyor',
  eskimis: 'eskimiş',
  sirada: 'sırada',
};

/** Üst adım menüsü: 8 adım yatay; durum alt şeritle, ayrıca yazıyla/erişilebilir adla söylenir. */
export function AdimMenusu({ adimlar, seciliId, onSec }: Props) {
  return (
    <nav className="akis-menu" aria-label="Akış adımları">
      {adimlar.map((a, i) => {
        const gorunur = GORUNUR[a.durum];
        const okunan = a.durum === 'sirada' && a.kilit === 'acik' ? 'sırada, kilit açık' : OKUNAN[a.durum];
        return (
          <button key={a.id} type="button" className={`akis-adim d-${a.durum}`}
            aria-current={a.id === seciliId ? 'step' : undefined}
            title={`${a.ad}: ${okunan}`} onClick={() => onSec(a.id)}>
            <span className="akis-adim-n" aria-hidden="true">{i + 1}</span>
            <span className="akis-adim-govde">
              <span className="akis-adim-ad">{a.ad}</span>
              {gorunur ? (
                <span className="akis-adim-durum">
                  <span className="akis-isaret" aria-hidden="true">{gorunur.isaret}</span>
                  {a.durum === 'sirada' && a.kilit === 'acik' ? 'kilit açık' : gorunur.yazi}
                </span>
              ) : (
                <span className="sr-only">, {okunan}</span>
              )}
            </span>
          </button>
        );
      })}
    </nav>
  );
}
