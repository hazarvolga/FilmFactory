import { describe, expect, it } from 'vitest';
import { PILOT_STORAGE_KEY, pilotToggleLabel, readShowPilot } from './pilotPref';

const store = (value: string | null) => ({ getItem: (k: string) => (k === PILOT_STORAGE_KEY ? value : null) });

describe('pilotPref', () => {
  it('is visible by default (nothing stored)', () => {
    expect(readShowPilot(store(null))).toBe(true);
  });
  it('only an explicit 0 hides it', () => {
    expect(readShowPilot(store('0'))).toBe(false);
    expect(readShowPilot(store('1'))).toBe(true);
    expect(readShowPilot(store('garip'))).toBe(true);
  });
  it('is visible when storage is unavailable', () => {
    expect(readShowPilot({ getItem: () => { throw new Error('blocked'); } })).toBe(true);
  });
  it('labels the toggle as Otomatik pilot', () => {
    expect(pilotToggleLabel(true)).toBe('Otomatik pilot ▴');
    expect(pilotToggleLabel(false)).toBe('Otomatik pilot ▾');
  });
});
