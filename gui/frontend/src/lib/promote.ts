import { apiFetch } from '../api';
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

export interface PromoteResult { eklenen: unknown[]; atlanan: unknown[]; yazildi: boolean; yedek?: string }

/** Senaryo önerilerini continuity.json'a sunucuda, yedekli ve atomik terfi ettirir (zaten kayıtlı olan atlanır). */
export function terfiEt(slug: string, body: PromoteBody): Promise<PromoteResult> {
  return apiFetch<PromoteResult>(`/api/projects/${slug}/story/promote-suggestions`, { method: 'POST', body: JSON.stringify(body) });
}
