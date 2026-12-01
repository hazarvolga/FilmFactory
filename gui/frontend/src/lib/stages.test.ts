import { describe, expect, it } from 'vitest';
import type { GuiStage } from '../types';
import { tabInfo } from './stages';

const evre = (ek: Partial<GuiStage>): GuiStage => ({ id: 'kurgu', index: 0, name: 'kurgu', status: 'TAMAM', meta: '', ...ek });

describe('tabInfo', () => {
  it('durum alanı olmayan gui_stage atmaz, "bekliyor" sayılır', () => {
    const bozuk = { id: 'kurgu', index: 0, name: 'kurgu', meta: '' } as unknown as GuiStage;
    expect(() => tabInfo('kurgu', [bozuk])).not.toThrow();
    expect(tabInfo('kurgu', [bozuk]).status).toBe('wait');
  });

  it('durum null ya da sayı olsa da atmaz', () => {
    expect(tabInfo('kurgu', [evre({ status: null as unknown as string })]).status).toBe('wait');
    expect(tabInfo('kurgu', [evre({ status: 3 as unknown as string })]).status).toBe('wait');
  });

  it('bilinen durumlar büyük/küçük harften bağımsız eşlenir', () => {
    expect(tabInfo('kurgu', [evre({ status: 'tamam' })]).status).toBe('done');
    expect(tabInfo('kurgu', [evre({ status: 'SIRADAKI' })]).status).toBe('next');
    expect(tabInfo('kurgu', [evre({ status: 'Atlandi' })]).status).toBe('skip');
  });
});
