import type { AdimDurumu } from '../onUcAdim/durumTipleri';
import type { KolonSatiri } from './kolonTipleri';

const BOLUM = 'Bu adımın durumu';

/** Neden "KİLİT n eskidi" ise o kapının adresi ("Git" ile kapıya). */
function kapiAdresi(neden: string | null): string | undefined {
  const m = /^KİLİT ([12]) eskidi/.exec(neden ?? '');
  return m ? `kilit-${m[1]}` : undefined;
}

/**
 * Sol kolonun durum satırı: eskimişse nedeni (silinmez, gezinme engellenmez), kendi eskimişliği izlenmeyen adımda bunu
 * dürüstçe söyleyen bilgi satırı (R6); diğerlerinde satır yok.
 */
export function durumSatiri(d: AdimDurumu | null): KolonSatiri | null {
  if (!d) return null;
  if (d.durum === 'eskimis') {
    const kapi = kapiAdresi(d.neden);
    const etiket = kapi ? `Eskimiş · ${kapi === 'kilit-2' ? 'KİLİT 2' : 'KİLİT 1'}` : 'Eskimiş';
    return { id: 'durum:eskimis', etiket, deger: d.neden ?? 'bir üst adım sonradan değişti', durum: 'uyari', adimId: kapi, bolum: BOLUM };
  }
  if (d.izlenmiyor) {
    return { id: 'durum:izlenmiyor', etiket: 'Eskimişlik', deger: 'izlenmiyor (bu adımın kendi sinyali yok)', durum: 'bilgi', bolum: BOLUM };
  }
  return null;
}
