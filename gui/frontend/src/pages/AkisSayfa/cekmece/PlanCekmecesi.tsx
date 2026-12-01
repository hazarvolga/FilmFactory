import { useEffect, useId, useRef, useState } from 'react';
import { useKolonVerisi, type Kaynak } from '../ucKolon/useKolonVerisi';
import { PlanDuzenle } from './PlanDuzenle';
import { planSatirlari, type PlanSatiri } from './planSatirlari';

export interface PlanCekmecesiProps {
  slug: string;
  planId: string;
  planlar: string[];
  refreshTick: number;
  onKapat: () => void;
  onGezin: (yon: 1 | -1) => void;
  onAdim: (adimId: string) => void;
  onCekimdeSec: (planId: string) => void;
  notify: (m: string) => void;
  onJobStarted?: (id: string) => void;
}

const KAYNAKLAR: ReadonlyArray<Kaynak> = ['storyboard', 'approvals', 'intent', 'dailies', 'edit', 'pickup'];

function yaziAlani(el: EventTarget | null): boolean {
  const h = el as HTMLElement | null;
  return Boolean(h && (h.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(h.tagName)));
}

/** Esc kapatır, ← / → plan değiştirir; plan ayrıntısı açıkken klavyeyi ShotDetail yönetir. */
function useCekmeceKlavyesi(etkin: boolean, onKapat: () => void, onGezin: (yon: 1 | -1) => void) {
  useEffect(() => {
    if (!etkin) return undefined;
    const tus = (e: KeyboardEvent) => {
      if (e.key === 'Escape') { e.preventDefault(); onKapat(); return; }
      if (yaziAlani(e.target)) return;
      if (e.key === 'ArrowRight') { e.preventDefault(); onGezin(1); }
      if (e.key === 'ArrowLeft') { e.preventDefault(); onGezin(-1); }
    };
    document.addEventListener('keydown', tus);
    return () => document.removeEventListener('keydown', tus);
  }, [etkin, onKapat, onGezin]);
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

/** Plan çekmecesi: bu plan her adımda nerede; "Çekim'de seç" ve ShotDetail ile plan ayrıntısı. */
export function PlanCekmecesi({ slug, planId, planlar, refreshTick, onKapat, onGezin, onAdim, onCekimdeSec, notify, onJobStarted }: PlanCekmecesiProps) {
  const baslikId = useId();
  const govdeRef = useRef<HTMLDivElement>(null);
  const [duzenle, setDuzenle] = useState(false);
  const { veri, yukleniyor, hatalar } = useKolonVerisi(slug, KAYNAKLAR, refreshTick);
  useCekmeceKlavyesi(!duzenle, onKapat, onGezin);
  useEffect(() => { govdeRef.current?.focus(); setDuzenle(false); }, [planId]);

  const satirlar = planSatirlari(planId, veri);
  const amac = (veri.storyboard?.shots ?? []).find((s) => s.id === planId)?.purpose;
  const sira = planlar.indexOf(planId);
  return (
    <div className="akis-cekmece-katman">
      <div className="akis-cekmece-perde" aria-hidden="true" onClick={onKapat} />
      <div className="akis-cekmece" role="dialog" aria-modal="true" aria-labelledby={baslikId}>
        <div className="akis-cekmece-bas" ref={govdeRef} tabIndex={-1}>
          <h2 id={baslikId}>Plan {planId}</h2>
          {sira >= 0 && <span className="akis-not">{sira + 1}/{planlar.length}</span>}
          <span className="akis-bosluk" />
          <button type="button" className="akis-dugme akis-dugme-kucuk" onClick={() => onGezin(-1)} disabled={planlar.length < 2}>← Önceki</button>
          <button type="button" className="akis-dugme akis-dugme-kucuk" onClick={() => onGezin(1)} disabled={planlar.length < 2}>Sonraki →</button>
          <button type="button" className="akis-dugme akis-dugme-kucuk" onClick={onKapat}>Kapat</button>
        </div>
        {amac && <p className="akis-cekmece-amac">{amac}</p>}
        {yukleniyor && satirlar.length === 0 && <p role="status">Yükleniyor…</p>}
        {Object.keys(hatalar).length > 0 && <p className="akis-uk-hata" role="alert">Okunamadı: {Object.keys(hatalar).join(', ')}</p>}
        {!yukleniyor && satirlar.length === 0 && <p className="akis-not">Bu plan artık plan listesinde yok</p>}
        {satirlar.length > 0 && <Satirlar satirlar={satirlar} onAdim={onAdim} />}
        <div className="akis-cekmece-eylem">
          <button type="button" className="akis-dugme" onClick={() => onCekimdeSec(planId)}>Çekim'de seç</button>
          <button type="button" className="akis-dugme" onClick={() => setDuzenle(true)}>Plan ayrıntısını düzenle</button>
        </div>
        <p className="akis-not">"Çekim'de seç" planı Çekim'in plan seçimine yazar; çekim yalnız orada Prova ve onayla başlar.</p>
        {duzenle && <PlanDuzenle slug={slug} planId={planId} notify={notify} onJobStarted={onJobStarted} onKapat={() => setDuzenle(false)} />}
      </div>
    </div>
  );
}
