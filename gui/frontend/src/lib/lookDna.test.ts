import { describe, expect, it } from 'vitest';
import { DNA_FIELDS, readField, writeField } from './lookDna';

describe('lookDna alan yardımcıları', () => {
  it('writeField girdiyi değiştirmez, yeni nesne döndürür', () => {
    const dna = { yonetmen_dili: { kamera_mizaci: 'a' }, kilitli: false };
    const next = writeField(dna, DNA_FIELDS[0], 'b');
    expect(readField(dna, DNA_FIELDS[0])).toBe('a');
    expect(readField(next, DNA_FIELDS[0])).toBe('b');
    expect(next.kilitli).toBe(false);
  });
  it('olmayan grup için de yazar', () => {
    expect(readField(writeField({}, DNA_FIELDS[3], '2.39:1'), DNA_FIELDS[3])).toBe('2.39:1');
  });
});
