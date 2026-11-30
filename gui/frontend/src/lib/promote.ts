import type { Suggestion } from './story';

export interface PromoteBody {
  adlar?: string[];
  tumu?: boolean;
}

/** Selected suggestion names, de-duplicated and trimmed; null when nothing is selected (the UI must not send a request then). */
export function buildPromoteBody(selected: Iterable<string>): PromoteBody | null {
  const adlar = [...new Set([...selected].map((a) => a.trim()).filter(Boolean))];
  return adlar.length > 0 ? { adlar } : null;
}

/** Explicit "promote everything": the backend only does that when tumu is true. */
export const PROMOTE_ALL_BODY: PromoteBody = { tumu: true };

export const suggestionKey = (s: Suggestion) => s.ad;
