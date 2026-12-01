import { describe, expect, it } from 'vitest';
import { udYap } from './testVerisi';
import { uretimDurumuDogrula } from './udDogrula';

describe('uretimDurumuDogrula', () => {
  it('geçerli yanıt aynen döner', () => {
    const u = udYap();
    expect(uretimDurumuDogrula(u)).toBe(u);
  });
  it.each([[null], [undefined], ['metin'], [{}], [{ adimlar: [], simdi: 'x' }], [{ muzik_modu: 'baska', hatalar: [] }], [{ muzik_modu: 'music_first' }]])(
    'tanınmayan yanıt null (bilinmiyor): %j', (x) => {
      expect(uretimDurumuDogrula(x)).toBeNull();
    });
});
