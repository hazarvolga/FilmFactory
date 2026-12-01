import { useRef } from 'react';
import type { CekmeceBildir } from '../ucKolon/bildirim';
import { EksikEylemleri } from '../ucKolon/EksikEylemleri';
import { hataOzeti, useKolonVerisi, type Kaynak, type KolonVerisi } from '../ucKolon/useKolonVerisi';
import { PlanDuzenle } from './PlanDuzenle';
import { planSatirlari, type PlanSatiri } from './planSatirlari';

const KAYNAKLAR: ReadonlyArray<Kaynak> = ['storyboard', 'approvals', 'intent', 'dailies', 'edit', 'pickup'];

/**
 * Çekmecenin verisi: açan kolonun elindeki kaynaklar yeniden çekilmez, yalnız eksikler çekilir.
 * `tick` değişince (iş bitti, elle yenileme) hepsi tazelenir.
 */
export function useCekmeceVerisi(slug: string, onbellek: KolonVerisi | undefined, tick: number) {
  const ilkTick = useRef(tick);
  const tazele = tick !== ilkTick.current;
  const istenen = tazele ? KAYNAKLAR : KAYNAKLAR.filter((k) => onbellek?.[k] === undefined);
  const sonuc = useKolonVerisi(slug, istenen, tick);
  const veri: KolonVerisi = tazele ? sonuc.veri : { ...onbellek, ...sonuc.veri };
  return { ...sonuc, veri };
}

export interface CekmeceGovdesiProps {
  slug: string;
  planId: string;
  veri: KolonVerisi;
  yukleniyor: boolean;
  hatalar: Partial<Record<Kaynak, string>>;
  duzenle: boolean;
  onDuzenle: (acik: boolean) => void;
  onAdim: (adimId: string) => void;
  onCekimdeSec: (planId: string) => void;
  notify: CekmeceBildir;
  onJobStarted?: (id: string) => void;
  /** Eksik eylemi (RED oyu, pickup) bitince: çekmece verisi ve sayfa tazelenir. */
  onEksikBitti: () => void;
}

function Satirlar({ satirlar, onAdim }: { satirlar: PlanSatiri[]; onAdim: (id: string) => void }) {
  return (
    <ul className="akis-cekmece-satirlar">
      {satirlar.map((s) => (
        <li key={s.adimAd} className={s.izlenmiyor ? 'izlenmiyor' : undefined}>
          <span className="akis-cekmece-adim">{s.adimAd}</span>
          <span className="akis-cekmece-durum">{s.durum}</span>
          <button type="button" className="akis-uk-bag" aria-label={`Git: ${s.adimAd}`} onClick={() => onAdim(s.adim)}>Git</button>
        </li>
      ))}
    </ul>
  );
}

/** Çekmecenin gövdesi (başlık dışı): plan her adımda nerede, eylemler ve plan ayrıntısı. Hata sınırının içindedir. */
export function CekmeceGovdesi({ slug, planId, veri, yukleniyor, hatalar, duzenle, onDuzenle, onAdim, onCekimdeSec, notify, onJobStarted, onEksikBitti }: CekmeceGovdesiProps) {
  const satirlar = planSatirlari(planId, veri);
  const amac = (Array.isArray(veri.storyboard?.shots) ? veri.storyboard.shots : []).find((s) => s.id === planId)?.purpose;
  const hata = hataOzeti(hatalar);
  return (
    <div className="akis-cekmece-govde">
      {amac && <p className="akis-cekmece-amac">{amac}</p>}
      {yukleniyor && satirlar.length === 0 && <p role="status">Yükleniyor…</p>}
      {hata && <p className="akis-uk-hata" role="alert">Okunamadı: {hata}</p>}
      {!yukleniyor && satirlar.length === 0 && <p className="akis-not">Bu plan artık plan listesinde yok</p>}
      {satirlar.length > 0 && <Satirlar satirlar={satirlar} onAdim={onAdim} />}
      {veri.dailies && satirlar.length > 0 && (
        <EksikEylemleri slug={slug} planId={planId} dailies={veri.dailies} pickup={veri.pickup} notify={notify} onBitti={onEksikBitti} />
      )}
      <div className="akis-cekmece-eylem">
        <button type="button" className="akis-dugme" onClick={() => onCekimdeSec(planId)}>Çekim'de seç</button>
        <button type="button" className="akis-dugme" onClick={() => onDuzenle(true)}>Plan ayrıntısını düzenle</button>
      </div>
      <p className="akis-not">"Çekim'de seç" planı Çekim'in plan seçimine yazar; çekim yalnız orada Prova ve onayla başlar.</p>
      {duzenle && <PlanDuzenle slug={slug} planId={planId} notify={notify} onJobStarted={onJobStarted} onKapat={() => onDuzenle(false)} />}
    </div>
  );
}
