import type { KeyboardEvent } from 'react';

/** Roving tabindex: grupta yalnız seçili sekme Tab ile ulaşılır; hiçbiri seçili değilse ilk sekme ulaşılabilir kalır. */
export function rovingTabIndex(secili: boolean, grupta_secili_var: boolean, ilk: boolean): 0 | -1 {
  return secili || (!grupta_secili_var && ilk) ? 0 : -1;
}

/**
 * `role="tablist"` kabuğuna `onKeyDown` olarak verilir (WAI-ARIA otomatik etkinleştirme):
 * ArrowRight/ArrowLeft bir sonraki/önceki, Home/End ilk/son sekmeye gider; odak taşınır ve sekme etkinleşir (tıklanır).
 * Devre dışı sekmeler atlanır, uçlarda sarılır.
 */
export function onTablistKeyDown(e: KeyboardEvent<HTMLElement>): void {
  if (!['ArrowRight', 'ArrowLeft', 'Home', 'End'].includes(e.key)) return;
  const tabs = Array.from(e.currentTarget.querySelectorAll<HTMLElement>('[role="tab"]')).filter((t) => !(t as HTMLButtonElement).disabled);
  const hedefIlk = (e.target as HTMLElement).closest<HTMLElement>('[role="tab"]');
  const simdi = hedefIlk ? tabs.indexOf(hedefIlk) : -1;
  if (!tabs.length || simdi < 0) return;
  const sonraki = e.key === 'Home' ? 0
    : e.key === 'End' ? tabs.length - 1
      : e.key === 'ArrowRight' ? (simdi + 1) % tabs.length
        : (simdi - 1 + tabs.length) % tabs.length;
  e.preventDefault();
  tabs[sonraki].focus();
  tabs[sonraki].click();
}
