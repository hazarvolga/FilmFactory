import { useEffect, useId, useRef, useState, type KeyboardEvent, type MouseEvent, type RefObject, type SyntheticEvent } from 'react';
import { AkisHataSiniri } from '../AkisHataSiniri';
import type { KolonVerisi } from '../ucKolon/useKolonVerisi';
import type { CekmeceBildir } from '../ucKolon/bildirim';
import { CekmeceGovdesi, useCekmeceVerisi } from './CekmeceGovdesi';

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
  /** Açan kolonun elindeki veri: bu kaynaklar yeniden çekilmez. */
  onbellek?: KolonVerisi;
  /** Çekmeceden yazan eylem (RED oyu, pickup) bitince sayfanın kolonlarını ve ortadaki ekranı tazeler. */
  onTazele?: () => void;
}

function yaziAlani(el: EventTarget | null): boolean {
  const h = el as HTMLElement | null;
  return Boolean(h && (h.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(h.tagName)));
}

/** Yerel modal `<dialog>`: üst katman, arka plan kilidi, odak tuzağı ve Esc tarayıcıdan (Lightbox ile aynı). */
function useModal(ref: RefObject<HTMLDialogElement | null>) {
  useEffect(() => {
    const d = ref.current;
    if (!d || d.open) return;
    if (typeof d.showModal === 'function') d.showModal();
    else d.setAttribute('open', '');
  }, [ref]);
}

/**
 * Plan çekmecesi: başlık (plan, ← / →, Kapat) hata sınırının DIŞINDA; gövde çökerse de Kapat ve
 * "Yeniden dene" çalışır. Kapatmak her zaman durumu temizler (dialog DOM'dan kalkar, üst katman biter).
 */
export function PlanCekmecesi(props: PlanCekmecesiProps) {
  const { slug, planId, planlar, refreshTick, onKapat, onGezin, onbellek } = props;
  const ref = useRef<HTMLDialogElement | null>(null);
  const baslikId = useId();
  const [duzenle, setDuzenle] = useState(false);
  const [ileti, setIleti] = useState<{ metin: string; hata: boolean } | null>(null);
  const { veri, yukleniyor, hatalar, yenile } = useCekmeceVerisi(slug, onbellek, refreshTick);
  useModal(ref);
  useEffect(() => { setDuzenle(false); setIleti(null); }, [planId]);
  // Uygulama bildirimi modal üst katmanın altında kalır: çekmece kendi satırında da gösterir.
  const bildir: CekmeceBildir = (metin, tur) => { setIleti({ metin, hata: tur === 'hata' }); props.notify(metin); };

  // Esc burada yönetilir (closedby="none"): plan ayrıntısı açıkken Esc ShotDetail'in kaydedilmemiş metin sorusuna gider.
  const iptal = (e: SyntheticEvent<HTMLDialogElement>) => { e.preventDefault(); };
  // Yedek: tarayıcı yine de kapattıysa (iptal edilemeyen ikinci Esc) ve düzenleyici açıksa yeniden açılır.
  const kapandi = () => {
    const d = ref.current;
    if (duzenle && d && typeof d.showModal === 'function') { d.showModal(); return; }
    onKapat();
  };
  const tus = (e: KeyboardEvent<HTMLDialogElement>) => {
    if (e.key === 'Escape') { e.preventDefault(); if (!duzenle) onKapat(); return; }
    if (duzenle || yaziAlani(e.target)) return;
    if (e.key === 'ArrowRight') { e.preventDefault(); onGezin(1); }
    if (e.key === 'ArrowLeft') { e.preventDefault(); onGezin(-1); }
  };
  // Arka plana (dialog'un kendisi hedef, nokta kutunun dışında) tıklayınca kapanır.
  const tikla = (e: MouseEvent<HTMLDialogElement>) => {
    const d = ref.current;
    if (!d || e.target !== d || duzenle) return;
    const r = d.getBoundingClientRect();
    const icinde = r.top <= e.clientY && e.clientY <= r.bottom && r.left <= e.clientX && e.clientX <= r.right;
    if (!icinde && r.width > 0) onKapat();
  };
  const sira = planlar.indexOf(planId);
  const kapatmaKipi = { closedby: 'none' } as Record<string, string>;
  return (
    <dialog ref={ref} className="akis-cekmece" aria-labelledby={baslikId} onCancel={iptal} onClose={kapandi} onKeyDown={tus} onClick={tikla} {...kapatmaKipi}>
      <div className="akis-cekmece-bas">
        <h2 id={baslikId}>Plan {planId}</h2>
        {sira >= 0 && <span className="akis-not">{sira + 1}/{planlar.length}</span>}
        <span className="akis-bosluk" />
        <button type="button" className="akis-dugme akis-dugme-kucuk" onClick={() => onGezin(-1)} disabled={planlar.length < 2}>← Önceki</button>
        <button type="button" className="akis-dugme akis-dugme-kucuk" onClick={() => onGezin(1)} disabled={planlar.length < 2}>Sonraki →</button>
        <button type="button" className="akis-dugme akis-dugme-kucuk" onClick={onKapat} autoFocus>Kapat</button>
        {ileti && <p className={`akis-cekmece-ileti${ileti.hata ? ' hata' : ''}`} role={ileti.hata ? 'alert' : 'status'}>{ileti.metin}</p>}
      </div>
      <AkisHataSiniri baslik="Plan çekmecesinin içeriği" sifirla={planId}>
        <CekmeceGovdesi slug={slug} planId={planId} veri={veri} yukleniyor={yukleniyor} hatalar={hatalar}
          duzenle={duzenle} onDuzenle={setDuzenle} onAdim={props.onAdim} onCekimdeSec={props.onCekimdeSec}
          notify={bildir} onJobStarted={props.onJobStarted} onEksikBitti={() => { yenile(); props.onTazele?.(); }} />
      </AkisHataSiniri>
    </dialog>
  );
}
