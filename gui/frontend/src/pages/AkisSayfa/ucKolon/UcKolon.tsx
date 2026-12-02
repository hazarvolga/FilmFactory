import { useId, type ReactNode } from 'react';
import type { KolonIcerigi } from './kolonTipleri';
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
  solVeri?: KolonIcerigi;
  sagVeri?: KolonIcerigi;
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
  veri?: KolonIcerigi;
  konu: string;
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

/** Şeritteki her başlık kendi ayrıntısını açar. */
function YanKolon({ taraf, baslik, konu, veri, acik, onDegis, children }: YanProps) {
  const satirlar = veri?.satirlar ?? [];
  const ozet = satirlar.slice(0, 3).map(s => {
    if (s.ozet) return s.ozet;
    if (!s.deger) return s.etiket;
    return s.deger.startsWith(s.etiket) ? s.deger : s.etiket + ' ' + s.deger;
  });
  if (satirlar.length > 3) ozet.push('+' + (satirlar.length - 3));
  const metin = ozet.join(' · ') || veri?.bos;
  const id = useId();
  const icerikId = `${id}-icerik`;
  return (
    <aside className={`akis-uk-yan akis-uk-${taraf}${acik ? '' : ' kapali'}`} aria-label={baslik}>
      <h3 className="akis-uk-baslik">
        <button type="button" className="akis-uk-daralt" aria-expanded={acik} aria-controls={icerikId} onClick={onDegis}>
          <span className="akis-uk-ozet" title={[konu, metin].filter(Boolean).join(' · ')}>
            <strong>{konu}</strong>{metin && <> · {metin}</>}
          </span>
        </button>
      </h3>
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
export function UcKolon({ adimAd, sonrakiAd, sol, solVeri, orta, sag, sagVeri, eylem, durumlar, ust }: Props) {
  const { solAcik, sagAcik, solDegis, sagDegis } = useKolonTercihi();
  const sagBaslik = sonrakiAd ? `Sonraki adım bunu kullanacak: ${sonrakiAd}` : 'Son adım';
  return (
    <div className="akis-uk-kabuk">
      {/* Yükleniyor/hata tek satırda: iki yan kolon için bir kez duyurulur, kolon daraltılsa da görünür. */}
      {(ust || durumGorunur(durumlar)) && (
        <div className="akis-uk-ust">{ust}<DurumSatiri durumlar={durumlar} /></div>
      )}
      <div className="akis-uk">
        <YanKolon taraf="sol" baslik="Önceki adımdan gelen" konu={solVeri?.baslik ?? 'Önceki adımdan gelen'} veri={solVeri} acik={solAcik} onDegis={solDegis}>{sol}</YanKolon>
        <YanKolon taraf="sag" baslik={sagBaslik} konu={sonrakiAd ? sonrakiAd + ' için' : 'Son adım'} veri={sagVeri} acik={sagAcik} onDegis={sagDegis}>{sag}</YanKolon>
      </div>
      <section className="akis-uk-orta" aria-label={`${adimAd}: bu adımın işi`}>{orta}</section>
      <div className="akis-uk-eylem">{eylem}</div>
    </div>
  );
}
