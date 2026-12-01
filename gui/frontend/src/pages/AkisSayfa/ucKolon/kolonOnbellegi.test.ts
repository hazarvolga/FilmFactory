import { describe, expect, it, vi } from 'vitest';
import { onbellekOlustur } from './kolonOnbellegi';

const bekle = () => new Promise((r) => setTimeout(r, 0));

describe('kolon önbelleği', () => {
  it('aynı tazelikte süren istek paylaşılır; biten başarılı kayıt yeniden çekilmez', async () => {
    const o = onbellekOlustur();
    const uret = vi.fn(async () => ({ a: 1 }));
    const s1 = o.getir('f', 'dailies', '0:0', uret);
    const s2 = o.getir('f', 'dailies', '0:0', uret);
    expect(s1).toBe(s2);
    await s1;
    await bekle();
    expect(o.al('f', 'dailies', '0:0')).toMatchObject({ bitti: true, deger: { a: 1 } });
    await o.getir('f', 'dailies', '0:0', uret);
    expect(uret).toHaveBeenCalledTimes(1);
  });

  it('hatalı okuma önbellekte kalmaz: sonraki okuma (aynı tazelik) yeniden çeker', async () => {
    const o = onbellekOlustur();
    const uret = vi.fn().mockRejectedValueOnce(new Error('ağ yok')).mockResolvedValueOnce({ ok: true });
    await expect(o.getir('f', 'pickup', '0:0', uret)).rejects.toThrow('ağ yok');
    await bekle();
    expect(o.al('f', 'pickup', '0:0')).toBeUndefined();
    await expect(o.getir('f', 'pickup', '0:0', uret)).resolves.toEqual({ ok: true });
    expect(uret).toHaveBeenCalledTimes(2);
  });

  it('bayatla filmin neslini artırır (yalnız o film); nesil tazelik anahtarına katılınca okuma yeniden çeker', () => {
    const o = onbellekOlustur();
    expect(o.nesil('f')).toBe(0);
    o.bayatla('f');
    o.bayatla('f');
    expect(o.nesil('f')).toBe(2);
    expect(o.nesil('g')).toBe(0);
  });

  it('kaynakBayatla yalnız o kaynağın neslini artırır (film bağımsız); film nesli değişmez', () => {
    const o = onbellekOlustur();
    expect(o.kaynakNesli('queue')).toBe(0);
    o.kaynakBayatla('queue');
    expect(o.kaynakNesli('queue')).toBe(1);
    expect(o.kaynakNesli('dailies')).toBe(0);
    expect(o.nesil('f')).toBe(0);
  });
});
