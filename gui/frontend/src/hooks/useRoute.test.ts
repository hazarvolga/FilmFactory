import { act, renderHook } from '@testing-library/react';
import { afterEach, describe, expect, it } from 'vitest';
import { parseHash, routeHash, useRoute } from './useRoute';

afterEach(() => {
  window.localStorage.clear();
  window.history.replaceState(null, '', '#');
});

describe('parseHash akış varsayılanı', () => {
  it('aşamasız film adresi akis2', () => {
    expect(parseHash('#/film/f')).toEqual({ page: 'film', slug: 'f', stage: 'akis2' });
  });

  it('eski görünüm tercihi (filmfactory.akisGorunum) artık okunmaz', () => {
    window.localStorage.setItem('filmfactory.akisGorunum', 'eski');
    expect(parseHash('#/film/f')).toEqual({ page: 'film', slug: 'f', stage: 'akis2' });
  });

  it('açık aşama aynen döner (yönlendirme akış sayfasında yapılır)', () => {
    expect(parseHash('#/film/f/akis')).toEqual({ page: 'film', slug: 'f', stage: 'akis' });
    expect(parseHash('#/film/f/akis2')).toEqual({ page: 'film', slug: 'f', stage: 'akis2' });
    expect(parseHash('#/film/f/brief')).toEqual({ page: 'film', slug: 'f', stage: 'brief' });
  });

  it('routeHash değişmez', () => {
    expect(routeHash({ page: 'film', slug: 'f', stage: 'akis2' })).toBe('#/film/f/akis2');
  });
});

describe('useRoute go', () => {
  it.each(['#/film/f', '#/film/f/'])('aşamasız %s adresini aynı filmde ve aynı geçmiş kaydında düzeltir', (hash) => {
    window.history.replaceState({ marker: 1 }, '', hash);
    const uzunluk = window.history.length;
    const { result } = renderHook(() => useRoute());
    expect(window.location.hash).toBe('#/film/f/akis2');
    expect(window.history.state).toEqual({ marker: 1 });
    expect(window.history.length).toBe(uzunluk);
    expect(result.current[0]).toEqual({ page: 'film', slug: 'f', stage: 'akis2' });
  });

  it('yerine: true geçmişe yeni kayıt eklemez, adresi değiştirir ve rotayı günceller', () => {
    window.history.replaceState(null, '', '#/film/f/akis');
    const { result } = renderHook(() => useRoute());
    const uzunluk = window.history.length;
    act(() => { result.current[1]({ page: 'film', slug: 'f', stage: 'akis2' }, { yerine: true }); });
    expect(window.location.hash).toBe('#/film/f/akis2');
    expect(window.history.length).toBe(uzunluk);
    expect(result.current[0]).toEqual({ page: 'film', slug: 'f', stage: 'akis2' });
  });
});

describe('parseHash: bozuk yüzde dizisi', () => {
  it('#/film/test%ZZ çökmez; çözülemeyen parça olduğu gibi kalır', () => {
    expect(() => parseHash('#/film/test%ZZ')).not.toThrow();
    expect(parseHash('#/film/test%ZZ')).toMatchObject({ page: 'film', slug: 'test%ZZ' });
    expect(parseHash('#/film/a%20b')).toMatchObject({ slug: 'a b' });
  });
});
