import { useCallback, useEffect, useRef, useState } from 'react';
import { apiFetch } from '../../../api';
import type { LookDnaState } from '../../../lib/lookDna';
import type {
  Approvals, AudioData, DailiesData, EditOverview, IntentOverview, MasterData, MusicData, PickupListesi, QueueData, StoryboardData,
} from '../../../types';

export type Kaynak = 'storyboard' | 'dailies' | 'approvals' | 'pickup' | 'edit' | 'music' | 'audio' | 'master' | 'queue' | 'intent' | 'lookDna';

export interface KolonVerisi {
  storyboard?: StoryboardData;
  dailies?: DailiesData;
  approvals?: Approvals;
  pickup?: PickupListesi;
  edit?: EditOverview;
  music?: MusicData;
  audio?: AudioData;
  master?: MasterData;
  queue?: QueueData;
  intent?: IntentOverview;
  lookDna?: LookDnaState;
}

/** Hata metinlerinde kaynak kimliği yerine görünen ad. */
export const KAYNAK_ADLARI: Record<Kaynak, string> = {
  storyboard: 'plan listesi', dailies: 'dailies', approvals: 'onaylar', pickup: 'pickup kuyruğu', edit: 'kurgu',
  music: 'müzik', audio: 'ses', master: 'master', queue: 'GPU kuyruğu', intent: 'niyet kartları', lookDna: 'Look DNA',
};

/** "plan listesi (ağ yok), kurgu (404)" biçiminde tek satır; hata yoksa null. */
export function hataOzeti(hatalar: Partial<Record<Kaynak, string>>): string | null {
  const satirlar = (Object.entries(hatalar) as [Kaynak, string][]).map(([k, m]) => `${KAYNAK_ADLARI[k] ?? k} (${m})`);
  return satirlar.length ? satirlar.join(', ') : null;
}

export interface KolonVerisiSonucu {
  veri: KolonVerisi;
  yukleniyor: boolean;
  hatalar: Partial<Record<Kaynak, string>>;
  yenile: () => void;
}

// Her yol doğrudan `apiFetch` çağrısında yazılır: sözleşme testi (test_onyuz_sozlesmesi.py) çağrıları ve
// metotlarını dizelerden statik çıkarır.
function getir(k: Kaynak, s: string): Promise<unknown> {
  switch (k) {
    case 'storyboard': return apiFetch<StoryboardData>(`/api/projects/${s}/storyboard`);
    case 'dailies': return apiFetch<DailiesData>(`/api/projects/${s}/dailies`);
    case 'approvals': return apiFetch<Approvals>(`/api/projects/${s}/approvals`);
    case 'pickup': return apiFetch<PickupListesi>(`/api/projects/${s}/pickup`);
    case 'edit': return apiFetch<EditOverview>(`/api/projects/${s}/edit`);
    case 'music': return apiFetch<MusicData>(`/api/projects/${s}/music`);
    case 'audio': return apiFetch<AudioData>(`/api/projects/${s}/audio`);
    case 'master': return apiFetch<MasterData>(`/api/projects/${s}/master`);
    case 'intent': return apiFetch<IntentOverview>(`/api/projects/${s}/intent`);
    case 'queue': return apiFetch<QueueData>('/api/queue');
    case 'lookDna': return apiFetch<LookDnaState>(`/api/projects/${s}/look-dna`);
    default: return Promise.reject(new Error(`bilinmeyen kaynak: ${String(k)}`));
  }
}

interface Durum { anahtar: string; veri: KolonVerisi; hatalar: Partial<Record<Kaynak, string>>; bekleyen: number }

const hataMetni = (e: unknown) => (e instanceof Error ? e.message : String(e));

/**
 * Yan kolonların salt okunur verisi: her kaynak mevcut GET ucundan ayrı çekilir; bir kaynağın hatası
 * diğerlerini etkilemez. `tick` ya da `yenile()` yeniden çeker; slug değişince eski yanıtlar yok sayılır.
 */
export function useKolonVerisi(slug: string, kaynaklar: ReadonlyArray<Kaynak>, tick: number): KolonVerisiSonucu {
  const liste = kaynaklar.join(',');
  const anahtar = `${slug}|${liste}`;
  const [elle, setElle] = useState(0);
  const [durum, setDurum] = useState<Durum>({ anahtar, veri: {}, hatalar: {}, bekleyen: kaynaklar.length });
  const nesil = useRef(0);

  useEffect(() => {
    const benim = ++nesil.current;
    const secilen = (liste ? liste.split(',') : []) as Kaynak[];
    setDurum((d) => (d.anahtar === anahtar ? { ...d, bekleyen: secilen.length } : { anahtar, veri: {}, hatalar: {}, bekleyen: secilen.length }));
    const s = encodeURIComponent(slug);
    for (const k of secilen) {
      getir(k, s).then(
        (v) => { if (nesil.current === benim) setDurum((d) => tamam(d, k, v)); },
        (e: unknown) => { if (nesil.current === benim) setDurum((d) => hatali(d, k, hataMetni(e))); },
      );
    }
  }, [slug, liste, anahtar, tick, elle]);

  const yenile = useCallback(() => setElle((n) => n + 1), []);
  const gecerli = durum.anahtar === anahtar;
  return {
    veri: gecerli ? durum.veri : {},
    yukleniyor: !gecerli || durum.bekleyen > 0,
    hatalar: gecerli ? durum.hatalar : {},
    yenile,
  };
}

function tamam(d: Durum, k: Kaynak, v: unknown): Durum {
  const { [k]: _eski, ...hatalar } = d.hatalar;
  void _eski;
  return { ...d, veri: { ...d.veri, [k]: v }, hatalar, bekleyen: Math.max(0, d.bekleyen - 1) };
}

function hatali(d: Durum, k: Kaynak, metin: string): Durum {
  return { ...d, hatalar: { ...d.hatalar, [k]: metin }, bekleyen: Math.max(0, d.bekleyen - 1) };
}
