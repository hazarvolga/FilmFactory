import { useState } from 'react';
import { apiFetch } from '../../api';
import type { StoryboardData } from '../../types';

type Gecis = 'otomatik' | 'kesme' | 'dissolve';

const SECENEKLER: { id: Gecis; etiket: string; ipucu: string }[] = [
  { id: 'otomatik', etiket: 'Otomatik', ipucu: 'Kare benzerliğiyle eşleştirir; sert atlamada yumuşak geçiş ekler.' },
  { id: 'kesme', etiket: 'Kesme', ipucu: 'Gerçek kesme: kırpma ve geçiş eklenmez, süre korunur.' },
  { id: 'dissolve', etiket: 'Yumuşak geçiş', ipucu: '0,25 sn çapraz geçiş; kırpma yapılmaz.' },
];

interface Props {
  slug: string;
  shotId: string;
  /** shotlist `gecis` alanı ("kesme" | "dissolve" | boş = otomatik). */
  gecis?: string;
  notify: (msg: string) => void;
  onUpdated: (sb: StoryboardData) => void;
}

/** Planın ÖNCEKİ plana geçişi (ilk planda gösterilmez): GUI -> PATCH /shots/{id}/meta -> shotlist `gecis` -> kurgu. */
export function ShotGecisSecici({ slug, shotId, gecis = '', notify, onUpdated }: Props) {
  const [kaydediliyor, setKaydediliyor] = useState(false);
  const simdi: Gecis = gecis === 'kesme' || gecis === 'dissolve' ? gecis : 'otomatik';

  const sec = async (yeni: Gecis) => {
    if (yeni === simdi || kaydediliyor) return;
    setKaydediliyor(true);
    try {
      const res = await apiFetch<{ storyboard: StoryboardData }>(`/api/projects/${slug}/shots/${shotId}/meta`, {
        method: 'PATCH',
        body: JSON.stringify({ gecis: yeni }),
      });
      onUpdated(res.storyboard);
      notify(`${shotId} önceki plana geçişi: ${SECENEKLER.find((s) => s.id === yeni)?.etiket.toLowerCase()}.`);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Geçiş kaydedilemedi');
    } finally {
      setKaydediliyor(false);
    }
  };

  return (
    <div className="gecis-secici">
      <span className="hint" id={`gecis-${shotId}`}>Önceki plana geçiş</span>
      <div className="engine-seg" role="group" aria-label={`${shotId} önceki plana geçiş`}>
        {SECENEKLER.map((s) => (
          <button key={s.id} type="button" className={`engine-btn ${simdi === s.id ? 'on' : ''}`} disabled={kaydediliyor}
            aria-pressed={simdi === s.id} title={s.ipucu} onClick={() => { void sec(s.id); }}>
            {s.etiket}
          </button>
        ))}
      </div>
    </div>
  );
}
