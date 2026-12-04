import { describe, expect, it } from 'vitest';
import type { IsOzeti, KuyrukVerisi } from '../api';
import { isSirasi } from './isSayaci';

const is = (status: IsOzeti['status']): IsOzeti => ({
  job_id: status, command_label: 'x', status, started_at: '2026-12-03T10:00:00',
});
const kuyruk = (...durumlar: string[]): KuyrukVerisi => ({
  items: durumlar.map((durum) => ({ durum })), pending_minutes: 0,
});

describe('isSirasi', () => {
  it('bekleyen ve çalışan işleri toplar', () => {
    expect(isSirasi(kuyruk('bekliyor', 'bekliyor', 'tamam'), [is('running'), is('done'), is('error')])).toBe(3);
  });

  it('ikisi de null ise null', () => {
    expect(isSirasi(null, null)).toBeNull();
  });

  it('uçlardan biri bilinmiyorsa null (yanıltıcı 0 gösterilmez)', () => {
    expect(isSirasi(kuyruk('bekliyor'), null)).toBeNull();
    expect(isSirasi(null, [is('running')])).toBeNull();
    expect(isSirasi(null, [])).toBeNull();
  });

  it('hiç iş yoksa 0 döner', () => {
    expect(isSirasi(kuyruk(), [])).toBe(0);
  });
});
