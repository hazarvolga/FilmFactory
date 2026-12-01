import { useId } from 'react';

interface Props {
  planlar: string[];
  onSec: (planId: string, acan: HTMLElement | null) => void;
}

/** Adım başlığındaki plan seçici: bir plan seçilince çekmece açılır; odak kapanınca bu alana döner. */
export function PlanSecici({ planlar, onSec }: Props) {
  const id = useId();
  if (planlar.length === 0) return null;
  return (
    <span className="akis-plan-secici">
      <label htmlFor={id}>Plan aç</label>
      <select id={id} value="" onChange={(e) => { if (e.target.value) onSec(e.target.value, e.currentTarget); }}>
        <option value="">Plan seçin…</option>
        {planlar.map((p) => <option key={p} value={p}>{p}</option>)}
      </select>
    </span>
  );
}
