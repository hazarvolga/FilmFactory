import { describe, expect, it } from 'vitest';
import type { AkisSayfa } from '../../lib/akisSayfa';
import type { BirlesikAdim } from './adimModeli';
import { altCubukHedefleri } from './altCubukHedefleri';

const h = (id: string) => ({ id, ad: id.toUpperCase(), faz: 'hazirlik', sira: 0 }) as BirlesikAdim;
const u = (id: string, durum: string) => ({ id: `uretim:${id}`, ad: id, faz: 'uretim', sira: 0, uretim: { sekme: id, durum } }) as unknown as BirlesikAdim;
const ADIMLAR = [h('temel'), h('kapilar'), u('storyboard', 'tamam'), u('ses', 'siradaki')];

describe('altCubukHedefleri', () => {
  it('önceki/sonraki; hazırlık simdi\'si dönüş hedefi', () => {
    const veri = { adimlar: [{ id: 'temel', ad: 'TEMEL' }], simdi: 'temel' } as unknown as AkisSayfa;
    const r = altCubukHedefleri(ADIMLAR, veri, 2);
    expect(r.onceki?.id).toBe('kapilar');
    expect(r.sonraki?.id).toBe('uretim:ses');
    expect(r.donus).toEqual({ id: 'temel', ad: 'TEMEL', sirada: false });
    expect(r.ana).toBeNull();
  });

  it('rehber bitmiş: dönüş ilk sıradaki üretim adımı (sirada) ve ana eylem; seçiliyse dönüş yok', () => {
    const veri = { adimlar: [], simdi: null, sonraki_ekran: { sekme: 'storyboard', ad: 'Storyboard' } } as unknown as AkisSayfa;
    expect(altCubukHedefleri(ADIMLAR, veri, 0).donus).toEqual({ id: 'uretim:ses', ad: 'ses', sirada: true });
    expect(altCubukHedefleri(ADIMLAR, veri, 0).ana).toEqual({ id: 'uretim:storyboard', ad: 'Storyboard', etiket: 'Storyboard' });
    expect(altCubukHedefleri(ADIMLAR, veri, 3).donus).toBeNull();
  });
});
