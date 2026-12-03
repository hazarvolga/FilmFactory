import { describe, expect, it } from 'vitest';
import type { OmurgaAdim } from '../api';
import { akisGruplari, kilitDurumu } from './akis';

const EKRANLAR: Record<string, string> = {
  '1': 'Başlangıç', '2': 'Hikâye', '3': 'Look', '4': 'Kimlikler', '5': 'Storyboard', '6': 'Animatik',
  '7': 'Çekim', '8': 'Dailies', '9': 'Kurgu', '10': 'Skor ve ses', '11': 'Master', '12': 'Teslim',
};

const adim = (id: string, ad: string, ekran: number, durum: string, neden?: string): OmurgaAdim => ({
  id, ad, ekran, durum, ...(neden ? { neden } : {}),
});

describe('akisGruplari', () => {
  it('üç grup ve on ekran adını doğru sıralar', () => {
    const g = akisGruplari([], EKRANLAR);
    expect(g.map((x) => x.ad)).toEqual(['Hazırlık', 'Prodüksiyon', 'Post ve teslim']);
    expect(g[0].satirlar.map((s) => s.ad)).toEqual(['Başlangıç', 'Hikâye', 'Storyboard', 'Animatik']);
    expect(g[1].satirlar.map((s) => s.ad)).toEqual(['Çekim', 'Dailies', 'Kurgu']);
    expect(g[2].satirlar.map((s) => s.ad)).toEqual(['Skor ve ses', 'Master', 'Teslim']);
  });

  it('Look ve Kimlikler adımları Hikâye satırına katılır', () => {
    const adimlar = [
      adim('a', 'Brief', 1, 'gecti'),
      adim('b', 'Hikâye yaz', 2, 'gecti'),
      adim('c', 'Look kilidi', 3, 'bekliyor'),
      adim('d', 'Kimlik', 4, 'bekliyor'),
    ];
    const g = akisGruplari(adimlar, EKRANLAR);
    const adlar = g.flatMap((x) => x.satirlar.map((s) => s.ad));
    expect(adlar).not.toContain('Look');
    expect(adlar).not.toContain('Kimlikler');
    const hikaye = g[0].satirlar.find((s) => s.ad === 'Hikâye')!;
    expect(hikaye.durum).toBe('simdi');
    expect(hikaye.ozet).toBe('1 / 3 adım');
  });

  it('bayat adım satırı bayat olur', () => {
    const adimlar = [adim('a', 'Brief', 1, 'gecti'), adim('b', 'Hikâye yaz', 2, 'bayat', 'Brief değişti')];
    const hikaye = akisGruplari(adimlar, EKRANLAR)[0].satirlar.find((s) => s.ad === 'Hikâye')!;
    expect(hikaye.durum).toBe('bayat');
    expect(hikaye.ozet).toBe('Brief değişti');
  });

  it('adimlar boşken üç grup boş satırla döner ve çökmez', () => {
    const g = akisGruplari([], EKRANLAR);
    expect(g.every((x) => x.satirlar.every((s) => s.durum === 'bekliyor'))).toBe(true);
    expect(akisGruplari([], {}).map((x) => x.satirlar.length)).toEqual([0, 0, 0]);
  });

  it('ilk bitmemiş satır simdi, sonrakiler bekliyor, tamamlananlar bitti olur', () => {
    const adimlar = [adim('a', 'Brief', 1, 'gecti'), adim('b', 'Hikâye yaz', 2, 'bekliyor'), adim('c', 'SB', 5, 'bekliyor')];
    const s = akisGruplari(adimlar, EKRANLAR)[0].satirlar;
    expect(s.map((x) => x.durum)).toEqual(['bitti', 'simdi', 'bekliyor', 'bekliyor']);
  });
});

describe('kilitDurumu', () => {
  it('k1 gecti ise onProduksiyon onayli', () => {
    expect(kilitDurumu([adim('k1', 'Kilit 1', 6, 'gecti')]).onProduksiyon).toBe('onayli');
    expect(kilitDurumu([adim('k1', 'Kilit 1', 6, 'onayli')]).onProduksiyon).toBe('onayli');
  });

  it('k1 beklerken acik', () => {
    expect(kilitDurumu([adim('k1', 'Kilit 1', 6, 'bekliyor')]).onProduksiyon).toBe('acik');
  });

  it('k2 yoksa goruntu bilinmiyor, boş listede ikisi de bilinmiyor', () => {
    expect(kilitDurumu([adim('k1', 'Kilit 1', 6, 'gecti')]).goruntu).toBe('bilinmiyor');
    expect(kilitDurumu([])).toEqual({ onProduksiyon: 'bilinmiyor', goruntu: 'bilinmiyor' });
  });
});
