import type { Scene } from '../../lib/story';

export interface Sekans {
  /** Perde değeri (metin); belirtilmemişse boş. */
  anahtar: string;
  /** 1'den başlayan sıra. */
  no: number;
  sahneler: Scene[];
  toplamSn: number;
}

/** Sekans grubu için perde sırası: sayısal perdeler artan, sonra metinsel, belirtilmemiş en sonda. */
function sirala(a: string, b: string): number {
  if (a === b) return 0;
  if (a === '') return 1;
  if (b === '') return -1;
  const na = Number(a);
  const nb = Number(b);
  if (!Number.isNaN(na) && !Number.isNaN(nb)) return na - nb;
  if (!Number.isNaN(na)) return -1;
  if (!Number.isNaN(nb)) return 1;
  return a.localeCompare(b, 'tr');
}

/**
 * Sahneleri `perde` alanına göre sekanslara ayırır. Salt hesaplamadır: veri yazmaz, sahne sırasını (no) korur.
 * Perdesi olmayan sahneler tek "belirtilmemiş" grupta toplanır.
 */
export function sekanslaraAyir(sahneler: ReadonlyArray<Scene>): Sekans[] {
  const gruplar = new Map<string, Scene[]>();
  for (const s of sahneler) {
    const anahtar = s.perde === undefined || s.perde === null ? '' : String(s.perde).trim();
    gruplar.set(anahtar, [...(gruplar.get(anahtar) ?? []), s]);
  }
  return [...gruplar.entries()]
    .sort(([a], [b]) => sirala(a, b))
    .map(([anahtar, liste], i) => ({
      anahtar, no: i + 1,
      sahneler: [...liste].sort((x, y) => x.no - y.no),
      toplamSn: liste.reduce((t, s) => t + (typeof s.sure_sn === 'number' ? s.sure_sn : 0), 0),
    }));
}
