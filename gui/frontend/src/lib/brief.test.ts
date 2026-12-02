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

describe('brief alanına tuş tuş yazma', () => {
  const BASLANGIC = '# Brief: T\n\n- Amaç (bu film ne işe yarayacak):\n- Süre hedefi: 30 sn';

  /** Formun yaptığı gibi: her tuşta alanın o anki değeri + yeni karakter brief'e yazılır, alan brief'ten geri okunur. */
  async function yaz(md: string, metin: string) {
    const { parseBrief, serializeBrief } = await import('./brief');
    const index = parseBrief(md).find((r) => r.key === 'amac')!.index;
    let guncel = md;
    for (const harf of metin) {
      const ekran = parseBrief(guncel).find((r) => r.index === index)!.value + harf;
      guncel = serializeBrief(guncel, { [index]: ekran });
    }
    return { md: guncel, deger: parseBrief(guncel).find((r) => r.index === index)!.value };
  }

  it('kelimeler arasındaki boşluklar korunur', async () => {
    const { deger } = await yaz(BASLANGIC, 'Deneme filmi kaza');
    expect(deger).toBe('Deneme filmi kaza');
  });

  it('Enter ile girilen satır sonu boşluğa döner, diğer satırlar bozulmaz', async () => {
    const { md, deger } = await yaz(BASLANGIC, 'ilk\nikinci');
    expect(deger).toBe('ilk ikinci');
    expect(md.split('\n')).toHaveLength(4);
    expect(md).toContain('- Süre hedefi: 30 sn');
  });

  it('boş değer satırı temiz bırakır', async () => {
    const { parseBrief, serializeBrief } = await import('./brief');
    const index = parseBrief(BASLANGIC).find((r) => r.key === 'amac')!.index;
    expect(serializeBrief(BASLANGIC, { [index]: '   ' }).split('\n')[index]).toBe('- Amaç (bu film ne işe yarayacak):');
  });
});
