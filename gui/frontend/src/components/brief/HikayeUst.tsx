import { useState } from 'react';
import { hikayeBaglamSatiri, temelBayatMi } from '../../lib/hikayeAdim';
import type { Story } from '../../lib/story';

interface Props {
  story: Story | null;
  briefMd: string;
  projeEnBoy: string;
  /** "Gözden geçir": bayat zinciri incelemeye aç. */
  onGozdenGecir?: () => void;
}

/** Hikâye Zinciri sekmesinin üstü: Temel Bilgiler bağlamı, eylemli bayat uyarısı, tıklanabilir tek adım şeridi. */
export function HikayeUst({ story, briefMd, projeEnBoy, onGozdenGecir }: Props) {
  const [yoksay, setYoksay] = useState(false);
  const baglam = hikayeBaglamSatiri(briefMd, projeEnBoy);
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
    </div>
  );
}
