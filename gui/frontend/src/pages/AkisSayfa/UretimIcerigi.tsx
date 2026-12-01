import { lazy, Suspense } from 'react';
import type { ProjectState, TelemetryData } from '../../types';
import { URETIM_SEKMELERI } from './adimModeli';
import { AkisHataSiniri } from './AkisHataSiniri';

// Eski sekmeli çalışma alanının kullandığı ekranların kendisi (yeniden yazım değil, gömme).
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
  refreshTick: number;
  notify: (msg: string) => void;
  onJobStarted?: (jobId: string) => void;
  projectState: ProjectState | null;
  telemetry: TelemetryData | null;
}

/** Prop'lar `FilmWorkspace` sekmelerindekiyle birebir aynıdır (eksik ya da fazla prop yok). */
function Arac({ slug, sekme, refreshTick, notify, onJobStarted, projectState, telemetry }: UretimIcerigiProps) {
  switch (sekme) {
    case 'storyboard': return <StoryboardView slug={slug} refreshTick={refreshTick} notify={notify} onJobStarted={onJobStarted} />;
    case 'besteci': return <BesteciView slug={slug} refreshTick={refreshTick} notify={notify} onJobStarted={onJobStarted} />;
    case 'ses': return <SesMiksView slug={slug} refreshTick={refreshTick} notify={notify} onJobStarted={onJobStarted} />;
    case 'cekim':
      return <CekimKuyrukView slug={slug} refreshTick={refreshTick} projectState={projectState} telemetry={telemetry} notify={notify} onJobStarted={onJobStarted} />;
    case 'dailies': return <DailiesView slug={slug} refreshTick={refreshTick} aspect={projectState?.aspect} notify={notify} />;
    case 'kurgu': return <KurguView slug={slug} refreshTick={refreshTick} notify={notify} onJobStarted={onJobStarted} />;
    case 'master': return <MasterTeslimView slug={slug} mode="master" refreshTick={refreshTick} notify={notify} onJobStarted={onJobStarted} />;
    case 'lisans': return <MasterTeslimView slug={slug} mode="lisans" refreshTick={refreshTick} notify={notify} onJobStarted={onJobStarted} />;
    default: return null;
  }
}

/**
 * Seçili üretim adımının ekranı. Yalnız seçili adım bağlıdır: bu ekranlar ağırdır ve bağlanınca
 * durumlarını sunucudan yeniden okur. `key={sekme}`: 4K Master ↔ Lisans geçişi, eski sekmelerdeki gibi
 * ekranı yeniden bağlar.
 */
export function UretimIcerigi(props: UretimIcerigiProps) {
  if (!URETIM_SEKMELERI.some((s) => s.id === props.sekme)) {
    return <p className="akis-not" role="status">Bu adımın aracı bulunamadı.</p>;
  }
  return (
    <div className="akis-uretim-icerigi" data-sekme={props.sekme}>
      <AkisHataSiniri key={props.sekme} eskiEkranHref={`#/film/${encodeURIComponent(props.slug)}/${encodeURIComponent(props.sekme)}`}>
        <Suspense fallback={<p role="status">Yükleniyor…</p>}>
          <Arac key={props.sekme} {...props} />
        </Suspense>
      </AkisHataSiniri>
    </div>
  );
}
