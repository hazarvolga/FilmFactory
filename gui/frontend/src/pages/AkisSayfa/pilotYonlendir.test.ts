import { describe, expect, it } from 'vitest';
import type { AkisSayfa } from '../../lib/akisSayfa';
import { birlesikAdimlar } from './adimModeli';
import { pilotHedefi } from './pilotYonlendir';

const a = (id: string, durum: string, sekme: string) => ({
  id, ad: id, aciklama: '', durum, ozet: '', bagli_adimlar: [], sert_kapi: false, kilit: 'sirali', hedef: { sekme }, eylem: '', onay: false,
});
const sayfa = (simdi: string | null, durumlar: Record<string, string> = {}): AkisSayfa => ({
  adimlar: [a('temel', durumlar.temel ?? 'yapildi', 'brief'), a('anlatim', durumlar.anlatim ?? 'sirada', 'brief'),
    a('kurallar', durumlar.kurallar ?? 'sirada', 'mimari'), a('kimlik', durumlar.kimlik ?? 'sirada', 'mimari')],
  simdi, toplam: 4, yapilan: 1, kilit: { tumu_acik: false, kayitlar: [] }, sonraki_ekran: { sekme: 'storyboard', ad: 'x' },
}) as unknown as AkisSayfa;
const hedef = (s: string, p: AkisSayfa) => pilotHedefi(s, birlesikAdimlar(p, undefined), p);

describe('pilotHedefi', () => {
  it.each(['storyboard', 'besteci', 'ses', 'cekim', 'dailies', 'kurgu', 'master', 'lisans'])('üretim sekmesi %s → uretim:%s', (s) => {
    expect(hedef(s, sayfa('anlatim'))).toBe(`uretim:${s}`);
  });
  it('brief: şimdiki adım o sekmedeyse o', () => { expect(hedef('brief', sayfa('anlatim'))).toBe('anlatim'); });
  it('brief: şimdi başka sekmedeyse ilk bitmemiş brief adımı', () => { expect(hedef('brief', sayfa('kurallar'))).toBe('anlatim'); });
  it('brief: hepsi yapıldıysa ilk brief adımı', () => {
    expect(hedef('brief', sayfa(null, { temel: 'yapildi', anlatim: 'yapildi' }))).toBe('temel');
  });
  it('mimari: şimdi o sekmedeyse o', () => { expect(hedef('mimari', sayfa('kimlik'))).toBe('kimlik'); });
  it('mimari: şimdi brief adımıyken ilk bitmemiş mimari adımı', () => { expect(hedef('mimari', sayfa('anlatim'))).toBe('kurallar'); });
  it('akis/akis2: şimdiki adım ya da null', () => {
    expect(hedef('akis', sayfa('kimlik'))).toBe('kimlik');
    expect(hedef('akis2', sayfa(null))).toBeNull();
  });
  it('bilinmeyen sekme ve eşleşmeyen sekme null', () => {
    expect(hedef('bilinmiyor', sayfa('kimlik'))).toBeNull();
    expect(hedef('', sayfa('kimlik'))).toBeNull();
    const bos = { ...sayfa('x'), adimlar: [] } as AkisSayfa;
    expect(hedef('brief', bos)).toBeNull();
  });
});
