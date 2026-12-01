import { useEffect, useState } from 'react';
import type { AkisSayfa } from '../../lib/akisSayfa';
import { aracHedefi } from './adresHedefi';
import type { useSayfa13 } from './onUcAdim/useSayfa13';
import { useKilitEylemleri } from './useKilitEylemleri';
import { usePilotGezinme } from './usePilotGezinme';

interface Girdi {
  slug: string;
  veri: AkisSayfa | null;
  s13: ReturnType<typeof useSayfa13>;
  yenile: () => Promise<AkisSayfa | null>;
  uygula: (v: AkisSayfa) => void;
  goster: (v: AkisSayfa) => void;
  notify: (msg: string) => void;
  onSaved: () => void;
  onEylemBitti: () => void;
}

/**
 * Sayfanın kullanıcı eylemleri: hazırlık eylemleri ve yönlendirme (`useKilitEylemleri`), kullanıcı gezinmesi (`sec`),
 * pilot gezinmesi, gömülü aracın "…'e git" isteği ve "Yeniden dene". Davranış `index.tsx`'teki eski satırlarla aynıdır.
 */
export function useSayfaEylemleri({ slug, veri, s13, yenile, uygula, goster, notify, onSaved, onEylemBitti }: Girdi) {
  const { birlesik, a13, durumlar, setSecili, secVeYaz } = s13;
  const [tekrarDeniyor, setTekrarDeniyor] = useState(false);
  useEffect(() => { setTekrarDeniyor(false); }, [slug]);
  const eylem = useKilitEylemleri({ slug, veri, seciliId: s13.eylemId, yenile, uygula, goster, setSecili, secVeYaz, onSaved, onEylemBitti });
  const sec = (anahtar: string) => { eylem.setYonlendirme(null); secVeYaz(anahtar, false); };
  const pilotGit = usePilotGezinme({ birlesik, a13, durumlar, veri, notify, secVeYaz, yonlendirmeyiKapat: () => eylem.setYonlendirme(null) });

  const tekrarDene = async () => {
    setTekrarDeniyor(true);
    try { await yenile(); } finally { setTekrarDeniyor(false); }
  };
  /** Gömülü araç düğmeleri ("Brief'i doldurun", "Kadro ve mekânlar adımına geç"): kullanıcı gezinmesi gibi seçer. */
  const aracaGit = (sekme: 'brief' | 'mimari') => {
    const id = veri ? aracHedefi(sekme, birlesik, veri) : null;
    if (id === null) notify('Bu isteğin adımı akışta bulunamadı.');
    else sec(id);
  };
  return { eylem, sec, pilotGit, tekrarDeniyor, tekrarDene, aracaGit };
}
