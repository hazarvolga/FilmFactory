import { lazy, Suspense, type ReactNode } from 'react';
import type { UretimDurum } from '../../lib/uretimDurum';
import type { ProjectState, TelemetryData } from '../../types';
import { URETIM_SEKMELERI } from './adimModeli';
import { AkisHataSiniri } from './AkisHataSiniri';
import type { AdimDurumu } from './onUcAdim/durumTipleri';
import type { AdimBag } from './ucKolon/kolonTipleri';
import { UretimKolonlari, type PlanAc } from './ucKolon/UretimKolonlari';
import { BaslikSeviyesi } from '../../components/ViewTitle';

// Üretim ekranlarının kendisi (yeniden yazım değil, gömme).
const StoryboardView = lazy(() => import('../../components/StoryboardView').then((m) => ({ default: m.StoryboardView })));
const BesteciView = lazy(() => import('../../components/BesteciView').then((m) => ({ default: m.BesteciView })));
const SesMiksView = lazy(() => import('../../components/SesMiksView').then((m) => ({ default: m.SesMiksView })));
const CekimKuyrukView = lazy(() => import('../../components/CekimKuyrukView').then((m) => ({ default: m.CekimKuyrukView })));
const DailiesView = lazy(() => import('../../components/DailiesView').then((m) => ({ default: m.DailiesView })));
const KurguView = lazy(() => import('../../components/KurguView').then((m) => ({ default: m.KurguView })));
const MasterTeslimView = lazy(() => import('../../components/MasterTeslimView').then((m) => ({ default: m.MasterTeslimView })));

export interface UretimIcerigiProps {
  slug: string;
  sekme: string;
  /** 13 adım kimliği: Animatik ve Skor aynı `besteci` ekranının iki ayrı örneğidir (`key`, R15). */
  adimId?: string;
  refreshTick: number;
  notify: (msg: string) => void;
  onJobStarted?: (jobId: string) => void;
  projectState: ProjectState | null;
  telemetry: TelemetryData | null;
  /** Çekim'in plan seçimine dışarıdan yazım (yan kolon "Kuyrukta seç", çekmece "Çekim'de seç"). */
  cekimSecimi?: { planlar: string[]; n: number };
  /** Yan kolon ve alt eylem gezinmesi (birleşik adım kimliği). */
  onSec?: (id: string) => void;
  onPlan?: PlanAc;
  onCekimSecimi?: (planlar: string[]) => void;
  geri?: AdimBag | null;
  donus?: AdimBag | null;
  ileri?: AdimBag | null;
  /** Seçili adımın `gui_stages` durumu (birleşik adımın `uretim.durum`'u). */
  asama?: string;
  /** Ortanın üstündeki araç satırı (plan seçici); planlar `GET /storyboard`'dan. */
  planSecici?: (planlar: string[]) => ReactNode;
  /** Sayfa içi yazan eylemden (RED oyu, pickup) sonra ekran ve kolonları yeniden okutmak için `refreshTick`'e eklenir. */
  ekTick?: number;
  /** Sayfa düzeyi `uretim-durum` (yan kolonlar için; ekranlara geçmez). */
  ud?: UretimDurum | null;
  /** Adımın beş durumu (sol kolonda eskimiş nedeni ya da "izlenmiyor"; ekranlara geçmez). */
  durum?: AdimDurumu | null;
}

const YOK = () => undefined;

/** Her ekran yalnız kendi kullandığı prop'ları alır. */
function Arac({ slug, sekme, adimId, refreshTick, notify, onJobStarted, projectState, telemetry, cekimSecimi }: Omit<UretimIcerigiProps, 'ud' | 'durum'>) {
  switch (sekme) {
    case 'storyboard': return <StoryboardView slug={slug} refreshTick={refreshTick} notify={notify} onJobStarted={onJobStarted} />;
    case 'besteci': return <BesteciView slug={slug} refreshTick={refreshTick} notify={notify} onJobStarted={onJobStarted} asama={adimId === 'skor' ? 'skor' : 'animatik'} />;
    case 'ses': return <SesMiksView slug={slug} refreshTick={refreshTick} notify={notify} onJobStarted={onJobStarted} />;
    case 'cekim':
      return <CekimKuyrukView slug={slug} refreshTick={refreshTick} projectState={projectState} telemetry={telemetry} notify={notify} onJobStarted={onJobStarted} disSecim={cekimSecimi} />;
    case 'dailies': return <DailiesView slug={slug} refreshTick={refreshTick} aspect={projectState?.aspect} notify={notify} />;
    case 'kurgu': return <KurguView slug={slug} refreshTick={refreshTick} notify={notify} onJobStarted={onJobStarted} />;
    case 'master': return <MasterTeslimView slug={slug} mode="master" refreshTick={refreshTick} notify={notify} onJobStarted={onJobStarted} />;
    case 'lisans': return <MasterTeslimView slug={slug} mode="lisans" refreshTick={refreshTick} notify={notify} onJobStarted={onJobStarted} />;
    default: return null;
  }
}

/**
 * Seçili üretim adımının ekranı. Yalnız seçili adım bağlıdır: bu ekranlar ağırdır ve bağlanınca
 * durumlarını sunucudan yeniden okur. `key={adimId}`: Master ↔ Teslim ve Animatik ↔ Skor geçişi ekranı yeniden bağlar.
 */
export function UretimIcerigi({ ekTick = 0, ...geriKalan }: UretimIcerigiProps) {
  const props = { ...geriKalan, refreshTick: geriKalan.refreshTick + ekTick };
  if (!URETIM_SEKMELERI.some((s) => s.id === props.sekme)) {
    return <p className="akis-not" role="status">Bu adımın aracı bulunamadı.</p>;
  }
  const anahtar = props.adimId ?? props.sekme;
  const { ud, durum, ...aracProplari } = props;
  const orta = (
    <AkisHataSiniri key={anahtar}>
      <Suspense fallback={<p role="status">Yükleniyor…</p>}>
        {/* Sayfanın h1'i üst çubukta: gömülü ekran başlığı h2 olur. */}
        <BaslikSeviyesi.Provider value={2}>
          <Arac key={anahtar} {...aracProplari} />
        </BaslikSeviyesi.Provider>
      </Suspense>
    </AkisHataSiniri>
  );
  const { planSecici } = props;
  return (
    <div className="akis-uretim-icerigi" data-sekme={props.sekme} data-adim={anahtar}>
      <UretimKolonlari slug={props.slug} sekme={props.sekme} adimId={props.adimId} ud={ud} durum={durum} refreshTick={props.refreshTick} orta={orta}
        onSec={props.onSec ?? YOK} onPlan={props.onPlan} onCekimSecimi={props.onCekimSecimi ?? YOK}
        geri={props.geri} donus={props.donus} ileri={props.ileri} bolge={props.projectState?.territory} asama={props.asama}
        ust={planSecici} />
    </div>
  );
}
