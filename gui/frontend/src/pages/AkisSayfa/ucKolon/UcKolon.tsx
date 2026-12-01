import { useId, type ReactNode } from 'react';
import { useKolonTercihi } from './useKolonTercihi';

export interface KolonDurumlari {
  yukleniyor: boolean;
  hata: string | null;
  /** Verilirse hata satırında "Yeniden dene" çıkar. */
  yenidenDene?: () => void;
}

interface Props {
  adimAd: string;
  sonrakiAd: string | null;
  sol: ReactNode;
  orta: ReactNode;
  sag: ReactNode;
  eylem: ReactNode;
  durumlar?: KolonDurumlari;
  /** Ortanın üstünde ince araç satırı (ör. plan seçici). */
  ust?: ReactNode;
}

interface YanProps {
  taraf: 'sol' | 'sag';
  baslik: string;
  kisa: string;
  acik: boolean;
  onDegis: () => void;
  children: ReactNode;
}

function DurumSatiri({ durumlar }: { durumlar?: KolonDurumlari }) {
  if (!durumlar) return null;
  if (durumlar.yukleniyor) return <p className="akis-uk-durum" role="status">Yan kolonlar yükleniyor…</p>;
  if (!durumlar.hata) return null;
  return (
    <p className="akis-uk-durum akis-uk-hata" role="alert">
      <span>Yan kolon verisi okunamadı: {durumlar.hata}</span>
      {durumlar.yenidenDene && (
        <button type="button" className="akis-dugme akis-dugme-kucuk" onClick={durumlar.yenidenDene}>Yeniden dene</button>
      )}
    </p>
  );
}

function durumGorunur(d?: KolonDurumlari): boolean {
  return Boolean(d && (d.yukleniyor || d.hata));
}

/** Yan kolon: başlık + daralt düğmesi; daraltılınca 32 px dikey ray, içerik `hidden`. */
function YanKolon({ taraf, baslik, kisa, acik, onDegis, children }: YanProps) {
  const id = useId();
  const icerikId = `${id}-icerik`;
  return (
    <aside className={`akis-uk-yan akis-uk-${taraf}${acik ? '' : ' kapali'}`} aria-label={baslik}>
      <div className="akis-uk-bas">
        <h3 className="akis-uk-baslik" title={baslik}>
          <span className="akis-uk-baslik-uzun">{baslik}</span>
          <span className="akis-uk-baslik-kisa" aria-hidden="true">{kisa}</span>
        </h3>
        <button type="button" className="akis-uk-daralt" aria-expanded={acik} aria-controls={icerikId} onClick={onDegis}>
          {acik ? 'Daralt' : 'Genişlet'}
        </button>
      </div>
      <div id={icerikId} className="akis-uk-icerik" hidden={!acik}>
        {children}
      </div>
    </aside>
  );
}

/**
 * Üç kolon kabuğu: sol "önceki adımdan gelen", orta bugünkü ekranın kendisi, sağ "sonraki adımın kullanacağı";
 * altta tek eylem satırı. Orta kolon kaydırma ve genişlik açısından gömülü ekrandan yalıtılır.
 */
export function UcKolon({ adimAd, sonrakiAd, sol, orta, sag, eylem, durumlar, ust }: Props) {
  const { solAcik, sagAcik, solDegis, sagDegis } = useKolonTercihi();
  const sagBaslik = sonrakiAd ? `Sonraki adım bunu kullanacak: ${sonrakiAd}` : 'Son adım';
  const sinif = `akis-uk${solAcik ? '' : ' sol-kapali'}${sagAcik ? '' : ' sag-kapali'}`;
  return (
    <div className="akis-uk-kabuk">
      {/* Yükleniyor/hata tek satırda: iki yan kolon için bir kez duyurulur, kolon daraltılsa da görünür. */}
      {(ust || durumGorunur(durumlar)) && (
        <div className="akis-uk-ust">{ust}<DurumSatiri durumlar={durumlar} /></div>
      )}
      <div className={sinif}>
        <YanKolon taraf="sol" baslik="Önceki adımdan gelen" kisa="Gelen" acik={solAcik} onDegis={solDegis}>{sol}</YanKolon>
        <section className="akis-uk-orta" aria-label={`${adimAd}: bu adımın işi`}>{orta}</section>
        <YanKolon taraf="sag" baslik={sagBaslik} kisa="Giden" acik={sagAcik} onDegis={sagDegis}>{sag}</YanKolon>
      </div>
      <div className="akis-uk-eylem">{eylem}</div>
    </div>
  );
}
