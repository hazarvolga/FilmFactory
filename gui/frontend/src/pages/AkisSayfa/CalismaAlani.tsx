import type { SayfaAdim } from '../../lib/akisSayfa';
import { KilitAcma } from './KilitAcma';
import { KilitKapat } from './KilitKapat';
import { AdimIcerigi } from './AdimIcerigi';
import { OnayKutusu } from './OnayKutusu';
import { onayGerekli } from '../../lib/akisSayfa';

interface Props {
  slug: string;
  adim: SayfaAdim;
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
}

/** Adımın hedefindeki eski ekran sekmesi (sunucudan gelen veri doğrulanır). */
function hedefSekme(hedef: unknown): string | null {
  if (typeof hedef !== 'object' || hedef === null) return null;
  const sekme = (hedef as { sekme?: unknown }).sekme;
  return typeof sekme === 'string' && sekme ? sekme : null;
}

function DurumSeridi({ adim, simdi, onKilitAc, onKilitKapat, onYenile }: Pick<Props, 'adim' | 'simdi' | 'onKilitAc' | 'onKilitKapat' | 'onYenile'>) {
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

/** Çalışma alanı: durum şeridi, tek satır özet, adımın gömülü aracı ve küçük bir eski ekran kaçış yolu. */
export function CalismaAlani({ slug, adim, simdi, sekmeAdlari, onKilitAc, onKilitKapat, notify, refreshTick, onKirli, onPilotChanged, onSaved, onOnaylandi, onYenile }: Props) {
  const sekme = hedefSekme(adim.hedef);
  return (
    <main className="akis-calisma">
      <DurumSeridi adim={adim} simdi={simdi} onKilitAc={onKilitAc} onKilitKapat={onKilitKapat} onYenile={onYenile} />
      {adim.ozet && <p className="akis-ozet">{adim.ozet}</p>}
      {onayGerekli(adim) && <OnayKutusu key={adim.id} slug={slug} adim={adim} simdi={simdi} onOnaylandi={onOnaylandi} onYenile={onYenile} />}
      <AdimIcerigi slug={slug} adim={adim} notify={notify} refreshTick={refreshTick}
        onKirli={onKirli} onPilotChanged={onPilotChanged} onSaved={onSaved} />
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
