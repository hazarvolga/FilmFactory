import type { SayfaAdim } from '../../lib/akisSayfa';
import { KilitAcma } from './KilitAcma';
import { KilitKapat } from './KilitKapat';

interface Props {
  slug: string;
  adim: SayfaAdim;
  simdi: SayfaAdim | null;
  sekmeAdlari: Record<string, string>;
  onKilitAc: (neden: string) => Promise<void>;
  onKilitKapat: () => Promise<void>;
}

/** Adımın hedefindeki eski ekran sekmesi (sunucudan gelen veri doğrulanır). */
function hedefSekme(hedef: unknown): string | null {
  if (typeof hedef !== 'object' || hedef === null) return null;
  const sekme = (hedef as { sekme?: unknown }).sekme;
  return typeof sekme === 'string' && sekme ? sekme : null;
}

function DurumSeridi({ adim, simdi, onKilitAc, onKilitKapat }: Pick<Props, 'adim' | 'simdi' | 'onKilitAc' | 'onKilitKapat'>) {
  if (adim.durum === 'sirada') {
    return (
      <div className="akis-serit s-sirada">
        <p>Bu adım sırada bekliyor. {simdi ? `Önce: ${simdi.ad}.` : ''} İçeriği görebilirsiniz.</p>
        <KilitAcma key={adim.id} adim={adim} onAc={onKilitAc} />
        <KilitKapat key={`k-${adim.id}`} adim={adim} onKapat={onKilitKapat} />
      </div>
    );
  }
  if (adim.durum === 'eskimis') {
    return <div className="akis-serit s-eskimis"><p><b>Eskimiş:</b> bu adımın çıktısı, sonradan değişen bir üst adıma dayanıyor. Gözden geçirin.</p><KilitKapat key={`k-${adim.id}`} adim={adim} onKapat={onKilitKapat} /></div>;
  }
  if (adim.durum === 'yapildi') {
    return <div className="akis-serit s-yapildi"><p>Bu adım yapıldı.</p></div>;
  }
  return null;
}

/** Bu dilimde çalışma alanı: durum şeridi, özet ve ilgili eski ekrana bağlantı (içerik gömme sonraki dilimde). */
export function CalismaAlani({ slug, adim, simdi, sekmeAdlari, onKilitAc, onKilitKapat }: Props) {
  const sekme = hedefSekme(adim.hedef);
  return (
    <main className="akis-calisma">
      <DurumSeridi adim={adim} simdi={simdi} onKilitAc={onKilitAc} onKilitKapat={onKilitKapat} />
      <dl className="akis-kv">
        <dt>Durum özeti</dt>
        <dd>{adim.ozet || 'Özet yok.'}</dd>
      </dl>
      {sekme && (
        <p>
          <a className="akis-dugme" href={`#/film/${encodeURIComponent(slug)}/${encodeURIComponent(sekme)}`}>
            Eski ekranda aç: {sekmeAdlari[sekme] ?? sekme}
          </a>
        </p>
      )}
      <p className="akis-not">Bu adımın aracı bu sayfaya bir sonraki aşamada taşınacak; şimdilik eski ekranda çalışılır.</p>
    </main>
  );
}
