/** Otomatik pilot bar visibility: shown by default, only an explicit stored '0' hides it. */
export const PILOT_STORAGE_KEY = 'ff_show_pilot';

export function readShowPilot(storage: Pick<Storage, 'getItem'>): boolean {
  try {
    return storage.getItem(PILOT_STORAGE_KEY) !== '0';
  } catch {
    return true;
  }
}

export const pilotToggleLabel = (shown: boolean): string => (shown ? 'Otomatik pilot ▴' : 'Otomatik pilot ▾');
