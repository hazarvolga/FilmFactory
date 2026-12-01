import { describe, expect, it } from 'vitest';
import { ApiError, busyAyrintisi } from './api';

const YENI = "Yerel AI/GPU motoru meşgul: Kadro önizleme (galata_setting): amat-7 (24 sn). Otomatik yeniden denenmez; iş bitince aynı düğmeye tekrar basın. Kimin başlattığını ve kuyruğu 'Arka plan işleri' penceresinde görebilirsiniz.";
const ESKI = 'Yerel AI/GPU motoru şu anda meşgul: Süreklilik önerisi (14 sn). Bitince tekrar deneyin.';

describe('busyAyrintisi', () => {
  it('yeni iletiden etiket ve süreyi çözer', () => {
    expect(busyAyrintisi(new ApiError(409, YENI))).toEqual({ etiket: 'Kadro önizleme (galata_setting): amat-7', sn: 24 });
  });
  it('eski iletiyi de çözer', () => {
    expect(busyAyrintisi(new ApiError(409, ESKI))).toEqual({ etiket: 'Süreklilik önerisi', sn: 14 });
  });
  it('409 olmayan hatada null', () => {
    expect(busyAyrintisi(new ApiError(500, YENI))).toBeNull();
  });
  it('alakasız ileti, düz Error ve çöp girdide null', () => {
    expect(busyAyrintisi(new ApiError(409, 'Başka bir çakışma'))).toBeNull();
    expect(busyAyrintisi(new Error(YENI))).toBeNull();
    expect(busyAyrintisi('boom')).toBeNull();
    expect(busyAyrintisi(null)).toBeNull();
  });
});
