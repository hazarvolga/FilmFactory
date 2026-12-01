import type { SayfaAdim } from '../../lib/akisSayfa';
import { KilitAcma } from './KilitAcma';
import { KilitKapat } from './KilitKapat';
import { AdimIcerigi } from './AdimIcerigi';
import { AkisHataSiniri } from './AkisHataSiniri';
import { OnayKutusu } from './OnayKutusu';
import { onayGerekli } from '../../lib/akisSayfa';
import type { ProjectState, TelemetryData } from '../../types';
import type { BirlesikAdim } from './adimModeli';
import { UretimIcerigi } from './UretimIcerigi';

interface Props {
  slug: string;
  adim: BirlesikAdim;
  simdi: SayfaAdim | null;
  sekmeAdlari: Record<string, string>;
  onKilitAc: (neden: string) => Promise<void>;
  onKilitKapat: () => Promise<void>;
  notify: (msg: string) => void;
  refreshTick: number;
  onKirli: (kirli: boolean) => void;
  onPilotChanged: () => void;
  onSaved: () => void;
  onOnaylandi: () => void;
  onYenile: () => void;
  projectState: ProjectState | null;
  telemetry: TelemetryData | null;
  onJobStarted?: (jobId: string) => void;
}

/** Adımın hedefindeki eski ekran sekmesi (sunucudan gelen veri doğrulanır). */
function hedefSekme(hedef: unknown): string | null {
  if (typeof hedef !== 'object' || hedef === null) return null;
  const sekme = (hedef as { sekme?: unknown }).sekme;
  return typeof sekme === 'string' && sekme ? sekme : null;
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
 * Çalışma alanı. Hazırlık adımında: durum şeridi, tek satır özet, onay kutusu, gömülü araç ve eski ekran
 * kaçış yolu. Üretim adımında: eski sekmenin ekranı (kilit/onay şeridi yok); hazırlık örnekleri gizli bağlı kalır.
 */
export function CalismaAlani({ slug, adim: secili, simdi, sekmeAdlari, onKilitAc, onKilitKapat, notify, refreshTick, onKirli, onPilotChanged, onSaved, onOnaylandi, onYenile, projectState, telemetry, onJobStarted }: Props) {
  const adim = secili.hazirlik ?? null;
  const sekme = adim ? hedefSekme(adim.hedef) : null;
  return (
    <main className="akis-calisma">
      {adim && <DurumSeridi adim={adim} simdi={simdi} onKilitAc={onKilitAc} onKilitKapat={onKilitKapat} onYenile={onYenile} />}
      {adim?.ozet && <p className="akis-ozet">{adim.ozet}</p>}
      {adim && onayGerekli(adim) && <OnayKutusu key={adim.id} slug={slug} adim={adim} simdi={simdi} onOnaylandi={onOnaylandi} onYenile={onYenile} />}
      {/* key yok: gizli bağlı BriefView örnekleri adım değişince yeniden bağlanmaz; hata yalnız `sifirla` ile temizlenir. */}
      <AkisHataSiniri sifirla={adim?.id ?? null}
        eskiEkranHref={sekme ? `#/film/${encodeURIComponent(slug)}/${encodeURIComponent(sekme)}` : undefined}>
        <AdimIcerigi slug={slug} adim={adim} notify={notify} refreshTick={refreshTick}
          onKirli={onKirli} onPilotChanged={onPilotChanged} onSaved={onSaved} />
      </AkisHataSiniri>
      {secili.uretim && (
        <UretimIcerigi slug={slug} sekme={secili.uretim.sekme} refreshTick={refreshTick} notify={notify}
          onJobStarted={onJobStarted} projectState={projectState} telemetry={telemetry} />
      )}
      {sekme && (
        <p className="akis-not">
          <a className="akis-dugme akis-dugme-kucuk" href={`#/film/${encodeURIComponent(slug)}/${encodeURIComponent(sekme)}`}>
            Eski ekranda aç: {sekmeAdlari[sekme] ?? sekme}
          </a>
        </p>
      )}
    </main>
  );
}
