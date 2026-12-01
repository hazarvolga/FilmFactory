import type { Adim13 } from './adim13';
import type { AdimDurumu, Durum5 } from './durumTipleri';

interface Props {
  adim: Adim13;
  durum: AdimDurumu | undefined;
  secili: boolean;
  simdi: boolean;
  /** Roving tabindex: odak durağı bu öğe mi. */
  odak: boolean;
  onOdak: (id: string) => void;
  onSec: (id: string) => void;
}

/** Durum işareti (renge tek başına güvenilmez, spec §12). Onaylıda işaret ve görünür yazı yok (yeşil şerit). */
const ISARET: Record<Durum5, string | null> = { bos: '○', oneri: '◐', onayli: null, kilitli: '■', eskimis: '▲' };

const BILINMIYOR: AdimDurumu = { durum: 'bos', etiket: 'bilinmiyor', neden: null, izlenmiyor: false };

/** Kapı öğesi "K1"/"K2"; ipucu "Pilot durak 1/2" (+ eskime nedeni). */
function kapiKisa(a: Adim13): string {
  return a.id === 'kilit-2' ? 'K2' : 'K1';
}

/** Erişilebilir ad: "N Ad, durum[, neden][, sizden bekleniyor]". */
export function ogeAdi(a: Adim13, d: AdimDurumu, simdi: boolean): string {
  const bas = a.kapi ? `${kapiKisa(a)} ${a.ad}` : a.no !== null ? `${a.no} ${a.ad}` : a.ad;
  return [bas, d.etiket, d.neden, simdi ? 'sizden bekleniyor' : null].filter(Boolean).join(', ');
}

function ipucu(a: Adim13, d: AdimDurumu): string {
  const pilot = a.kapi ? `Pilot durak ${a.id === 'kilit-2' ? 2 : 1}` : null;
  return [pilot, d.neden].filter(Boolean).join(': ') || `${a.ad}: ${d.etiket}`;
}

/** Şeridin tek öğesi (adım ya da kapı). Yalnız seçim yapar. */
export function SeritOgesi({ adim, durum = BILINMIYOR, secili, simdi, odak, onOdak, onSec }: Props) {
  const isaret = ISARET[durum.durum];
  const sinif = `akis-serit13-oge s13-${durum.durum}${adim.kapi ? ' kapi' : ''}${simdi ? ' simdi' : ''}`;
  return (
    <button type="button" className={sinif} data-serit={adim.id} aria-current={secili ? 'step' : undefined}
      aria-label={ogeAdi(adim, durum, simdi)} title={ipucu(adim, durum)} tabIndex={odak ? 0 : -1}
      onFocus={() => onOdak(adim.id)} onClick={() => onSec(adim.id)}>
      <span className="akis-serit13-n" aria-hidden="true">{adim.kapi ? kapiKisa(adim) : adim.no ?? '·'}</span>
      {!adim.kapi && <span className="akis-serit13-ad" aria-hidden="true">{adim.ad}</span>}
      {isaret && (
        <span className="akis-serit13-durum" aria-hidden="true">
          <span className="akis-isaret">{isaret}</span>{adim.kapi ? '' : ` ${durum.etiket}`}
        </span>
      )}
    </button>
  );
}
