import { useCallback, useState } from 'react';

/** Seçili id'yi tutar; id listeden düşerse ilk id'ye (boşsa null'a) döner. */
export function usePlanSecimi(idler: string[], ilk?: string | null) {
  const [istenen, setIstenen] = useState<string | null>(ilk ?? null);
  const secili = istenen !== null && idler.includes(istenen) ? istenen : (idler[0] ?? null);
  const sec = useCallback((id: string) => setIstenen(id), []);
  return { secili, sec };
}
