import { describe, expect, it } from 'vitest';
import { bitisBildirimi } from './jobBitis';

describe('bitisBildirimi (B4: basari yalniz cikis 0)', () => {
  it('basarili bitis tamamlandi der', () => {
    expect(bitisBildirimi('sc01_sh01 kodla uretim', { type: 'done', status: 'done', exit_code: 0 }))
      .toBe('sc01_sh01 kodla uretim tamamlandı.');
  });

  it('gecersiz plan hatasini nedeniyle gosterir', () => {
    expect(bitisBildirimi('sc01_sh01 kodla uretim', {
      type: 'error', status: 'error', exit_code: 2, hata: 'plan bulunamadi: sc99_sh99',
    })).toBe('sc01_sh01 kodla uretim hata verdi: plan bulunamadi: sc99_sh99');
  });

  it('eksik arac hatasini ayri metinle gosterir', () => {
    expect(bitisBildirimi('Render', {
      type: 'error', status: 'error', exit_code: 2, hata: 'Chrome/capture araci bulunamadi',
    })).toBe('Render hata verdi: Chrome/capture araci bulunamadi');
  });

  it('nedeni yoksa cikis kodunu yazar', () => {
    expect(bitisBildirimi('Render', { type: 'error', status: 'error', exit_code: 1 }))
      .toBe('Render hata verdi (çıkış 1).');
  });

  it('kullanici durdurmasini hatadan ayirir', () => {
    expect(bitisBildirimi('Render', { type: 'error', status: 'stopped', exit_code: -15 }))
      .toBe('Render durduruldu.');
  });

  it('done tipi ama basarisiz durum asla tamamlandi demez', () => {
    expect(bitisBildirimi('Render', { type: 'done', status: 'error', exit_code: 2 }))
      .toBe('Render hata verdi (çıkış 2).');
  });
});
