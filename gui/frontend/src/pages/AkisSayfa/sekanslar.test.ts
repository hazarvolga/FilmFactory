import { describe, expect, it } from 'vitest';
import type { Scene } from '../../lib/story';
import { sekanslaraAyir } from './sekanslar';

const sahne = (no: number, perde?: number | string, sure?: number): Scene => ({ id: `sc${no}`, no, baslik: `S${no}`, perde, sure_sn: sure });

describe('sekanslaraAyir', () => {
  it('sahneleri perdeye göre gruplar, perde artan sıralanır, grup içi sahne sırası korunur, süre toplanır', () => {
    const k = sekanslaraAyir([sahne(3, 2, 4), sahne(1, 1, 2), sahne(2, 1, 3), sahne(4, 2)]);
    expect(k.map((x) => [x.no, x.anahtar, x.sahneler.map((s) => s.no), x.toplamSn])).toEqual([[1, '1', [1, 2], 5], [2, '2', [3, 4], 4]]);
  });

  it('perdesiz sahneler en sonda tek grupta toplanır; metinsel perde sayısaldan sonra gelir', () => {
    const k = sekanslaraAyir([sahne(1), sahne(2, 'final'), sahne(3, 1)]);
    expect(k.map((x) => x.anahtar)).toEqual(['1', 'final', '']);
  });

  it('girdiyi değiştirmez; boş liste boş sekans listesi verir', () => {
    const girdi = [sahne(2, 1), sahne(1, 1)];
    sekanslaraAyir(girdi);
    expect(girdi.map((s) => s.no)).toEqual([2, 1]);
    expect(sekanslaraAyir([])).toEqual([]);
  });
});
