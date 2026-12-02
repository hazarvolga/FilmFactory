import { describe, expect, it } from 'vitest';
import { adim13Etiketi, adimlar13, altAciklamasi, altEtiketi, kapsayan, sekansGosterilir } from './adim13';
import { birlesik, evreler, gercekSayfa, hAdim } from './testVerisi';

describe('adimlar13', () => {
  const b = birlesik(gercekSayfa(), evreler());
  const a13 = adimlar13(b);

  it('gerçek 8 hazırlık + 8 üretim: 14 öğe, no 1–12 sırası ve iki kapı', () => {
    expect(a13).toHaveLength(14);
    expect(a13.map((a) => a.id)).toEqual(['brief', 'senaryo', 'sureklilik', 'storyboard', 'animatik', 'kilit-1',
      'cekim', 'dailies', 'kurgu', 'kilit-2', 'skor', 'ses', 'master', 'teslim']);
    expect(a13.filter((a) => a.no !== null).map((a) => a.no)).toEqual([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]);
    expect(a13.filter((a) => a.kapi).map((a) => a.id)).toEqual(['kilit-1', 'kilit-2']);
    expect(a13.find((a) => a.id === 'kilit-1')?.faz).toBeNull();
  });

  it('alt adımlar spec §6.1 tablosundaki gibidir', () => {
    const alt = (id: string) => a13.find((a) => a.id === id)?.altlar;
    expect(alt('brief')).toEqual(['temel']);
    expect(alt('senaryo')).toEqual(['anlatim', 'sahneler', 'senaryo', 'gorsel_kurallar']);
    expect(alt('sureklilik')).toEqual(['kimlikler', 'gorsel_kimlik']);
    expect(alt('animatik')).toEqual(['uretim:besteci']);
    expect(alt('skor')).toEqual(['uretim:besteci']);
    expect(alt('teslim')).toEqual(['uretim:lisans']);
    expect(alt('kilit-1')).toEqual(['kapilar']);
    expect(alt('kilit-2')).toEqual([]);
  });

  it('Brief "Bölge ve lisans" alt sekmesi kapilar formunu bildirir, altlar\'a eklenmez', () => {
    expect(a13[0].bolgeAlti).toBe('kapilar');
    expect(a13[0].altlar).not.toContain('kapilar');
  });

  it('her birleşik kimlik bir kapsayana düşer (16/16)', () => {
    expect(b).toHaveLength(16);
    for (const x of b) expect(kapsayan(x.id, a13), x.id).not.toBeNull();
    expect(kapsayan('uretim:besteci', a13)?.id).toBe('animatik');
  });

  it('kapsanmayan hazırlık adımı (hedef brief) Geliştirme sonunda, mimari Ön prodüksiyon sonunda ayrı adım', () => {
    const s = gercekSayfa({}, null, [hAdim('deneme', 'Deneme', 'brief'), hAdim('yeni_m', 'Yeni M', 'mimari')]);
    const l = adimlar13(birlesik(s));
    const ids = l.map((a) => a.id);
    expect(ids.indexOf('deneme')).toBe(ids.indexOf('senaryo') + 1);
    expect(ids.indexOf('yeni_m')).toBe(ids.indexOf('animatik') + 1);
    expect(l.find((a) => a.id === 'deneme')).toMatchObject({ no: null, faz: 'gelistirme', altlar: ['deneme'] });
    for (const x of birlesik(s)) expect(kapsayan(x.id, l), x.id).not.toBeNull();
  });

  it('varsayılan alt: ilk bitmemiş hazırlık alt adımı, hepsi bittiyse ilki', () => {
    const l = adimlar13(birlesik(gercekSayfa({ temel: 'yapildi', anlatim: 'yapildi', senaryo: 'yapildi' })));
    expect(l[0].varsayilanAlt).toBe('temel');      // Brief'in tek alt adımı bitti: ilki (Bölge ve lisans alt adım değildir)
    expect(l[1].varsayilanAlt).toBe('sahneler');   // Senaryo: Anlatım bitti, ilk bitmemiş Sinopsis
    const bos = adimlar13(birlesik(gercekSayfa({ temel: 'yapildi' })));
    expect(bos[1].varsayilanAlt).toBe('anlatim'); // Anlatım yazılmadıysa Senaryo Anlatım'la açılır
  });

  it('alt adımı olmayan hazırlık adımı düşer, kapılar kalır', () => {
    const s = { ...gercekSayfa(), adimlar: gercekSayfa().adimlar.filter((a) => a.id !== 'kimlikler' && a.id !== 'gorsel_kimlik' && a.id !== 'kapilar') };
    const l = adimlar13(birlesik(s));
    expect(l.some((a) => a.id === 'sureklilik')).toBe(false);
    expect(l.find((a) => a.id === 'kilit-1')?.altlar).toEqual([]);
    expect(l[0].bolgeAlti).toBeNull();
  });

  it('etiket: "6 Çekim", kapılarda "KİLİT 1/2", numarasızda ad', () => {
    expect(adim13Etiketi(a13.find((a) => a.id === 'cekim')!)).toBe('6 Çekim');
    expect(adim13Etiketi(a13.find((a) => a.id === 'kilit-1')!)).toBe('KİLİT 1');
    expect(adim13Etiketi(a13.find((a) => a.id === 'kilit-2')!)).toBe('KİLİT 2');
    expect(adim13Etiketi({ id: 'x', no: null, ad: 'Deneme', kapi: false })).toBe('Deneme');
  });
});

describe('Senaryo adımı: Sinopsis etiketi ve Sekanslar alt sekmesi', () => {
  const a13 = adimlar13(birlesik(gercekSayfa(), evreler()));

  it('yalnız Senaryo adımında sekansAlti vardır; alt kimlikler (adres) değişmez', () => {
    expect(a13.find((a) => a.id === 'senaryo')?.sekansAlti).toBe(true);
    expect(a13.filter((a) => a.sekansAlti).map((a) => a.id)).toEqual(['senaryo']);
    expect(a13.find((a) => a.id === 'senaryo')?.altlar).toEqual(['anlatim', 'sahneler', 'senaryo', 'gorsel_kurallar']);
  });

  it('`sahneler` alt sekmesi ekranda "Sinopsis" olur, başka alt sekme adı değişmez', () => {
    expect(altEtiketi('sahneler', 'Sahneler')).toBe('Sinopsis');
    expect(altEtiketi('senaryo', 'Senaryo')).toBe('Senaryo');
    expect(altAciklamasi('sahneler')).toMatch(/sinopsis|özet/i);
    expect(altAciklamasi('senaryo')).toBeNull();
    expect(altAciklamasi(null)).toBeNull();
  });
});

describe('sekansGosterilir: kısa formatta Sekanslar sekmesi yok', () => {
  it('Fragman, Reklam, Klip ve Sosyal medya kısa formattır; Kısa film, Belgesel ve bilinmeyen tür gösterilir', () => {
    for (const t of ['Fragman', 'reklam', ' KLİP ', 'Sosyal  medya']) expect(sekansGosterilir(t)).toBe(false);
    for (const t of ['Kısa film', 'Belgesel', '', null, undefined]) expect(sekansGosterilir(t)).toBe(true);
  });

  it('sekans: false ile Senaryo adımında sekansAlti yok; alt adımlar aynı kalır', () => {
    const a = adimlar13(birlesik(gercekSayfa(), evreler()), { sekans: false }).find((x) => x.id === 'senaryo');
    expect(a?.sekansAlti).toBeUndefined();
    expect(a?.altlar).toEqual(['anlatim', 'sahneler', 'senaryo', 'gorsel_kurallar']);
  });
});
