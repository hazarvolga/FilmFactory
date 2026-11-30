import { describe, expect, it } from 'vitest';
import { aspectFromBrief } from './brief';

describe('aspectFromBrief', () => {
  it('reads the aspect ratio from the platform line', () => {
    expect(aspectFromBrief('- Platform ve en-boy oranı: Sinema 21:9\n')).toBe('21:9');
    expect(aspectFromBrief('- Platform ve en-boy oranı: YouTube 16:9\n')).toBe('16:9');
    expect(aspectFromBrief('- Platform ve en-boy oranı: TikTok 9:16\n')).toBe('9:16');
  });

  it('returns null when the platform line is empty or unknown', () => {
    expect(aspectFromBrief('- Platform ve en-boy oranı:\n')).toBeNull();
    expect(aspectFromBrief('- Platform ve en-boy oranı: Televizyon\n')).toBeNull();
    expect(aspectFromBrief('- Ton: sakin\n')).toBeNull();
  });
});

describe('büyük İ ile başlayan etiketler (şablondaki "İzleyici")', () => {
  it('İzleyici satırı izleyici alanı olarak tanınır', async () => {
    const { parseBrief } = await import('./brief');
    expect(parseBrief('- İzleyici: aile').find((r) => r.label === 'İzleyici')?.key).toBe('izleyici');
  });
});
