import { describe, expect, it } from 'vitest';
import type { KolonSatiri } from './kolonTipleri';
import { ozetMetni } from './ozetMetni';

const satir = (id: string, etiket: string, deger?: string, ek: Partial<KolonSatiri> = {}): KolonSatiri => ({ id, etiket, deger, ...ek });

describe('ozetMetni: daraltılmış yan kolon özeti tekrarsız', () => {
  it('özeti olan adım satırında durum sözcüğü yazılmaz; özet adla başlıyorsa ad tekrar edilmez', () => {
    expect(ozetMetni([satir('sahneler', 'Sinopsis', 'Sizden bekleniyor · Sinopsis taslağı onayınızı bekliyor')], 'Senaryo'))
      .toBe('Sinopsis taslağı onayınızı bekliyor');
  });

  it('başlıkla aynı adlı satırda ad düşer ("Senaryo · Senaryo Sırada" olmaz)', () => {
    expect(ozetMetni([satir('senaryo', 'Senaryo', 'Sırada · Henüz yok')], 'Senaryo')).toBe('Henüz yok');
    expect(ozetMetni([satir('senaryo', 'Senaryo', 'Sırada')], 'Senaryo')).toBe('Sırada');
  });

  it('özet adla başlamıyorsa "Ad: özet"; özeti yoksa "Ad durum"', () => {
    expect(ozetMetni([satir('gorsel_kurallar', 'Ton ve stil', 'Sırada · Şablon kurallar, film için belirlenmedi')], '4 Süreklilik için'))
      .toBe('Ton ve stil: Şablon kurallar, film için belirlenmedi');
    expect(ozetMetni([satir('kimlikler', 'Kadro ve mekânlar', 'Sırada')], '4 Süreklilik için')).toBe('Kadro ve mekânlar Sırada');
  });

  it('durum önekli olmayan satırlar eskisi gibi: "etiket değer", değer etiketle başlıyorsa yalnız değer', () => {
    expect(ozetMetni([satir('look', 'Look DNA', 'kilitli değil')], 'x')).toBe('Look DNA kilitli değil');
    expect(ozetMetni([satir('baslik', 'Başlık', 'Başlık yok')], 'x')).toBe('Başlık yok');
    expect(ozetMetni([satir('a', 'Yalnız etiket')], 'x')).toBe('Yalnız etiket');
  });

  it('satırın kendi `ozet` alanı önceliklidir; ilk üç satır, fazlası "+n"; satır yoksa null', () => {
    const s = [satir('a', 'A', 'Yapıldı · 1', { ozet: 'özel' }), satir('b', 'B', 'x'), satir('c', 'C', 'y'), satir('d', 'D', 'z'), satir('e', 'E', 'w')];
    expect(ozetMetni(s, 'K')).toBe('özel · B x · C y · +2');
    expect(ozetMetni([], 'K')).toBeNull();
  });

  it('Look ekranının iki özeti (ekran görüntüsündeki tekrarlar)', () => {
    const sol = [satir('senaryo', 'Senaryo', 'Sırada · Henüz yok'), satir('sahneler', 'Sinopsis', 'Sizden bekleniyor · Sinopsis taslağı onayınızı bekliyor')];
    expect(ozetMetni(sol, 'Senaryo')).toBe('Henüz yok · Sinopsis taslağı onayınızı bekliyor');
    const sag = [satir('gorsel_kurallar', 'Ton ve stil', 'Sırada · Şablon kurallar, film için belirlenmedi'), satir('look', 'Look DNA', 'kilitli değil')];
    expect(ozetMetni(sag, '4 Süreklilik için')).toBe('Ton ve stil: Şablon kurallar, film için belirlenmedi · Look DNA kilitli değil');
  });
});
