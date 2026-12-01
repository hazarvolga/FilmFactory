import type { GuiStage } from '../types';

/** Each workspace tab shows one stage of the skill's director line; the tab number is its position. */
export const TAB_STAGES: Record<string, string[]> = {
  brief: ['brief'],
  mimari: ['mimari'],
  storyboard: ['storyboard'],
  besteci: ['besteci'],
  ses: ['ses'],
  cekim: ['cekim'],
  dailies: ['dailies'],
  kurgu: ['kurgu'],
  master: ['master'],
  lisans: ['lisans'],
};

export type TabStatus = 'done' | 'next' | 'wait' | 'skip' | 'unknown';

export interface TabInfo {
  status: TabStatus;
  label: string;
  meta: string;
}

/** Sunucu verisi doğrulanmaz: durumu eksik ya da metin olmayan evre "bekliyor" sayılır. */
const norm = (s: unknown): TabStatus => {
  const v = String(s ?? '').toUpperCase();
  if (v === 'TAMAM') return 'done';
  if (v === 'SIRADAKI') return 'next';
  if (v === 'ATLANDI') return 'skip';
  return 'wait';
};

export const STATUS_TEXT: Record<TabStatus, string> = {
  done: 'Tamam', next: 'Sıradaki', wait: 'Bekliyor', skip: 'Atlandı', unknown: '',
};

/** One status per tab: all done = done; any in progress or part done = next; all skipped = skipped; else waiting. */
export function tabInfo(tabId: string, stages: GuiStage[] | undefined): TabInfo {
  const ids = TAB_STAGES[tabId] || [tabId];
  const found = ids.map((id) => stages?.find((s) => s.id === id)).filter((s): s is GuiStage => !!s);
  if (!found.length) return { status: 'unknown', label: '', meta: '' };
  const st = found.map((s) => norm(s.status));
  let status: TabStatus = 'wait';
  if (st.every((s) => s === 'done')) status = 'done';
  else if (st.every((s) => s === 'skip')) status = 'skip';
  else if (st.includes('next') || st.includes('done')) status = 'next';
  return { status, label: STATUS_TEXT[status], meta: found.map((s) => s.meta).filter(Boolean).join(' · ') };
}
