import { AkisHataSiniri } from '../AkisHataSiniri';
import type { UretimDuzeni } from '../ucKolon/useUretimDuzeni';
import { PlanCekmecesi } from './PlanCekmecesi';

interface Props {
  slug: string;
  duzen: UretimDuzeni;
  refreshTick: number;
  sec: (id: string) => void;
  cekimdeSec: (planlar: string[]) => void;
  notify: (m: string) => void;
  onJobStarted?: (id: string) => void;
}

/**
 * Sayfanın plan çekmecesi: yerel modal <dialog> üst katmanda açılır, sayfanın geri kalanını tarayıcı kilitler
 * (elle `inert` yok). Sayfa düzeyi hata sınırının uyarısında da "Kapat" vardır.
 */
export function SayfaCekmecesi({ slug, duzen, refreshTick, sec, cekimdeSec, notify, onJobStarted }: Props) {
  const { cekmece } = duzen;
  if (cekmece.planId === null) return null;
  return (
    <AkisHataSiniri baslik="Plan çekmecesi" sifirla={cekmece.planId} eylem={{ metin: 'Kapat', onClick: cekmece.kapat }}>
      <PlanCekmecesi slug={slug} planId={cekmece.planId} planlar={cekmece.planlar} refreshTick={refreshTick + duzen.ekTick}
        onTazele={duzen.tazele} onKapat={cekmece.kapat} onGezin={(yon) => cekmece.sonraki(cekmece.planlar, yon)}
        onAdim={(id) => { cekmece.kapat(); sec(id); }}
        onCekimdeSec={(id) => { cekmece.kapat(); cekimdeSec([id]); }}
        notify={notify} onJobStarted={onJobStarted} />
    </AkisHataSiniri>
  );
}
