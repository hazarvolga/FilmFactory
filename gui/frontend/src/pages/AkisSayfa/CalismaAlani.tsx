import { useEffect, useRef, useState } from 'react';
import type { SayfaAdim } from '../../lib/akisSayfa';
import type { UretimDurum } from '../../lib/uretimDurum';
import type { ProjectState, TelemetryData } from '../../types';
import type { BirlesikAdim } from './adimModeli';
import { altEtiketi } from './onUcAdim/adim13';
import { BOLGE_ALTI, LOOK_ALTLARI, LOOK_ILK_ALT, lookSekmesi, MUZIK_ALTI, SEKANS_ALTI } from './onUcAdim/adres13';
import type { AltSekmeItem } from './onUcAdim/AltSekmeler';
import type { AdimDurumu } from './onUcAdim/durumTipleri';
import type { Hedefler13 } from './onUcAdim/hedefler13';
import { HazirlikOrta } from './onUcAdim/HazirlikOrta';
import { tumLookOner, type SekmeYuklemeDurum } from './onUcAdim/tumLookOner';
import { AdimEylemi } from './ucKolon/AdimEylemi';
import { DevamKaydiBaglami, type DevamOncesi } from './devamKaydi';
import { KolonListesi } from './ucKolon/KolonListesi';
import { hazirlikKolonlari, onayAlti } from './ucKolon/tanimlar/hazirlik';
import { UcKolon } from './ucKolon/UcKolon';
import type { CozulmusSecim } from './useAdimSecimi';
import { UretimIcerigi, type UretimIcerigiProps } from './UretimIcerigi';

interface Props {
  slug: string;
  secim: CozulmusSecim;
  birlesik: ReadonlyArray<BirlesikAdim>;
  durum: AdimDurumu | null;
  hedefler: Hedefler13;
  ud: UretimDurum | null;
  udHata: string | null;
  onUdYenile: () => void;
  /** Seçim anahtarıyla (adres) seçer: alt sekme, Geri/Devam, yan kolon "Git". */
  onSec: (anahtar: string) => void;
  onKilitKapat: () => Promise<void>;
  notify: (msg: string) => void;
  refreshTick: number;
  onKirli: (kirli: boolean) => void;
  onPilotChanged: () => void;
  onSaved: () => void;
  onOnaylandi: () => void;
  onYenile: () => void;
  onAracaGit: (sekme: 'brief' | 'mimari') => void;
  projectState: ProjectState | null;
  telemetry: TelemetryData | null;
  onJobStarted?: (jobId: string) => void;
  /** Proje durumunu salt okunur yeniden okur (FilmWorkspace `loadState`); kilit kapısı başarılı yazımdan sonra çağırır. */
  onDurumOku?: () => void;
  /** Üretim adımlarının gezinme, plan çekmecesi ve Çekim seçimi bağı (sayfa sahibi). */
  kolon?: Pick<UretimIcerigiProps, 'cekimSecimi' | 'onSec' | 'onPlan' | 'onCekimSecimi' | 'geri' | 'donus' | 'ileri' | 'planSecici' | 'ekTick' | 'asama'>;
}

/** Açık alt sekmenin kendi (henüz verilmemiş) onay notu: örn. Senaryo adımında Sinopsis'in "Onay notu" kutusu. */
const YEREL_ONAY_NOTU = '[data-onay-notu]';

function yerelOnayNotu(kabuk: HTMLElement | null): HTMLTextAreaElement | undefined {
  return Array.from(kabuk?.querySelectorAll<HTMLTextAreaElement>(YEREL_ONAY_NOTU) ?? []).find((el) => !el.closest('[hidden]'));
}

/**
 * Alt eylemin "Onaya git → …" düğmesi; hiçbir şey yazmaz (R12). Sıra: açık alt sekmede bekleyen kendi onay notu
 * (Sinopsis) → `araAlt` (adımda önce onaylanması gereken alt sekme, örn. Anlatım'dayken Sinopsis) ve onun notu →
 * onay alt sekmesi ve not alanı. Sekme değiştiyse odak, yeni sekme çizildikten sonra verilir.
 */
function useOnayOdak(alt: string | null, onayAltId: string | null, araAlt: string | null, onSec: (a: string) => void) {
  const notRef = useRef<HTMLTextAreaElement>(null);
  const kabukRef = useRef<HTMLDivElement>(null);
  const [hedef, setHedef] = useState<string | null>(null);
  useEffect(() => {
    if (!hedef || alt !== hedef) return;
    if (hedef === onayAltId) { notRef.current?.focus(); setHedef(null); return; }
    const yerel = yerelOnayNotu(kabukRef.current);
    if (yerel) { yerel.focus(); setHedef(null); return; }
    if (onayAltId) { setHedef(onayAltId); onSec(onayAltId); return; }
    setHedef(null);
  }, [hedef, alt, onayAltId, onSec]);
  const git = (a: string) => { setHedef(a); onSec(a); };
  const odakla = () => {
    const yerel = alt !== onayAltId ? yerelOnayNotu(kabukRef.current) : undefined;
    if (yerel) { yerel.focus(); return; }
    if (araAlt && alt !== araAlt) { git(araAlt); return; }
    if (onayAltId && alt !== onayAltId) { git(onayAltId); return; }
    notRef.current?.focus();
  };
  return { notRef, kabukRef, odakla };
}

/** Senaryo adımında Sinopsis (sahneler) bitmemişse ve açık sekme ondan önceyse (Anlatım), önce Sinopsis'e gidilir. */
function araOnayAlti(adimAltlari: ReadonlyArray<string>, alt: string | null, bul: (id: string) => SayfaAdim | undefined): string | null {
  // Müzik sırası sekmesi Senaryo'da Anlatım'dan da öncedir.
  const altlar = adimAltlari.includes('sahneler') ? [MUZIK_ALTI, ...adimAltlari] : adimAltlari;
  const i = alt === null ? -1 : altlar.indexOf(alt);
  const j = altlar.indexOf('sahneler');
  return i >= 0 && j > i && bul('sahneler')?.durum !== 'yapildi' ? 'sahneler' : null;
}

function altSekmeleri(
  secim: CozulmusSecim,
  birlesik: ReadonlyArray<BirlesikAdim>,
  yukleme: Record<string, SekmeYuklemeDurum> = {},
): AltSekmeItem[] {
  const ad = (id: string) => altEtiketi(id, birlesik.find((b) => b.id === id)?.ad ?? id);
  // Senaryo & Look: solda hikâye (Müzik sırası, Brief, Sinopsis, Senaryo[, Sekanslar]), sağda 5 Look sekmesi.
  const muzik: AltSekmeItem[] = secim.adim.id === 'senaryo' ? [{ id: MUZIK_ALTI, ad: 'Müzik sırası' }] : [];
  const lookVar = secim.adim.id === 'senaryo' && secim.adim.altlar.includes('gorsel_kurallar');
  const temelAltlar = secim.adim.altlar.filter((id) => !(lookVar && id === 'gorsel_kurallar'));
  const altlar: AltSekmeItem[] = [...muzik, ...temelAltlar.map((id) => ({ id, ad: ad(id), yukleme: yukleme[id] }))];
  const sekansli: AltSekmeItem[] = secim.adim.sekansAlti ? [...altlar, { id: SEKANS_ALTI, ad: 'Sekanslar' }] : altlar;
  const looklu: AltSekmeItem[] = lookVar
    ? [...sekansli, ...LOOK_ALTLARI.map((l, idx) => ({ id: l.id, ad: l.ad, ayirici: idx === 0, yukleme: yukleme[l.id] }))]
    : sekansli;
  // Brief'te "Bölge ve lisans" ilk sekmedir (Temel bilgilerden önce); varsayılan açılış yine ilk bitmemiş alt adımdır.
  return secim.adim.bolgeAlti ? [{ id: BOLGE_ALTI, ad: 'Bölge ve lisans' }, ...looklu] : looklu;
}

/**
 * Çalışma alanı. Hazırlık ve kapı adımında: üç kolon kabuğu (orta: alt sekmeler, durum şeridi, onay kutusu, gömülü araç).
 * Üretim adımında: o adımın ekranı kendi üç kolonunda; hazırlık kabuğu gizli bağlı kalır (yarım formlar korunur).
 */
export function CalismaAlani(p: Props) {
  const { secim } = p;
  const uretim = secim.birlesik?.uretim ?? null;
  const hazirlik: SayfaAdim | null = secim.birlesik?.hazirlik ?? null;
  const bul = (id: string) => p.birlesik.find((b) => b.id === id)?.hazirlik;
  const onay = uretim ? null : onayAlti(secim.adim, bul);
  const onayAltId = onay?.id === 'gorsel_kurallar'
    ? (lookSekmesi(secim.alt) ? secim.alt : LOOK_ILK_ALT)
    : (onay?.id ?? null);
  const { notRef, kabukRef, odakla } = useOnayOdak(secim.alt, onayAltId, araOnayAlti(secim.adim.altlar, secim.alt, bul), p.onSec);
  const devamKaydi = useRef<DevamOncesi | null>(null);
  const tanim = uretim ? null : hazirlikKolonlari(secim.adim, p.birlesik, p.ud, p.projectState, p.hedefler.sonraki);
  const [lookYukleme, setLookYukleme] = useState<Record<string, SekmeYuklemeDurum>>({});
  const [lookOneriyor, setLookOneriyor] = useState(false);
  useEffect(() => { setLookYukleme({}); }, [p.slug]);
  const tumLookBaslat = async () => {
    if (lookOneriyor) return;
    setLookOneriyor(true);
    setLookYukleme({});
    try {
      const { dolan, hatalar } = await tumLookOner(p.slug, (g) => setLookYukleme((prev) => ({ ...prev, ...g })));
      p.onPilotChanged();
      p.onSaved();
      p.onUdYenile();
      p.onYenile();
      if (hatalar.length) p.notify(`Tüm Look önerisi kısmen tamamlandı (${dolan} alan dolduruldu; hata: ${hatalar[0]}).`);
      else p.notify(dolan > 0 ? `Tüm Look önerileri tamamlandı (${dolan} boş alan dolduruldu). İstediğiniz gibi düzenleyebilirsiniz.` : 'Tüm Look alanları zaten doluydu; mevcut değerlere dokunulmadı.');
    } finally {
      setLookOneriyor(false);
    }
  };
  const lookOnerDugme = !uretim && secim.adim.id === 'senaryo' && secim.adim.altlar.includes('gorsel_kurallar') ? (
    <button type="button" className="btn btn-sm btn-primary" disabled={lookOneriyor} onClick={() => { void tumLookBaslat(); }}>
      {lookOneriyor ? 'Look öneriliyor…' : "Tüm Look'u Öner"}
    </button>
  ) : null;
  const onayAdimlari = !uretim && secim.adim.id === 'senaryo'
    ? [bul('gorsel_kurallar'), bul('senaryo')].filter((x): x is SayfaAdim => Boolean(x))
    : undefined;
  const orta = (
    <HazirlikOrta slug={p.slug} adim13={uretim ? null : secim.adim} alt={secim.alt} adim={uretim ? null : hazirlik}
      lookSekme={uretim ? null : lookSekmesi(secim.alt)} onayAdimlari={onayAdimlari} sekmeEkSag={lookOnerDugme}
      altlar={altSekmeleri(secim, p.birlesik, lookYukleme)} onAltSec={p.onSec} durum={p.durum} ud={p.ud} udHata={p.udHata} onUdYenile={p.onUdYenile}
      simdi={p.hedefler.simdi} onKilitKapat={p.onKilitKapat} notify={p.notify} refreshTick={p.refreshTick}
      onKirli={p.onKirli} onPilotChanged={p.onPilotChanged} onSaved={p.onSaved} onOnaylandi={p.onOnaylandi} onYenile={p.onYenile}
      onAracaGit={p.onAracaGit} notRef={notRef} onDurumOku={p.onDurumOku} />
  );
  const eylemTanimi = tanim
    ? (secim.adim.id === 'brief' && secim.alt !== BOLGE_ALTI && hazirlik?.ozet && !tanim.eylem.neden
      ? { ...tanim.eylem, neden: hazirlik.ozet }
      : tanim.eylem)
    : null;
  return (
    <DevamKaydiBaglami.Provider value={devamKaydi}>
    <main className="akis-calisma">
      <div ref={kabukRef} className="akis-hazirlik-kabugu" hidden={uretim !== null}>
        <UcKolon basliga={uretim === null} solVeri={tanim?.sol} sagVeri={tanim?.sag} adimAd={secim.adim.ad} sonrakiAd={p.hedefler.sonraki?.ad ?? null} orta={orta}
          sol={tanim && <KolonListesi icerik={tanim.sol} onAdim={p.onSec} />}
          sag={tanim && <KolonListesi icerik={tanim.sag} onAdim={p.onSec} />}
          eylem={eylemTanimi && <AdimEylemi tanim={eylemTanimi} geri={p.hedefler.onceki} donus={p.hedefler.donus} onSec={p.onSec}
            onOnayOdak={odakla} ana={p.hedefler.ana} onDevamOncesi={() => devamKaydi.current?.() ?? null} />} />
      </div>
      {uretim && (
        <UretimIcerigi slug={p.slug} sekme={uretim.sekme} adimId={secim.adim.id} refreshTick={p.refreshTick} notify={p.notify}
          onJobStarted={p.onJobStarted} projectState={p.projectState} telemetry={p.telemetry} ud={p.ud} durum={p.durum} {...p.kolon} />
      )}
    </main>
    </DevamKaydiBaglami.Provider>
  );
}
