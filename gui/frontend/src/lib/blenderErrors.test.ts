import { describe, expect, it } from 'vitest';
import { ApiError } from '../api';
import { describeBlenderError } from './blenderErrors';

describe('describeBlenderError', () => {
  it('409 için GPU meşgul mesajı üretir', () => {
    const r = describeBlenderError(new ApiError(409, 'Blender Master Set sürüyor'), 'x');
    expect(r.busy).toBe(true);
    expect(r.message).toContain('GPU meşgul');
  });
  it('sunucunun uzun meşgul iletisini tekrarlamadan olduğu gibi gösterir', () => {
    const m = "Yerel AI/GPU motoru meşgul: Kadro önizleme (12 sn). Otomatik yeniden denenmez; iş bitince aynı düğmeye tekrar basın.";
    const r = describeBlenderError(new ApiError(409, m), 'x');
    expect(r).toEqual({ busy: true, message: m });
    expect(r.message).not.toContain('Bitince tekrar deneyin');
  });
  it('diğer hatalarda mesajı korur', () => {
    const r = describeBlenderError(new ApiError(400, 'Gecersiz mekan'), 'x');
    expect(r).toEqual({ busy: false, message: 'Gecersiz mekan' });
  });
  it('bilinmeyen hatada yedek metni kullanır', () => {
    expect(describeBlenderError('boom', 'Kurulamadı').message).toBe('Kurulamadı');
  });
});
