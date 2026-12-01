import { describe, expect, it } from 'vitest';
import type { AkisSayfa } from '../../lib/akisSayfa';
import { birlesikAdimlar } from './adimModeli';
import { adimAdresi, adresHedefi, aracHedefi, kanonikAdres, VARSAYILAN_ADRES } from './adresHedefi';

const a = (id: string, durum: string, sekme: string) => ({
  id, ad: id, aciklama: '', durum, ozet: '', bagli_adimlar: [], sert_kapi: false, kilit: 'sirali', hedef: { sekme }, eylem: '', onay: false,
});
const sayfa = (simdi: string | null): AkisSayfa => ({
  adimlar: [a('temel', 'yapildi', 'brief'), a('anlatim', 'sirada', 'brief'), a('gorsel_kurallar', 'sirada', 'mimari'),
    a('kimlikler', 'sirada', 'mimari'), a('kapilar', 'sirada', 'brief')],
  simdi, toplam: 5, yapilan: 1, kilit: { tumu_acik: false, kayitlar: [] }, sonraki_ekran: { sekme: 'storyboard', ad: 'x' },
}) as unknown as AkisSayfa;
const hedef = (adres: string, p: AkisSayfa = sayfa('anlatim')) => adresHedefi(adres, birlesikAdimlar(p, undefined), p);

describe('adresHedefi', () => {
  it.each(['akis2', 'akis', ''])('varsayılan adres "%s" → null (ilk açık adım kuralı)', (adres) => {
    expect(hedef(adres)).toBeNull();
  });

  it.each(['storyboard', 'besteci', 'ses', 'cekim', 'dailies', 'kurgu', 'master', 'lisans'])('eski üretim sekmesi %s → uretim:%s', (s) => {
    expect(hedef(s)).toBe(`uretim:${s}`);
  });

  it('hazırlık adımı kimliği kendisine gider', () => {
    expect(hedef('kimlikler')).toBe('kimlikler');
    expect(hedef('temel')).toBe('temel');
  });

  it('birleşik kimlik (uretim:<sekme>) da kabul edilir', () => {
    expect(hedef('uretim:kurgu')).toBe('uretim:kurgu');
  });

  it('eski hazırlık sekmeleri brief/mimari pilot eşlemesini kullanır', () => {
    expect(hedef('brief', sayfa('anlatim'))).toBe('anlatim');
    expect(hedef('mimari', sayfa('anlatim'))).toBe('gorsel_kurallar');
    expect(hedef('mimari', sayfa('kimlikler'))).toBe('kimlikler');
  });

  it('bilinmeyen adres ve listede olmayan hazırlık kimliği null', () => {
    expect(hedef('bilinmeyen')).toBeNull();
    expect(hedef('senaryo')).toBeNull();
    expect(hedef('uretim:yok')).toBeNull();
  });
});

describe('adimAdresi ve kanonikAdres', () => {
  it('üretim adımı sekme adına, hazırlık adımı kendi kimliğine yazılır', () => {
    expect(adimAdresi('uretim:storyboard')).toBe('storyboard');
    expect(adimAdresi('gorsel_kurallar')).toBe('gorsel_kurallar');
  });

  it('hedef yoksa varsayılan adres akis2', () => {
    expect(VARSAYILAN_ADRES).toBe('akis2');
    expect(kanonikAdres(null)).toBe('akis2');
    expect(kanonikAdres('uretim:master')).toBe('master');
  });

  it('kanonik adres yeniden çözülünce aynı adıma döner (döngü yok)', () => {
    const p = sayfa('anlatim');
    for (const adim of birlesikAdimlar(p, undefined)) {
      expect(hedef(adimAdresi(adim.id), p)).toBe(adim.id);
    }
  });
});

describe('aracHedefi (gömülü araçlardaki "Brief\'e / Görsel dünyaya git" düğmeleri)', () => {
  const git = (sekme: 'brief' | 'mimari', p: AkisSayfa = sayfa('anlatim')) => aracHedefi(sekme, birlesikAdimlar(p, undefined), p);

  it('mimari: kimlik kabul edilecek yer, Kadro ve mekânlar (kimlikler) adımı', () => {
    expect(git('mimari', sayfa('gorsel_kurallar'))).toBe('kimlikler');
  });

  it('mimari: kimlikler adımı yoksa pilot eşlemesine düşer', () => {
    const p = { ...sayfa('anlatim'), adimlar: sayfa('anlatim').adimlar.filter((a) => a.id !== 'kimlikler') } as AkisSayfa;
    expect(git('mimari', p)).toBe('gorsel_kurallar');
  });

  it('brief: pilot eşlemesi (şimdiki ya da ilk bitmemiş brief adımı)', () => {
    expect(git('brief', sayfa('anlatim'))).toBe('anlatim');
    expect(git('brief', sayfa('gorsel_kurallar'))).toBe('anlatim');
  });
});
