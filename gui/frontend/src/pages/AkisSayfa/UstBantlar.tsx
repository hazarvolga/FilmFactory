import { AkisHataSiniri } from './AkisHataSiniri';
import type { AkisSayfaProps } from './akisSayfaProps';
import { BaslikSatiri } from './BaslikSatiri';
import { OmurgaPaneli } from './OmurgaPaneli';
import type { Hedefler13 } from './onUcAdim/hedefler13';
import { Serit13 } from './onUcAdim/Serit13';
import type { useSayfa13 } from './onUcAdim/useSayfa13';
import type { CozulmusSecim } from './useAdimSecimi';
import type { PilotGit } from './usePilotGezinme';
import { filmBicimi, filmBolge, filmGpu, UstCubuk } from './UstCubuk';

type UstProps = Pick<AkisSayfaProps, 'slug' | 'projectState' | 'onDurumYenile' | 'durumYenileniyor' | 'onFinderAc' | 'pilotGoster' | 'onPilotGosterDegis' | 'pilot'>;

interface Props extends UstProps {
  onKilitAc: (neden: string) => Promise<void>;
  onYenile: () => void;
  s13: ReturnType<typeof useSayfa13>;
  secim: CozulmusSecim;
  hedefler: Hedefler13;
  simdiMi: boolean;
  sec: (anahtar: string) => void;
  pilotGit: PilotGit;
}

/** Şerit durumlarının metin özeti: aynı durumda aynı metin, omurga paneli gereksiz yere yeniden okumaz. */
function durumAnahtari(durumlar: Record<string, { durum?: string } | undefined>): string {
  return Object.keys(durumlar).sort().map((k) => `${k}:${durumlar[k]?.durum ?? ''}`).join('|');
}

/** Render-prop hata sınırının içinde çağrılır: çubuğun üretimi de sınırın kapsamındadır. */
function PilotAlani({ uret, onNavigate }: { uret: NonNullable<AkisSayfaProps['pilot']>; onNavigate: PilotGit }) {
  return <>{uret(onNavigate)}</>;
}

/** Sayfanın üst bantları: üst çubuk, 13 adımlık şerit, (açıksa) otomatik pilot çubuğu ve başlık satırı. Yalnız çizer. */
export function UstBantlar(p: Props) {
  const { s13, secim, projectState: ps } = p;
  return (
    <>
      <UstCubuk simdiAd={p.hedefler.simdi?.ad ?? null} baslik={ps?.title || p.slug}
        bicim={filmBicimi(ps)} bolge={filmBolge(ps)} gpu={filmGpu(ps)}
        onDurumYenile={p.onDurumYenile} durumYenileniyor={p.durumYenileniyor} onFinderAc={p.onFinderAc}
        pilotGoster={p.pilotGoster} onPilotGosterDegis={p.onPilotGosterDegis} />
      <Serit13 adimlar={s13.a13} durumlar={s13.durumlar} seciliId={secim.adim.id} simdiId={s13.simdiId} onSec={(id) => p.sec(s13.adimAnahtariOf(id))} />
      <AkisHataSiniri baslik="Adım denetimi">
        <OmurgaPaneli slug={p.slug} tetik={durumAnahtari(s13.durumlar)} onGit={(id) => p.sec(s13.adimAnahtariOf(id))} onDegisti={p.onYenile} />
      </AkisHataSiniri>
      {p.pilotGoster && p.pilot && (
        <div className="akis-pilot">
          <AkisHataSiniri baslik="Otomatik pilot çubuğu"><PilotAlani uret={p.pilot} onNavigate={p.pilotGit} /></AkisHataSiniri>
        </div>
      )}
      <BaslikSatiri secim={secim} durum={s13.durumlar[secim.adim.id] ?? null} simdiMi={p.simdiMi}
        simdi={p.hedefler.simdi} onKilitAc={p.onKilitAc} onYenile={p.onYenile}
        sekansKaynak={s13.birlesik.find((b) => b.id === 'senaryo')?.hazirlik ?? null}
        muzikModu={s13.ud?.muzik_modu ?? null}
        lookProfil={s13.ud?.look_dna?.profil ?? null} />
    </>
  );
}
