import { useState, type Ref } from 'react';
import type { LookSekme } from '../../../components/LookSekmeleri';
import { YanPanelHedefi } from '../../../components/yanPanelHedefi';
import { onayGerekli, type SayfaAdim } from '../../../lib/akisSayfa';
import type { UretimDurum } from '../../../lib/uretimDurum';
import { AdimIcerigi } from '../AdimIcerigi';
import { AkisHataSiniri } from '../AkisHataSiniri';
import { KilitKapat } from '../KilitKapat';
import { KilitKapisi } from '../kilit/KilitKapisi';
import { OnayKutusu } from '../OnayKutusu';
import type { Adim13 } from './adim13';
import { BOLGE_ALTI, MUZIK_ALTI, SEKANS_ALTI } from './adres13';
import { SekanslarGorunumu } from '../SekanslarGorunumu';
import { AltSekmeler, type AltSekmeItem } from './AltSekmeler';
import type { AdimDurumu } from './durumTipleri';
import { MuzikModuAnahtari } from './MuzikModuAnahtari';

export interface HazirlikOrtaProps {
  slug: string;
  /** null: üretim adımı seçili; gömülü örnekler gizli bağlı kalır. */
  adim13: Adim13 | null;
  alt: string | null;
  /** Orta kolondaki aracın hazırlık adımı (bölge sekmesinde `kapilar`). */
  adim: SayfaAdim | null;
  /** Senaryo & Look üst şeridinden seçilen Look sekmesi. */
  lookSekme?: LookSekme | null;
  /** Senaryo & Look tek onay kapısının kapsadığı sunucu onay adımları (Ton ve stil + Senaryo). */
  onayAdimlari?: ReadonlyArray<SayfaAdim>;
  /** Alt sekme satırının sağında gösterilen ek eylem (örn. Tüm Look'u Öner). */
  sekmeEkSag?: import('react').ReactNode;
  altlar: ReadonlyArray<AltSekmeItem>;
  onAltSec: (alt: string) => void;
  durum: AdimDurumu | null;
  ud: UretimDurum | null;
  udHata: string | null;
  onUdYenile: () => void;
  simdi: SayfaAdim | null;
  onKilitKapat: () => Promise<void>;
  notify: (msg: string) => void;
  refreshTick: number;
  onKirli: (kirli: boolean) => void;
  onPilotChanged: () => void;
  onSaved: () => void;
  onOnaylandi: () => void;
  onYenile: () => void;
  onAracaGit: (sekme: 'brief' | 'mimari') => void;
  notRef: Ref<HTMLTextAreaElement>;
  /** Proje durumunu (`gui_stages`) salt okunur yeniden okur: kilit yazımı Storyboard durumunu ve `besteci` yönünü değiştirir. */
  onDurumOku?: () => void;
}

type SeritProps = Pick<HazirlikOrtaProps, 'onKilitKapat' | 'onYenile'> & { adim: SayfaAdim; kapida: boolean; kilitSekmede?: boolean };

const KAPI_KAPAMA = 'Kapılar adımının sırasını geri kapat';

function DurumSeridi({ adim, onKilitKapat, onYenile, kapida, kilitSekmede }: SeritProps) {
  const kapat = <KilitKapat key={`k-${adim.id}`} adim={adim} onKapat={onKilitKapat} onYenile={onYenile} etiket={kapida ? KAPI_KAPAMA : undefined} />;
  // "Bu adım sırada bekliyor" bilgisi ve "Kilidi aç" başlık satırındadır (BaslikKilit); burada yalnız açık kilidin geri kapatılması kalır.
  // Çok altlı adımlarda düğme üst sekme satırının sağına taşınır (`kilitSekmede`).
  if (adim.durum === 'sirada') return !kilitSekmede && adim.kilit === 'acik' && !adim.sert_kapi ? <div className="akis-serit s-sirada">{kapat}</div> : null;
  if (adim.durum === 'eskimis') {
    return <div className="akis-serit s-eskimis"><p><b>Eskimiş:</b> bu adımın çıktısı, sonradan değişen bir üst adıma dayanıyor. Gözden geçirin.</p>{kapat}</div>;
  }
  // "Yapıldı" başlık satırında yazar ("Yapıldı · adım N/13"); burada ayrıca şerit çizilmez.
  return null;
}

/**
 * Hazırlık ve kapı adımlarının orta kolonu: alt sekmeler, Senaryo'da müzik sırası sekmesi, kilit kapısı, durum şeridi, özet, onay
 * kutusu ve gömülü araç. Bölümlerin yeri sabittir: gizli bağlı BriefView örnekleri adım ya da alt sekme değişince
 * yeniden bağlanmaz (`AdimIcerigi` hep aynı konumda, `key`siz).
 */
export function HazirlikOrta(p: HazirlikOrtaProps) {
  const [etkinKirli, setEtkinKirli] = useState(false);
  const [yanHedef, setYanHedef] = useState<HTMLElement | null>(null);
  const { adim, adim13 } = p;
  const bolge = p.alt === BOLGE_ALTI;
  const kapi = adim13?.kapi ? (adim13.id === 'kilit-2' ? 2 : 1) : null;
  const panelId = adim13 ? `akis-orta-${adim13.id}` : undefined;
  // Look sekmeleri: yönetmen kararı (özet + onay kutusu) sekmelerin sağında dar, yapışkan tek sütun. Gömülü araç aynı yerde kalır.
  const yanOnay = Boolean(p.lookSekme && adim !== null && !bolge && (onayGerekli(adim) || (p.onayAdimlari?.length ?? 0) > 0));
  const altSekmeVar = Boolean(adim13 && adim13.id !== 'sureklilik' && p.altlar.length > 1 && p.alt);
  const kilitSekmede = Boolean(altSekmeVar && adim && !bolge && adim.durum === 'sirada' && adim.kilit === 'acik' && !adim.sert_kapi);
  const sekmeSag = (kilitSekmede && adim) || p.sekmeEkSag ? (
    <>
      {p.sekmeEkSag}
      {kilitSekmede && adim && (
        <KilitKapat key={`k-${adim.id}`} adim={adim} onKapat={p.onKilitKapat} onYenile={p.onYenile} etiket={kapi !== null ? KAPI_KAPAMA : undefined} />
      )}
    </>
  ) : null;
  const tekOnayAdimlari = adim13?.id === 'senaryo'
    && adim !== null
    && (p.onayAdimlari?.length ?? 0) > 1
    && p.onayAdimlari!.some((a) => a.id === adim.id)
    ? p.onayAdimlari
    : undefined;
  return (
    <YanPanelHedefi.Provider value={yanOnay ? yanHedef : null}>
    <div className={`akis-hazirlik-orta${yanOnay ? ' yan-onay' : ''}`} id={panelId}>
      {altSekmeVar && p.alt && <AltSekmeler altlar={p.altlar} seciliAlt={p.alt} onSec={p.onAltSec} panelId={panelId} sag={sekmeSag} />}
      {/* Her bölüm kendi hata sınırında: biri çökerse diğerleri ve gömülü araç (aynı konumda, yeniden bağlanmaz) kullanılır. */}
      {p.alt === MUZIK_ALTI && (
        <AkisHataSiniri baslik="Müzik sırası" sifirla={p.ud}>
          {p.ud ? <MuzikModuAnahtari slug={p.slug} mod={p.ud.muzik_modu} onDegisti={p.onUdYenile} notify={p.notify} />
            : <p className="akis-not akis-muzik-modu-yok">Müzik sırası okunamadı{p.udHata ? ` (${p.udHata})` : ''}; anahtar şu an kullanılamıyor.</p>}
        </AkisHataSiniri>
      )}
      {kapi && (
        <AkisHataSiniri baslik="Kilit kapısı" sifirla={p.ud}>
          <KilitKapisi key={kapi} tur={kapi} slug={p.slug} durum={p.durum} ud={p.ud} udHata={p.udHata} onUdYenile={p.onUdYenile}
            onDurumOku={p.onDurumOku} notify={p.notify} notRef={p.notRef} />
        </AkisHataSiniri>
      )}
      {adim && !bolge && (
        <AkisHataSiniri baslik="Durum şeridi" sifirla={adim}>
          <DurumSeridi adim={adim} onKilitKapat={p.onKilitKapat} onYenile={p.onYenile} kapida={kapi !== null} kilitSekmede={kilitSekmede} />
        </AkisHataSiniri>
      )}
      {p.alt === SEKANS_ALTI && (
        <AkisHataSiniri baslik="Sekanslar" sifirla={p.refreshTick}><SekanslarGorunumu slug={p.slug} refreshTick={p.refreshTick} /></AkisHataSiniri>
      )}
      {/* İki yuva sabit: AdimIcerigi'nin çocuk sırası değişmez (gizli bağlı BriefView örnekleri yeniden bağlanmaz). */}
      {yanOnay && adim ? (
        <aside className="akis-yan-onay" aria-label="Yönetmen kararı">
          {adim.ozet && <p className="akis-ozet">{adim.ozet}</p>}
          <OnayKutusu key={tekOnayAdimlari ? 'senaryo-look' : adim.id} slug={p.slug} adim={adim} birlesikAdimlar={tekOnayAdimlari}
            simdi={p.simdi} kirli={etkinKirli} onOnaylandi={p.onOnaylandi} onYenile={p.onYenile} notRef={p.notRef} />
          {/* Gömülü aracın "Brief'ten öneri" bölümü buraya taşınır (portal). */}
          <div className="akis-yan-onay-ek" ref={setYanHedef} />
        </aside>
      ) : adim?.ozet && !bolge && adim13?.id !== 'brief' && <p className="akis-ozet">{adim.ozet}</p>}
      {!yanOnay && adim && !bolge && onayGerekli(adim) && <OnayKutusu key={tekOnayAdimlari ? 'senaryo-look' : adim.id} slug={p.slug}
        adim={adim} birlesikAdimlar={tekOnayAdimlari} simdi={p.simdi} kirli={etkinKirli}
        onOnaylandi={p.onOnaylandi} onYenile={p.onYenile} notRef={p.notRef} />}
      {/* key yok: gizli bağlı BriefView örnekleri adım değişince yeniden bağlanmaz; hata yalnız `sifirla` ile temizlenir. */}
      <AkisHataSiniri sifirla={adim?.id ?? null}>
        <AdimIcerigi slug={p.slug} adim={adim} lookSekme={p.lookSekme} notify={p.notify} refreshTick={p.refreshTick}
          onKirli={p.onKirli} onEtkinKirli={setEtkinKirli} onAracaGit={p.onAracaGit} onPilotChanged={p.onPilotChanged} onSaved={p.onSaved} />
      </AkisHataSiniri>
    </div>
    </YanPanelHedefi.Provider>
  );
}
