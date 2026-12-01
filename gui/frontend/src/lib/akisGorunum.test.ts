import { describe, expect, it, vi } from 'vitest';
import { okuGorunum, varsayilanAkisAsamasi, yazGorunum } from './akisGorunum';

const depo = (deger: string | null) => ({ getItem: vi.fn(() => deger) });
const bozuk = { getItem: () => { throw new Error('erişim yok'); }, setItem: () => { throw new Error('dolu'); } };

describe('akış görünüm tercihi', () => {
  it('boş depoda yeni, "eski" değerinde eski, tanımsız değerde yeni', () => {
    expect(okuGorunum(depo(null))).toBe('yeni');
    expect(okuGorunum(depo('eski'))).toBe('eski');
    expect(okuGorunum(depo('yeni'))).toBe('yeni');
    expect(okuGorunum(depo('garip'))).toBe('yeni');
  });

  it('anahtar filmfactory.akisGorunum', () => {
    const d = depo(null);
    okuGorunum(d);
    expect(d.getItem).toHaveBeenCalledWith('filmfactory.akisGorunum');
    const yaz = { setItem: vi.fn() };
    yazGorunum('eski', yaz);
    expect(yaz.setItem).toHaveBeenCalledWith('filmfactory.akisGorunum', 'eski');
  });

  it('depo hataları yutulur', () => {
    expect(okuGorunum(bozuk)).toBe('yeni');
    expect(() => yazGorunum('eski', bozuk)).not.toThrow();
    expect(varsayilanAkisAsamasi(bozuk)).toBe('akis2');
  });

  it('varsayılan aşama tercihe göre', () => {
    expect(varsayilanAkisAsamasi(depo(null))).toBe('akis2');
    expect(varsayilanAkisAsamasi(depo('eski'))).toBe('akis');
  });

  it('varsayılan depo olarak localStorage kullanılır', () => {
    window.localStorage.clear();
    expect(okuGorunum()).toBe('yeni');
    yazGorunum('eski');
    expect(okuGorunum()).toBe('eski');
    window.localStorage.clear();
  });
});
