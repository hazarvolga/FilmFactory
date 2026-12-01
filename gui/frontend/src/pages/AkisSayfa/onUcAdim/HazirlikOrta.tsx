import { useState, type Ref } from 'react';
import { onayGerekli, type SayfaAdim } from '../../../lib/akisSayfa';
import type { UretimDurum } from '../../../lib/uretimDurum';
import { AdimIcerigi } from '../AdimIcerigi';
import { AkisHataSiniri } from '../AkisHataSiniri';
import { KilitAcma } from '../KilitAcma';
import { KilitKapat } from '../KilitKapat';
import { KilitKapisi } from '../kilit/KilitKapisi';
import { OnayKutusu } from '../OnayKutusu';
import type { Adim13 } from './adim13';
import { BOLGE_ALTI } from './adres13';
import { AltSekmeler } from './AltSekmeler';
import type { AdimDurumu } from './durumTipleri';
import { MuzikModuAnahtari } from './MuzikModuAnahtari';

export interface HazirlikOrtaProps {
  slug: string;
  /** null: üretim adımı seçili; gömülü örnekler gizli bağlı kalır. */
  adim13: Adim13 | null;
  alt: string | null;
  /** Orta kolondaki aracın hazırlık adımı (bölge sekmesinde `kapilar`). */
  adim: SayfaAdim | null;
  altlar: ReadonlyArray<{ id: string; ad: string }>;
  onAltSec: (alt: string) => void;
  durum: AdimDurumu | null;
  ud: UretimDurum | null;
  udHata: string | null;
  onUdYenile: () => void;
  simdi: SayfaAdim | null;
  onKilitAc: (neden: string) => Promise<void>;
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

type SeritProps = Pick<HazirlikOrtaProps, 'simdi' | 'onKilitAc' | 'onKilitKapat' | 'onYenile'> & { adim: SayfaAdim; kapida: boolean };

/** Kapı adımında sıra kilidi kapının değil `Kapılar` adımının sırasıdır: metin bunu söyler ("KİLİT 1'i aç" gibi okunmaz). */
const KAPI_ACMA = { ac: 'Kapılar adımının sırasını aç', gonder: 'Gerekçeyle sırasını aç' };
const KAPI_KAPAMA = 'Kapılar adımının sırasını geri kapat';

function DurumSeridi({ adim, simdi, onKilitAc, onKilitKapat, onYenile, kapida }: SeritProps) {
  const kapat = <KilitKapat key={`k-${adim.id}`} adim={adim} onKapat={onKilitKapat} onYenile={onYenile} etiket={kapida ? KAPI_KAPAMA : undefined} />;
  if (adim.durum === 'sirada') {
    return (
      <div className="akis-serit s-sirada">
        <p>Bu adım sırada bekliyor. {simdi ? `Önce: ${simdi.ad}.` : ''} İçeriği görebilirsiniz.</p>
        <KilitAcma key={adim.id} adim={adim} onAc={onKilitAc} onYenile={onYenile} etiketler={kapida ? KAPI_ACMA : undefined} />
        {kapat}
      </div>
    );
  }
  if (adim.durum === 'eskimis') {
    return <div className="akis-serit s-eskimis"><p><b>Eskimiş:</b> bu adımın çıktısı, sonradan değişen bir üst adıma dayanıyor. Gözden geçirin.</p>{kapat}</div>;
  }
  if (adim.durum === 'yapildi') return <div className="akis-serit s-yapildi"><p>Bu adım yapıldı.</p></div>;
  return null;
}

/**
 * Hazırlık ve kapı adımlarının orta kolonu: alt sekmeler, Brief'te müzik sırası, kilit kapısı, durum şeridi, özet, onay
 * kutusu ve gömülü araç. Bölümlerin yeri sabittir: gizli bağlı BriefView örnekleri adım ya da alt sekme değişince
 * yeniden bağlanmaz (`AdimIcerigi` hep aynı konumda, `key`siz).
 */
export function HazirlikOrta(p: HazirlikOrtaProps) {
  const [etkinKirli, setEtkinKirli] = useState(false);
  const { adim, adim13 } = p;
  const bolge = p.alt === BOLGE_ALTI;
  const kapi = adim13?.kapi ? (adim13.id === 'kilit-2' ? 2 : 1) : null;
  const panelId = adim13 ? `akis-orta-${adim13.id}` : undefined;
  return (
    <div className="akis-hazirlik-orta" id={panelId}>
      {adim13 && p.altlar.length > 1 && p.alt && <AltSekmeler altlar={p.altlar} seciliAlt={p.alt} onSec={p.onAltSec} panelId={panelId} />}
      {/* Her bölüm kendi hata sınırında: biri çökerse diğerleri ve gömülü araç (aynı konumda, yeniden bağlanmaz) kullanılır. */}
      {adim13?.id === 'brief' && (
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
          <DurumSeridi adim={adim} simdi={p.simdi} onKilitAc={p.onKilitAc} onKilitKapat={p.onKilitKapat} onYenile={p.onYenile} kapida={kapi !== null} />
        </AkisHataSiniri>
      )}
      {adim?.ozet && !bolge && <p className="akis-ozet">{adim.ozet}</p>}
      {adim && !bolge && onayGerekli(adim) && <OnayKutusu key={adim.id} slug={p.slug} adim={adim} simdi={p.simdi} kirli={etkinKirli}
        onOnaylandi={p.onOnaylandi} onYenile={p.onYenile} notRef={p.notRef} />}
      {/* key yok: gizli bağlı BriefView örnekleri adım değişince yeniden bağlanmaz; hata yalnız `sifirla` ile temizlenir. */}
      <AkisHataSiniri sifirla={adim?.id ?? null}>
        <AdimIcerigi slug={p.slug} adim={adim} notify={p.notify} refreshTick={p.refreshTick}
          onKirli={p.onKirli} onEtkinKirli={setEtkinKirli} onAracaGit={p.onAracaGit} onPilotChanged={p.onPilotChanged} onSaved={p.onSaved} />
      </AkisHataSiniri>
    </div>
  );
}
