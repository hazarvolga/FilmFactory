import { BlenderCallStatus } from './BlenderCallStatus';
import { useBlenderCall } from './useBlenderCall';
import type { ShotItem } from '../../types';
import { mediaUrl } from '../../api';

interface Props { slug: string; shotId: string; notify: (msg: string) => void; shot?: ShotItem; reload?: () => void }

/** Katman 2: plan için 3B .blend sahnesi (mekanın Master Set'ini miras alır). Eşzamanlı, 409 = GPU meşgul. */
export function BlenderSceneButton({ slug, shotId, notify, shot, reload }: Props) {
  const call = useBlenderCall<Record<string, unknown>>('Plan 3B sahnesi kurulamadı');
  const build = async () => {
    const yenile = shot?.blender_plan?.durum === 'eskimiş';
    const res = await call.run(`/api/projects/${encodeURIComponent(slug)}/shots/${encodeURIComponent(shotId)}/blender-scene`, yenile ? { yenile: true } : undefined);
    if (res) {
      notify(res.atlandi ? `${shotId}: mevcut sahne korundu.` : `${shotId}: 3B sahne kuruldu.`);
      reload?.();
    }
  };
  return (
    <div className="shot-detail-section">
      <div className="sidebar-label">3B Plan Sahnesi (.blend)</div>
      {shot?.blender_plan && <div className="hint">
        <p>Sahne {shot.blender_plan.durum} · Mekân {shot.location || 'seçilmedi'}</p>
        <p>{shot.blender_plan.varliklar.map(v => v.ad + (v.glb ? ' (GLB)' : ' (GLB yok)')).join(', ') || 'Bağlı varlık yok'}</p>
        <p>Kamera {shot.move || 'varsayılan'} · Işık {shot.lighting || shot.time || 'set ışığı'}</p>
        {shot.blender_plan.onizleme?.map((rel, i) => <a key={rel} href={mediaUrl(slug, rel)} target="_blank" rel="noreferrer">
          <img src={mediaUrl(slug, rel)} width="112" alt={i ? 'Son Blender kadrajı' : 'İlk Blender kadrajı'} />
        </a>)}
      </div>}
      <div className="actions-row" style={{ gap: 8 }}>
        <button type="button" className="btn btn-sm" disabled={call.running} onClick={build}>
          {call.running ? '3B sahne kuruluyor...' : shot?.blender_plan?.durum === 'eskimiş' ? 'Sahneyi yedekle ve güncelle' : 'Plan 3B Sahnesini Kur'}
        </button>
      </div>
      <BlenderCallStatus call={call} runningText={`${shotId} sahnesi kuruluyor.`} doneText="3B sahne hazır." />
    </div>
  );
}
