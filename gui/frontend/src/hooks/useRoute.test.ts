import { afterEach, describe, expect, it } from 'vitest';
import { yazGorunum } from '../lib/akisGorunum';
import { parseHash, routeHash } from './useRoute';

afterEach(() => window.localStorage.clear());

describe('parseHash akış varsayılanı', () => {
  it('aşamasız film adresi tercih yokken akis2', () => {
    expect(parseHash('#/film/f')).toEqual({ page: 'film', slug: 'f', stage: 'akis2' });
  });

  it('tercih eski iken aşamasız adres akis', () => {
    yazGorunum('eski');
    expect(parseHash('#/film/f')).toEqual({ page: 'film', slug: 'f', stage: 'akis' });
  });

  it('açık aşama tercihten bağımsız aynen döner', () => {
    for (const tercih of ['yeni', 'eski'] as const) {
      yazGorunum(tercih);
      expect(parseHash('#/film/f/akis')).toEqual({ page: 'film', slug: 'f', stage: 'akis' });
      expect(parseHash('#/film/f/akis2')).toEqual({ page: 'film', slug: 'f', stage: 'akis2' });
      expect(parseHash('#/film/f/brief')).toEqual({ page: 'film', slug: 'f', stage: 'brief' });
    }
  });

  it('routeHash değişmez', () => {
    expect(routeHash({ page: 'film', slug: 'f', stage: 'akis2' })).toBe('#/film/f/akis2');
  });
});
