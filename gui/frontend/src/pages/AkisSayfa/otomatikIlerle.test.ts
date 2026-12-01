import { describe, expect, it } from 'vitest';
import type { AkisSayfa, SayfaAdim } from '../../lib/akisSayfa';
import { sonrakiSecim } from './otomatikIlerle';

const adim = (id: string, ek: Partial<SayfaAdim> = {}): SayfaAdim => ({
  id, ad: `Ad ${id}`, aciklama: '', durum: 'sirada', ozet: '', bagli_adimlar: [], sert_kapi: false,
  kilit: 'sirali', hedef: null, eylem: null, onay: false, ...ek,
});
const sayfa = (simdi: string | null): AkisSayfa => ({
  adimlar: [adim('a'), adim('b'), adim('c'), adim('kapilar', { sert_kapi: true })],
  simdi, toplam: 4, yapilan: 0, kilit: { tumu_acik: false, kayitlar: [] }, sonraki_ekran: { sekme: 'storyboard', ad: 'Niyet ve storyboard' },
});
const YOK = { secilecek: null, ileti: null };

describe('sonrakiSecim', () => {
  it('eylem sonrası, seçili eski şimdi, yeni şimdi başka: geçer', () => {
    expect(sonrakiSecim(sayfa('a'), sayfa('b'), 'a', true)).toEqual({ secilecek: 'b', ileti: 'Sıradaki adıma geçildi: Ad b' });
  });
  it('seçili başka adım: kalır', () => {
    expect(sonrakiSecim(sayfa('a'), sayfa('b'), 'c', true)).toEqual(YOK);
  });
  it('eylem sonrası değil: kalır', () => {
    expect(sonrakiSecim(sayfa('a'), sayfa('b'), 'a', false)).toEqual(YOK);
  });
  it('yeni şimdi aynı: kalır', () => {
    expect(sonrakiSecim(sayfa('a'), sayfa('a'), 'a', true)).toEqual(YOK);
  });
  it('önceki yok: kalır', () => {
    expect(sonrakiSecim(null, sayfa('b'), 'a', true)).toEqual(YOK);
  });
  it('hepsi yapıldı: seçilecek yok, "Tüm adımlar tamam."', () => {
    expect(sonrakiSecim(sayfa('kapilar'), sayfa(null), 'kapilar', true)).toEqual({ secilecek: null, ileti: 'Tüm adımlar tamam.' });
  });
  it('yeni şimdi sert kapı adımı seçilir (yalnız seçim, istek yok)', () => {
    expect(sonrakiSecim(sayfa('c'), sayfa('kapilar'), 'c', true)).toEqual({ secilecek: 'kapilar', ileti: 'Sıradaki adıma geçildi: Ad kapilar' });
  });
});
