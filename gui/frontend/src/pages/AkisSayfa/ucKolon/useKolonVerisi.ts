import { useCallback, useContext, useEffect, useRef, useState } from 'react';
import { apiFetch } from '../../../api';
import type { LookDnaState } from '../../../lib/lookDna';
import { KolonOnbellegiBaglami, onbellekOlustur, type KolonOnbellegi } from './kolonOnbellegi';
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

type Tazelik = (k: Kaynak) => string;

/**
 * Kaynağın tazelik anahtarı: `tick:film nesli`, kaynak nesli varsa (film dışı paylaşılan kuyruk yazımı) `:n` eki.
 * Ek yalnız sıfırdan büyükken eklenir: yazım görmemiş kaynakların anahtarı değişmez.
 */
function tazelikYap(o: KolonOnbellegi, slug: string, tick: number): Tazelik {
  const taban = `${tick}:${o.nesil(slug)}`;
  return (k) => { const n = o.kaynakNesli(k); return n ? `${taban}:${n}` : taban; };
}

/** Önbellekte bu tazelikle bitmiş kaynaklardan anında durum (adım değişince boş kare ve yeniden istek yok). */
function onbellektenDurum(o: KolonOnbellegi, slug: string, kaynaklar: ReadonlyArray<Kaynak>, tazelik: Tazelik, anahtar: string): Durum {
  return kaynaklar.reduce<Durum>((d, k) => {
    const kayit = o.al(slug, k, tazelik(k));
    if (!kayit || !kayit.bitti) return { ...d, bekleyen: d.bekleyen + 1 };
    if (kayit.hata !== undefined) return { ...d, hatalar: { ...d.hatalar, [k]: kayit.hata } };
    return { ...d, veri: { ...d.veri, [k]: kayit.deger } };
  }, { anahtar, veri: {}, hatalar: {}, bekleyen: 0 });
}

/**
 * Yan kolonların salt okunur verisi: her kaynak mevcut GET ucundan ayrı çekilir; bir kaynağın hatası diğerlerini
 * etkilemez. Sayfa düzeyi önbellek (sağlayıcı varsa) aynı (slug, kaynak, tazelik) için tek istek gönderir ve
 * kolonlar ile çekmece aynı okumayı paylaşır. `tick`, `yenile()` ya da filme yapılan bir yazım (önbellek nesli)
 * sonraki okumada yeniden çeker; hatalı okuma önbellekte kalmaz. Tazelenirken eski veri görünür kalır.
 */
export function useKolonVerisi(slug: string, kaynaklar: ReadonlyArray<Kaynak>, tick: number): KolonVerisiSonucu {
  const liste = kaynaklar.join(',');
  const anahtar = `${slug}|${liste}`;
  const [, setElle] = useState(0);
  const paylasilan = useContext(KolonOnbellegiBaglami);
  const yerel = useRef<KolonOnbellegi | null>(null);
  if (!paylasilan && !yerel.current) yerel.current = onbellekOlustur();
  const onbellek = paylasilan ?? (yerel.current as KolonOnbellegi);
  // Film nesli ve kaynak nesli önbellektedir (yazım ve "Yeniden dene" artırır): kolonlar ve çekmece aynı tazelikte buluşur.
  const tazelik = tazelikYap(onbellek, slug, tick);
  const imza = kaynaklar.map(tazelik).join(',');
  const [durum, setDurum] = useState<Durum>(() => onbellektenDurum(onbellek, slug, kaynaklar, tazelik, anahtar));
  const nesil = useRef(0);

  useEffect(() => {
    const benim = ++nesil.current;
    const secilen = (liste ? liste.split(',') : []) as Kaynak[];
    const tz = tazelikYap(onbellek, slug, tick);
    const taze = onbellektenDurum(onbellek, slug, secilen, tz, anahtar);
    setDurum((d) => (d.anahtar === anahtar && taze.bekleyen > 0 ? birlestir(d, taze) : taze));
    const s = encodeURIComponent(slug);
    for (const k of secilen) {
      if (onbellek.al(slug, k, tz(k))?.bitti) continue;
      onbellek.getir(slug, k, tz(k), () => getir(k, s)).then(
        (v) => { if (nesil.current === benim) setDurum((d) => tamam(d, k, v)); },
        (e: unknown) => { if (nesil.current === benim) setDurum((d) => hatali(d, k, hataMetni(e))); },
      );
    }
  }, [onbellek, slug, liste, anahtar, tick, imza]);

  const yenile = useCallback(() => { onbellek.bayatla(slug); setElle((n) => n + 1); }, [onbellek, slug]);
  const goster = durum.anahtar === anahtar ? durum : onbellektenDurum(onbellek, slug, kaynaklar, tazelik, anahtar);
  return { veri: goster.veri, yukleniyor: goster.bekleyen > 0, hatalar: goster.hatalar, yenile };
}

/** Tazelenirken eski veri görünür kalır; önbellekte zaten taze olan kaynaklar hemen üstüne yazılır (eski değer kalmaz). */
function birlestir(d: Durum, taze: Durum): Durum {
  const hatalar = Object.fromEntries(Object.entries(d.hatalar).filter(([k]) => !(k in taze.veri))) as Durum['hatalar'];
  return { ...d, veri: { ...d.veri, ...taze.veri }, hatalar: { ...hatalar, ...taze.hatalar }, bekleyen: taze.bekleyen };
}

function tamam(d: Durum, k: Kaynak, v: unknown): Durum {
  const { [k]: _eski, ...hatalar } = d.hatalar;
  void _eski;
  return { ...d, veri: { ...d.veri, [k]: v }, hatalar, bekleyen: Math.max(0, d.bekleyen - 1) };
}

function hatali(d: Durum, k: Kaynak, metin: string): Durum {
  return { ...d, hatalar: { ...d.hatalar, [k]: metin }, bekleyen: Math.max(0, d.bekleyen - 1) };
}
