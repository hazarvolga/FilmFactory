import { describe, expect, it } from 'vitest';
import { parseBrief } from '../../lib/brief';
import { degerleriYaz, oneriPlani, taslakUygula } from './briefTaslak';

const BRIEF = [
  '# Brief',
  '- **Amaç:** Gece filmi',
  '- **Ton / duygu:**',
  '- **Yasaklar:**',
  '- **Zorunlu içerik:** marka logosu',
  '- **Gösterim bölgesi:**',
].join('\n');

const deger = (md: string, key: string) => parseBrief(md).find((r) => r.key === key)?.value ?? '';

describe('briefTaslak', () => {
  it('taslak yalnız boş alanları doldurur, yasaklar eşlemesini ve bölge dışlamasını uygular', () => {
    const { md, anahtarlar } = taslakUygula(BRIEF, {
      amac: 'Başka amaç', ton: 'sakin', yasaklar: 'insan figürü', zorunlu: 'jenerik', bolge: 'DE',
    });
    expect(anahtarlar).toEqual(['ton', 'yasak']);
    expect(deger(md, 'amac')).toBe('Gece filmi');
    expect(deger(md, 'ton')).toBe('sakin');
    expect(deger(md, 'yasak')).toBe('insan figürü');
    expect(deger(md, 'zorunlu')).toBe('marka logosu');
    expect(deger(md, 'bolge')).toBe('');
  });

  it('öneri planı elle yazılmış alanı çakışma sayar, işaretli alanı ezer, eksik ton satırını ekler', () => {
    const md = BRIEF.replace('- **Ton / duygu:**\n', '');
    const plan = oneriPlani(md, { ton: 'gergin', zorunlu: 'jenerik', yasak: 'logo' }, new Set());
    expect(plan.doldur).toEqual({ ton: 'gergin', yasak: 'logo' });
    expect(plan.cakismalar).toEqual([{ anahtar: 'zorunlu', etiket: 'Zorunlu içerik', mevcut: 'marka logosu', onerilen: 'jenerik' }]);
    const isaretli = oneriPlani(md, { zorunlu: 'jenerik' }, new Set(['zorunlu']));
    expect(isaretli.doldur).toEqual({ zorunlu: 'jenerik' });
    expect(isaretli.cakismalar).toEqual([]);
    const yazili = degerleriYaz(md, plan.doldur);
    expect(deger(yazili, 'ton')).toBe('gergin');
    expect(deger(yazili, 'yasak')).toBe('logo');
  });
});
