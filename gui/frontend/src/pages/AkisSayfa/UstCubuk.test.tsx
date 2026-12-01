import { describe, expect, it } from 'vitest';
import type { ProjectState } from '../../types';
import { filmBicimi } from './UstCubuk';

const durum = (ek: object) => ek as unknown as ProjectState;

describe('filmBicimi', () => {
  it('en-boy ve fps varsa ikisini birleştirir', () => {
    expect(filmBicimi(durum({ aspect: '16:9', fps: 24 }))).toBe('16:9 · 24 fps');
  });

  it('eksik alan "undefined" yazdırmaz; yalnız tanımlı parçalar birleşir', () => {
    expect(filmBicimi(durum({ aspect: '21:9' }))).toBe('21:9');
    expect(filmBicimi(durum({ fps: 25 }))).toBe('25 fps');
  });

  it('hiçbir parça yoksa ya da durum yoksa null', () => {
    expect(filmBicimi(durum({}))).toBeNull();
    expect(filmBicimi(null)).toBeNull();
    expect(filmBicimi(undefined)).toBeNull();
  });
});
