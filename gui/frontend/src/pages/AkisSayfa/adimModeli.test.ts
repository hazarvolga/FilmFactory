import { describe, expect, it } from 'vitest';
import type { AkisSayfa, SayfaAdim } from '../../lib/akisSayfa';
import { STATUS_TEXT } from '../../lib/stages';
import type { GuiStage } from '../../types';
import { birlesikAdimlar, ilkAcikAdim, URETIM_SEKMELERI } from './adimModeli';

const HAZIRLIK_KIMLIKLERI = ['a1', 'a2', 'a3', 'a4', 'a5', 'a6', 'a7', 'a8'];

function adim(id: string, durum: SayfaAdim['durum'] = 'sirada'): SayfaAdim {
  return { id, ad: `Ad ${id}`, aciklama: '', durum, ozet: '', bagli_adimlar: [], sert_kapi: false, kilit: 'sirali', hedef: null, eylem: null, onay: null };
}

function sayfa(simdi: string | null = null): AkisSayfa {
  return {
    adimlar: HAZIRLIK_KIMLIKLERI.map((id) => adim(id)),
    simdi, toplam: 8, yapilan: 0,
    kilit: { tumu_acik: false, kayitlar: [] },
    sonraki_ekran: { sekme: 'storyboard', ad: 'Niyet & Storyboard' },
  };
}

function evre(id: string, status: string, meta = ''): GuiStage {
  return { id, index: 0, name: id, status, meta };
}

function hepsi(status: string): GuiStage[] {
  return URETIM_SEKMELERI.map((s) => evre(s.id, status));
}

describe('URETIM_SEKMELERI', () => {
  it('kimlikler eski sekme adresleriyle, adlar eski sekme etiketleriyle aynıdır', () => {
    expect(URETIM_SEKMELERI.map((s) => s.id)).toEqual(['storyboard', 'besteci', 'ses', 'cekim', 'dailies', 'kurgu', 'master', 'lisans']);
    expect(URETIM_SEKMELERI.map((s) => s.ad)).toEqual(['Niyet & Storyboard', 'Müzik', 'Ses & Miks', 'Çekim', 'Dailies', 'Kurgu', '4K Master', 'Lisans']);
  });
});

describe('birlesikAdimlar', () => {
  it('8 hazırlık + 8 üretim adımı üretir, sıra 1 tabanlıdır', () => {
    const l = birlesikAdimlar(sayfa(), hepsi('BEKLIYOR'));
    expect(l).toHaveLength(16);
    expect(l.map((a) => a.sira)).toEqual(Array.from({ length: 16 }, (_, i) => i + 1));
    expect(l.slice(0, 8).every((a) => a.faz === 'hazirlik')).toBe(true);
    expect(l.slice(8).every((a) => a.faz === 'uretim')).toBe(true);
  });

  it('hazırlık adımı kimlikleri ve nesneleri değişmez', () => {
    const s = sayfa();
    const l = birlesikAdimlar(s, undefined);
    expect(l.slice(0, 8).map((a) => a.id)).toEqual(HAZIRLIK_KIMLIKLERI);
    expect(l[0].hazirlik).toBe(s.adimlar[0]);
    expect(l[0].ad).toBe('Ad a1');
    expect(l[0].uretim).toBeUndefined();
  });

  it('üretim kimliği uretim:<sekme> biçimindedir', () => {
    const l = birlesikAdimlar(sayfa(), undefined);
    expect(l[8].id).toBe('uretim:storyboard');
    expect(l[15].id).toBe('uretim:lisans');
    expect(l[8].ad).toBe('Niyet & Storyboard');
    expect(l[8].uretim?.sekme).toBe('storyboard');
    expect(l[8].hazirlik).toBeUndefined();
  });

  it('gui_stages yokken üretim adımları bilinmiyor olur', () => {
    const l = birlesikAdimlar(sayfa(), undefined);
    for (const a of l.slice(8)) {
      expect(a.uretim?.durum).toBe('bilinmiyor');
      expect(a.uretim?.etiket).toBe('');
      expect(a.uretim?.ozet).toBe('');
    }
  });

  it('durumları eşler, etiket STATUS_TEXT ile aynıdır, özet meta olur', () => {
    const l = birlesikAdimlar(sayfa(), [
      evre('storyboard', 'TAMAM', 'üç plan'),
      evre('besteci', 'SIRADAKI'),
      evre('ses', 'BEKLIYOR'),
      evre('cekim', 'ATLANDI'),
    ]);
    const u = (id: string) => l.find((a) => a.id === `uretim:${id}`)?.uretim;
    expect(u('storyboard')).toMatchObject({ durum: 'tamam', etiket: STATUS_TEXT.done, ozet: 'üç plan' });
    expect(u('besteci')).toMatchObject({ durum: 'siradaki', etiket: STATUS_TEXT.next });
    expect(u('ses')).toMatchObject({ durum: 'bekliyor', etiket: STATUS_TEXT.wait });
    expect(u('cekim')).toMatchObject({ durum: 'atlandi', etiket: STATUS_TEXT.skip });
    expect(u('dailies')?.durum).toBe('bilinmiyor');
  });

  it('girdiyi değiştirmez', () => {
    const s = sayfa();
    const kopya = JSON.stringify(s);
    birlesikAdimlar(s, hepsi('TAMAM'));
    expect(JSON.stringify(s)).toBe(kopya);
  });
});

describe('ilkAcikAdim', () => {
  it('hazırlıkta simdi varsa onu seçer', () => {
    const s = sayfa('a3');
    expect(ilkAcikAdim(birlesikAdimlar(s, hepsi('SIRADAKI')), s)).toBe('a3');
  });

  it('simdi yoksa ilk siradaki üretim adımını seçer', () => {
    const s = sayfa(null);
    const st = [evre('storyboard', 'TAMAM'), evre('besteci', 'TAMAM'), evre('ses', 'SIRADAKI'), evre('cekim', 'SIRADAKI')];
    expect(ilkAcikAdim(birlesikAdimlar(s, st), s)).toBe('uretim:ses');
  });

  it('siradaki yoksa ilk bekliyor adımını seçer', () => {
    const s = sayfa(null);
    const st = [evre('storyboard', 'TAMAM'), evre('besteci', 'BEKLIYOR')];
    expect(ilkAcikAdim(birlesikAdimlar(s, st), s)).toBe('uretim:besteci');
  });

  it('hepsi tamamsa son adımı seçer', () => {
    const s = sayfa(null);
    expect(ilkAcikAdim(birlesikAdimlar(s, hepsi('TAMAM')), s)).toBe('uretim:lisans');
  });

  it('gui_stages yokken (üretim adımları bilinmiyor) rehber bitmişse ilk üretim adımını seçer, sonuncuyu değil', () => {
    const s = sayfa(null);
    expect(ilkAcikAdim(birlesikAdimlar(s, undefined), s)).toBe('uretim:storyboard');
    expect(ilkAcikAdim(birlesikAdimlar(s, []), s)).toBe('uretim:storyboard');
  });

  it('listede olmayan simdi bir sonraki kurala düşer', () => {
    const s = sayfa('yok-boyle-adim');
    const st = [evre('storyboard', 'TAMAM'), evre('besteci', 'SIRADAKI')];
    expect(ilkAcikAdim(birlesikAdimlar(s, st), s)).toBe('uretim:besteci');
    expect(ilkAcikAdim(birlesikAdimlar(s, undefined), s)).toBe('uretim:storyboard');
  });

  it('boş listede boş dize döner', () => {
    expect(ilkAcikAdim([], sayfa(null))).toBe('');
  });
});
