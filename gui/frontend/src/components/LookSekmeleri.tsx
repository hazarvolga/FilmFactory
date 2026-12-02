import { useEffect, useState } from 'react';
import { onTablistKeyDown, rovingTabIndex } from '../lib/tabKeys';

export type LookSekme = 'anayasa' | 'kurallar' | 'yasak' | 'cekim' | 'dna' | 'gelismis';

export const LOOK_SEKMELERI: ReadonlyArray<{ id: LookSekme; ad: string }> = [
  { id: 'anayasa', ad: 'Görsel & Anlatı Anayasası' },
  { id: 'kurallar', ad: 'Kurallar, Ses & Teslimat' },
  { id: 'yasak', ad: 'Hiç görünmemesi gerekenler' },
  { id: 'cekim', ad: 'Çekim dili ve kare denetimi' },
  { id: 'dna', ad: 'Look DNA' },
  { id: 'gelismis', ad: 'Gelişmiş: 3B set, kat planı, Poly Haven' },
];

const anahtar = (slug: string) => `ff.look.sekme.${slug}`;
const gecerli = (x: string | null): x is LookSekme => LOOK_SEKMELERI.some((t) => t.id === x);

function oku(slug: string): LookSekme {
  try {
    const d = localStorage.getItem(anahtar(slug));
    return gecerli(d) ? d : 'anayasa';
  } catch {
    return 'anayasa';
  }
}

/** Look sayfasının açık sekmesi; film başına hatırlanır (depolama yoksa yalnız bellekte). */
export function useLookSekmesi(slug: string): [LookSekme, (s: LookSekme) => void] {
  const [sekme, setSekme] = useState<LookSekme>(() => oku(slug));
  useEffect(() => { setSekme(oku(slug)); }, [slug]);
  const sec = (s: LookSekme) => {
    setSekme(s);
    try { localStorage.setItem(anahtar(slug), s); } catch { /* depolama yok: yalnız bellekte */ }
  };
  return [sekme, sec];
}

interface Props {
  secili: LookSekme;
  onSec: (s: LookSekme) => void;
  /** Sekmelerin denetlediği panel kimliği öneki: `${panelOnek}-${id}`. */
  panelOnek: string;
}

/** Look (Ton ve stil) bölümleri: tek satır sekme şeridi; ←/→ Home/End gezinir. Yalnız seçim yapar. */
export function LookSekmeleri({ secili, onSec, panelOnek }: Props) {
  return (
    <nav className="sub-tabs look-sekmeleri" role="tablist" aria-label="Look bölümleri" onKeyDown={onTablistKeyDown}>
      {LOOK_SEKMELERI.map((t) => (
        <button key={t.id} type="button" role="tab" id={`${panelOnek}-sekme-${t.id}`} aria-selected={secili === t.id}
          aria-controls={`${panelOnek}-${t.id}`} tabIndex={rovingTabIndex(secili === t.id, true, false)}
          className={`sub-tab ${secili === t.id ? 'on' : ''}`} onClick={() => onSec(t.id)}>
          {t.ad}
        </button>
      ))}
    </nav>
  );
}
