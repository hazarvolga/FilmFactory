import { describe, expect, it, vi } from 'vitest';
import { okuTema, yazTema } from './tema';

const depo = (deger: string | null) => ({ getItem: vi.fn(() => deger) });
const bozuk = { getItem: () => { throw new Error('erişim yok'); }, setItem: () => { throw new Error('dolu'); } };

describe('arayüz teması tercihi', () => {
  it('boş depoda yeni, yalnız "eski" değerinde eski', () => {
    expect(okuTema(depo(null))).toBe('yeni');
    expect(okuTema(depo('eski'))).toBe('eski');
    expect(okuTema(depo('yeni'))).toBe('yeni');
    expect(okuTema(depo('garip'))).toBe('yeni');
  });

  it('anahtar filmfactory.tema', () => {
    const d = depo(null);
    okuTema(d);
    expect(d.getItem).toHaveBeenCalledWith('filmfactory.tema');
    const yaz = { setItem: vi.fn() };
    yazTema('eski', yaz);
    expect(yaz.setItem).toHaveBeenCalledWith('filmfactory.tema', 'eski');
  });

  it('depo hataları yutulur', () => {
    expect(okuTema(bozuk)).toBe('yeni');
    expect(() => yazTema('eski', bozuk)).not.toThrow();
  });

  it('varsayılan depo olarak localStorage kullanılır', () => {
    window.localStorage.clear();
    expect(okuTema()).toBe('yeni');
    yazTema('eski');
    expect(okuTema()).toBe('eski');
    window.localStorage.clear();
  });
});
