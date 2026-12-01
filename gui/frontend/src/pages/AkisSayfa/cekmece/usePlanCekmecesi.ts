import { useCallback, useEffect, useRef, useState, type RefObject } from 'react';
import type { KolonVerisi } from '../ucKolon/useKolonVerisi';

export interface PlanCekmecesiDurumu {
  planId: string | null;
  /** Açanın bildirdiği plan sırası (← / → gezinmesi için); bilinmiyorsa boş. */
  planlar: string[];
  /** Açan kolonun elindeki veri (çekmece eksik kaynakları ayrıca çeker). */
  onbellek: KolonVerisi | undefined;
  ac: (planId: string, acan: HTMLElement | null, planlar?: string[], veri?: KolonVerisi) => void;
  /** Kapalıyken hiçbir şey yapmaz (odak oynamaz). */
  kapat: () => void;
  sonraki: (planlar: string[], yon: 1 | -1) => void;
}

/**
 * Plan çekmecesinin açık planı. Kapanınca odak açan öğeye döner; açan artık sayfada değilse (adım değişti)
 * `yedek` öğeye, böylece odak `body`'ye düşmez.
 */
export function usePlanCekmecesi(yedek?: RefObject<HTMLElement | null>): PlanCekmecesiDurumu {
  const [planId, setPlanId] = useState<string | null>(null);
  const [planlar, setPlanlar] = useState<string[]>([]);
  const [onbellek, setOnbellek] = useState<KolonVerisi | undefined>(undefined);
  const acanRef = useRef<HTMLElement | null>(null);
  const acikRef = useRef(false);
  const [donus, setDonus] = useState(0);

  const ac = useCallback((id: string, acan: HTMLElement | null, liste?: string[], veri?: KolonVerisi) => {
    acanRef.current = acan;
    acikRef.current = true;
    if (liste) setPlanlar(liste);
    setOnbellek(veri);
    setPlanId(id);
  }, []);

  const kapat = useCallback(() => {
    if (!acikRef.current) return;
    acikRef.current = false;
    setPlanId(null);
    setOnbellek(undefined);
    setDonus((n) => n + 1);
  }, []);

  useEffect(() => {
    if (donus === 0) return;
    const acan = acanRef.current;
    const hedef = acan && acan.isConnected ? acan : yedek?.current ?? null;
    hedef?.focus();
  }, [donus, yedek]);

  const sonraki = useCallback((liste: string[], yon: 1 | -1) => {
    setPlanId((simdi) => {
      if (!liste.length || simdi === null) return simdi;
      const i = liste.indexOf(simdi);
      const j = i < 0 ? 0 : (i + yon + liste.length) % liste.length;
      return liste[j];
    });
  }, []);

  return { planId, planlar, onbellek, ac, kapat, sonraki };
}
