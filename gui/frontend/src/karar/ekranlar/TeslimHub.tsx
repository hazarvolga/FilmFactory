import { useCallback, useEffect, useState, type JSX, type ReactNode } from 'react';
import type { MasterData } from '../../types';
import { PlanListesi, type PlanSatiri } from '../hub/PlanListesi';
import { Rozet, type RozetDurum } from '../hub/Rozet';
import { SagPanel } from '../hub/SagPanel';
import { UcKolon } from '../hub/UcKolon';
import { usePlanSecimi } from '../hub/usePlanSecimi';
import { TeslimEkrani } from './TeslimEkrani';
import type { HubEkranProps } from './StoryboardHub';

type KapiDurum = 'ok' | 'uyari' | 'blok';
interface KapiMadde {
  id: string;
  ad: string;
  durum: KapiDurum;
  detay: string;
}
interface KapiBolum {
  durum: KapiDurum;
  maddeler: KapiMadde[];
  blok_sayisi: number;
  uyari_sayisi: number;
}
type KapiAnahtari = 'script_gate' | 'look_gate' | 'production_gate' | 'editorial_gate';
type KapilarRaporu = Record<KapiAnahtari, KapiBolum>;
interface AltyaziDurumu {
  hazir: boolean;
  diller: string[];
}

const KAPI_GRUPLARI: ReadonlyArray<readonly [KapiAnahtari, string]> = [
  ['script_gate', 'Senaryo'],
  ['look_gate', 'Görünüm'],
  ['production_gate', 'Üretim'],
  ['editorial_gate', 'Kurgu ve Teslim'],
];
const DURUM_ROZET: Record<KapiDurum, { durum: RozetDurum; metin: string }> = {
  ok: { durum: 'hazir', metin: 'Hazır' },
  uyari: { durum: 'bekliyor', metin: 'Uyarı' },
  blok: { durum: 'hata', metin: 'Engel' },
};

/** Komut parantezleri (tire ya da tırnak içeren), kısa komut ipuçları ve dosya yolları. */
const KOMUT_PARANTEZI = /\s*\([^()]*(?:--|['"])[^()]*\)/g;
const KISA_KOMUT_IPUCU = /\s+\((?:[a-z]+ ){0,2}[a-z]+\)/g;
const DOSYA_YOLU = /[\w./-]*[\w-]+\.(?:json|md|wav|mp4|mov|py|txt|csv|srt|ass)\b:?\s*/g;

/** Kontrol maddesindeki komut satırı ipuçlarını ve dosya adlarını ayıklar; kalan cümleyi korur. */
export function sadeDetay(detay: string): string {
  return detay.replace(KOMUT_PARANTEZI, '').replace(KISA_KOMUT_IPUCU, '').replace(DOSYA_YOLU, '').replace(/\s*\(\s*\)/g, '').replace(/\s{2,}/g, ' ').trim();
}

async function istekJson<T>(url: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(url, init);
  const text = await resp.text();
  let veri: Record<string, unknown> = {};
  try {
    veri = text ? (JSON.parse(text) as Record<string, unknown>) : {};
  } catch {
    veri = { detail: text };
  }
  if (!resp.ok) {
    throw new Error(typeof veri.detail === 'string' && veri.detail.trim() ? veri.detail.trim() : `HTTP ${resp.status}`);
  }
  return veri as T;
}

function sayilar(b: KapiBolum): string {
  const parca = [b.blok_sayisi ? `${b.blok_sayisi} engel` : '', b.uyari_sayisi ? `${b.uyari_sayisi} uyarı` : ''].filter(Boolean);
  return parca.length ? parca.join(', ') : 'Sorun yok';
}

function OzetSatiri({ ad, children }: { ad: string; children: ReactNode }): JSX.Element {
  return (
    <li className="hub-teslim-ozet__satir">
      <span className="hub-teslim-ozet__ad">{ad}</span>
      <span className="hub-teslim-ozet__deger">{children}</span>
    </li>
  );
}

/** Teslim HUB: solda son kontroller, ortada seçili kontrolün maddeleri, sağda teslim özeti. Eski ekran Gelişmiş'te. */
export function TeslimHub({ slug, onDegisti, saltOkunur = false }: HubEkranProps): JSX.Element {
  const [master, setMaster] = useState<MasterData | null>(null);
  const [kapilar, setKapilar] = useState<KapilarRaporu | null>(null);
  const [kapilarHata, setKapilarHata] = useState(false);
  const [altyazi, setAltyazi] = useState<AltyaziDurumu | null>(null);
  const [hata, setHata] = useState<string | null>(null);
  const [bildirim, setBildirim] = useState<string | null>(null);
  const [islem, setIslem] = useState(false);
  const base = `/api/projects/${encodeURIComponent(slug)}`;

  const yukle = useCallback(async () => {
    const [m, k, a] = await Promise.allSettled([
      istekJson<MasterData>(`${base}/master`),
      istekJson<KapilarRaporu>(`${base}/kapilar`),
      istekJson<AltyaziDurumu>(`${base}/subtitles`),
    ]);
    if (m.status === 'fulfilled') {
      setMaster(m.value);
      setHata(null);
    } else {
      setHata(m.reason instanceof Error ? m.reason.message : 'Master bilgisi okunamadı.');
    }
    setKapilar(k.status === 'fulfilled' ? k.value : null);
    setKapilarHata(k.status === 'rejected');
    setAltyazi(a.status === 'fulfilled' ? a.value : null);
  }, [base]);

  useEffect(() => {
    void yukle();
  }, [yukle]);

  const gruplar = kapilar ? KAPI_GRUPLARI.filter(([anahtar]) => kapilar[anahtar]) : [];
  const { secili, sec } = usePlanSecimi(gruplar.map(([anahtar]) => anahtar));
  const seciliGrup = gruplar.find(([anahtar]) => anahtar === secili) ?? null;
  const seciliBolum = seciliGrup && kapilar ? kapilar[seciliGrup[0]] : null;
  const ilkMaster = master?.masters?.[0] ?? null;

  const lisansRaporu = async () => {
    setIslem(true);
    setHata(null);
    setBildirim(null);
    try {
      const res = await istekJson<{ has_critical?: boolean; master: MasterData }>(`${base}/license/report`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ gelir_usd: 0 }),
      });
      setMaster(res.master);
      setBildirim(res.has_critical ? 'Lisans raporu hazır; incelemeniz gereken kritik uyarılar var.' : 'Lisans raporu hazır.');
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Lisans raporu oluşturulamadı.');
    } finally {
      setIslem(false);
    }
  };

  const satirlar: PlanSatiri[] = gruplar.map(([anahtar, ad]) => {
    const b = kapilar![anahtar];
    return { id: anahtar, baslik: ad, altBaslik: sayilar(b), rozet: DURUM_ROZET[b.durum] ?? DURUM_ROZET.uyari };
  });

  const orta = (
    <div className="hub-sb-orta">
      {hata ? <p className="hub-ozet-hata" role="alert">{hata}</p> : null}
      {seciliGrup && seciliBolum ? (
        <>
          <h3 className="hub-sb-alt">{seciliGrup[1]}</h3>
          {seciliBolum.maddeler.length === 0 ? (
            <p className="hub-ozet-bos">Bu grupta denetlenecek madde yok.</p>
          ) : (
            <ul className="hub-teslim-maddeler" aria-label={`${seciliGrup[1]} maddeleri`}>
              {seciliBolum.maddeler.map((m) => {
                const r = DURUM_ROZET[m.durum] ?? DURUM_ROZET.uyari;
                return (
                  <li key={m.id} className="hub-teslim-madde">
                    <Rozet durum={r.durum}>{r.metin}</Rozet>
                    <div>
                      <strong>{sadeDetay(m.ad)}</strong>
                      <p>{sadeDetay(m.detay)}</p>
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </>
      ) : null}
    </div>
  );

  const ayrinti = (
    <div className="hub-master-ayar">
      <ul className="hub-teslim-ozet" aria-label="Teslim özeti">
        <OzetSatiri ad="Master video">
          {ilkMaster ? (
            <>
              <Rozet durum="hazir">Hazır</Rozet>
              <span>{ilkMaster.name}</span>
            </>
          ) : (
            <Rozet durum="bekliyor">Eksik</Rozet>
          )}
        </OzetSatiri>
        <OzetSatiri ad="Altyazı">{altyazi?.hazir && altyazi.diller.length ? altyazi.diller.map((d) => d.toUpperCase()).join(', ') : 'Yok'}</OzetSatiri>
        <OzetSatiri ad="Lisans raporu">
          {master?.license_report_exists ? <Rozet durum="hazir">Hazır</Rozet> : <Rozet durum="bekliyor">Eksik</Rozet>}
        </OzetSatiri>
        <OzetSatiri ad="Künye">
          <small>Bu sürümde künye üretimi yok.</small>
        </OzetSatiri>
      </ul>
      <p className="hub-ses-not">Altyazı üretimi ve sosyal medya taslakları Gelişmiş sekmesinde.</p>
      {bildirim ? <p role="status" className="hub-sb-eylem">{bildirim}</p> : null}
    </div>
  );

  return (
    <UcKolon
      sol={
        kapilarHata ? (
          <p className="hub-ozet-bos">Kontroller okunamadı</p>
        ) : (
          <PlanListesi baslik="Son kontroller" satirlar={satirlar} secili={secili} onSec={sec} bos={<p className="hub-ozet-bos">Kontrol yok</p>} />
        )
      }
      solBaslik="Son kontroller"
      orta={orta}
      ortaBaslik="Kontrol ayrıntısı"
      sag={
        <SagPanel
          baslik="Teslim özeti"
          ayrinti={ayrinti}
          gelismis={
            <fieldset className="calisma-fieldset" disabled={saltOkunur}>
              <TeslimEkrani slug={slug} onDegisti={onDegisti} />
            </fieldset>
          }
          eylem={
            <button type="button" className="btn main" disabled={saltOkunur || islem} onClick={() => void lisansRaporu()}>
              Lisans raporunu oluştur
            </button>
          }
        />
      }
    />
  );
}
