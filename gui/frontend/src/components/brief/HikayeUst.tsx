import { useState } from 'react';
import { hikayeAdimlari, hikayeBaglamSatiri, temelBayatMi } from '../../lib/hikayeAdim';
import { durumClass, type Story } from '../../lib/story';

interface Props {
  story: Story | null;
  briefMd: string;
  projeEnBoy: string;
  anlatimVar: boolean;
  /** Adım şeridinden bir adıma git (anlatim, plan, sinopsis, sahneler, senaryo, baglanti). */
  onAdim?: (id: string) => void;
  /** "Gözden geçir": bayat zinciri incelemeye aç. */
  onGozdenGecir?: () => void;
}

/** Hikâye Zinciri sekmesinin üstü: Temel Bilgiler bağlamı, eylemli bayat uyarısı, tıklanabilir tek adım şeridi. */
export function HikayeUst({ story, briefMd, projeEnBoy, anlatimVar, onAdim, onGozdenGecir }: Props) {
  const [yoksay, setYoksay] = useState(false);
  const baglam = hikayeBaglamSatiri(briefMd, projeEnBoy);
  const adimlar = hikayeAdimlari(story, anlatimVar);
  return (
    <div className="hikaye-ust">
      {baglam && <p className="hint hikaye-baglam" data-testid="hikaye-baglam">{baglam}</p>}
      {temelBayatMi(story) && !yoksay && (
        <div className="banner-warn" role="status" data-testid="temel-bayat">
          <span>Temel bilgiler değişti, hikâye eski bilgilerle yazıldı.</span>
          <button type="button" className="btn btn-sm" onClick={() => onGozdenGecir?.()}>Gözden geçir</button>
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => setYoksay(true)}>Şimdilik yoksay</button>
        </div>
      )}
      <ol className="hikaye-adimlar" aria-label="Hikâye zinciri adımları">
        {adimlar.map((a, i) => (
          <li key={a.id} className={`hikaye-adim ${a.durum === 'bos' ? '' : durumClass(a.durum)}`} data-testid={`adim-${a.id}`}>
            <button type="button" className="hikaye-adim-btn" onClick={() => onAdim?.(a.id)}>
              <span className="hikaye-adim-no">{i + 1}</span>
              <span className="hikaye-adim-ad">{a.ad}</span>
              <span className="hint hikaye-adim-not">{a.not}</span>
            </button>
          </li>
        ))}
      </ol>
    </div>
  );
}
