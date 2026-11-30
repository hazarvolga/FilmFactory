import { describe, expect, it } from 'vitest';
import { locationIds } from './continuityIds';

describe('locationIds', () => {
  it('sözlük anahtarlarını döndürür', () => {
    expect(locationIds('{"locations":{"galata_gece":{},"liman":"x"}}')).toEqual(['galata_gece', 'liman']);
  });
  it('liste biçimini destekler', () => {
    expect(locationIds('{"locations":["a",{"id":"b"}]}')).toEqual(['a', 'b']);
  });
  it('bozuk metinde boş liste', () => {
    expect(locationIds('{')).toEqual([]);
    expect(locationIds('{}')).toEqual([]);
  });
});
