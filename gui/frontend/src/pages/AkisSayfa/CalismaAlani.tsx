import { useState } from 'react';
import type { SayfaAdim } from '../../lib/akisSayfa';
import { KilitAcma } from './KilitAcma';
import { KilitKapat } from './KilitKapat';
import { AdimIcerigi } from './AdimIcerigi';
import { AkisHataSiniri } from './AkisHataSiniri';
import { OnayKutusu } from './OnayKutusu';
import { onayGerekli } from '../../lib/akisSayfa';
import type { ProjectState, TelemetryData } from '../../types';
import type { BirlesikAdim } from './adimModeli';
import { UretimIcerigi, type UretimIcerigiProps } from './UretimIcerigi';

interface Props {
  slug: string;
  adim: BirlesikAdim;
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
  /** Gömülü aracın "Brief'e / Görsel dünyaya git" isteği (akış ilgili adımı seçer). */
  onAracaGit: (sekme: 'brief' | 'mimari') => void;
  projectState: ProjectState | null;
  telemetry: TelemetryData | null;
  onJobStarted?: (jobId: string) => void;
  /** Üç kolonlu üretim ekranları: gezinme, plan çekmecesi ve Çekim plan seçimi (sayfa sahibi). */
  kolon?: Pick<UretimIcerigiProps, 'cekimSecimi' | 'onSec' | 'onPlan' | 'onCekimSecimi' | 'geri' | 'donus' | 'ileri' | 'planSecici' | 'ekTick' | 'asama'>;
}

type SeritProps = Pick<Props, 'simdi' | 'onKilitAc' | 'onKilitKapat' | 'onYenile'> & { adim: SayfaAdim };

function DurumSeridi({ adim, simdi, onKilitAc, onKilitKapat, onYenile }: SeritProps) {
  if (adim.durum === 'sirada') {
    return (
      <div className="akis-serit s-sirada">
        <p>Bu adım sırada bekliyor. {simdi ? `Önce: ${simdi.ad}.` : ''} İçeriği görebilirsiniz.</p>
        <KilitAcma key={adim.id} adim={adim} onAc={onKilitAc} onYenile={onYenile} />
        <KilitKapat key={`k-${adim.id}`} adim={adim} onKapat={onKilitKapat} onYenile={onYenile} />
      </div>
    );
  }
  if (adim.durum === 'eskimis') {
    return <div className="akis-serit s-eskimis"><p><b>Eskimiş:</b> bu adımın çıktısı, sonradan değişen bir üst adıma dayanıyor. Gözden geçirin.</p><KilitKapat key={`k-${adim.id}`} adim={adim} onKapat={onKilitKapat} onYenile={onYenile} /></div>;
  }
  if (adim.durum === 'yapildi') {
    return <div className="akis-serit s-yapildi"><p>Bu adım yapıldı.</p></div>;
  }
  return null;
}

/**
 * Çalışma alanı. Hazırlık adımında: durum şeridi, tek satır özet, onay kutusu ve gömülü araç.
 * Üretim adımında: o adımın ekranı (kilit/onay şeridi yok); hazırlık örnekleri gizli bağlı kalır.
 */
export function CalismaAlani({ slug, adim: secili, simdi, onKilitAc, onKilitKapat, notify, refreshTick, onKirli, onPilotChanged, onSaved, onOnaylandi, onYenile, onAracaGit, projectState, telemetry, onJobStarted, kolon }: Props) {
  const adim = secili.hazirlik ?? null;
  // Yalnız görünen formun kaydedilmemiş değişikliği onayı kilitler (gizli kirli form kilitlemez).
  const [etkinKirli, setEtkinKirli] = useState(false);
  return (
    <main className="akis-calisma">
      {adim && <DurumSeridi adim={adim} simdi={simdi} onKilitAc={onKilitAc} onKilitKapat={onKilitKapat} onYenile={onYenile} />}
      {adim?.ozet && <p className="akis-ozet">{adim.ozet}</p>}
      {adim && onayGerekli(adim) && <OnayKutusu key={adim.id} slug={slug} adim={adim} simdi={simdi} kirli={etkinKirli} onOnaylandi={onOnaylandi} onYenile={onYenile} />}
      {/* key yok: gizli bağlı BriefView örnekleri adım değişince yeniden bağlanmaz; hata yalnız `sifirla` ile temizlenir. */}
      <AkisHataSiniri sifirla={adim?.id ?? null}>
        <AdimIcerigi slug={slug} adim={adim} notify={notify} refreshTick={refreshTick}
          onKirli={onKirli} onEtkinKirli={setEtkinKirli} onAracaGit={onAracaGit} onPilotChanged={onPilotChanged} onSaved={onSaved} />
      </AkisHataSiniri>
      {secili.uretim && (
        <UretimIcerigi slug={slug} sekme={secili.uretim.sekme} refreshTick={refreshTick} notify={notify}
          onJobStarted={onJobStarted} projectState={projectState} telemetry={telemetry} {...kolon} />
      )}
    </main>
  );
}
