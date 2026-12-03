import type { JSX } from 'react';

export type StudyoSayfa = 'pano' | 'projeler' | 'kurulum';

export function UstGezinme({
  aktifSayfa,
  filmAcik,
  onSayfaSec,
}: {
  aktifSayfa: StudyoSayfa;
  filmAcik: boolean;
  onSayfaSec: (sayfa: StudyoSayfa) => void;
}): JSX.Element {
  const sekmeler: { id: StudyoSayfa; etiket: string }[] = [
    { id: 'pano', etiket: 'Pano' },
    { id: 'projeler', etiket: 'Projeler' },
    { id: 'kurulum', etiket: 'Kurulum' },
  ];
  return (
    <nav className="ust-gezinme" aria-label="Ana gezinme">
      {sekmeler.map((s) => {
        const aktif = !filmAcik && aktifSayfa === s.id;
        return (
          <button
            key={s.id}
            type="button"
            className={`nav-sekme${aktif ? ' aktif' : ''}`}
            aria-current={aktif ? 'page' : undefined}
            onClick={() => onSayfaSec(s.id)}
          >
            {s.etiket}
          </button>
        );
      })}
    </nav>
  );
}
