import { describe, expect, it } from 'vitest';
import { hikayeBaglamSatiri, temelBayatMi } from './hikayeAdim';
import type { Story } from './story';

describe('hikayeBaglamSatiri', () => {
  it('tür, süre ve en-boyu tek satırda verir; boş parçaları atlar', () => {
    const md = ['# Brief: T', '', '- Tür: Fragman', '- Süre hedefi: 2 dk', '- Platform ve en-boy oranı: Sinema 21:9'].join('\n');
    expect(hikayeBaglamSatiri(md, '')).toBe('Tür: Fragman · 120 sn · 21:9');
    expect(hikayeBaglamSatiri('# Brief: T\n', '16:9')).toBe('Tür: Kısa film · 16:9');
  });
});

describe('temelBayatMi', () => {
  it('yalnız iki özet de varsa ve farklıysa bayat', () => {
    expect(temelBayatMi({ temel_hash: 'a', temel_kaynak: 'b' } as Story)).toBe(true);
    expect(temelBayatMi({ temel_hash: 'a', temel_kaynak: 'a' } as Story)).toBe(false);
    expect(temelBayatMi({ temel_hash: 'a' } as Story)).toBe(false);
    expect(temelBayatMi(null)).toBe(false);
  });
});
