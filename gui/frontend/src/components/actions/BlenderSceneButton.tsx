import { BlenderCallStatus } from './BlenderCallStatus';
import { useBlenderCall } from './useBlenderCall';

interface Props { slug: string; shotId: string; notify: (msg: string) => void }

/** Katman 2: plan için 3B .blend sahnesi (mekanın Master Set'ini miras alır). Eşzamanlı, 409 = GPU meşgul. */
export function BlenderSceneButton({ slug, shotId, notify }: Props) {
  const call = useBlenderCall<Record<string, unknown>>('Plan 3B sahnesi kurulamadı');
  const build = async () => {
    const res = await call.run(`/api/projects/${encodeURIComponent(slug)}/shots/${encodeURIComponent(shotId)}/blender-scene`);
    if (res) notify(`${shotId}: 3B sahne kuruldu.`);
  };
  return (
    <div className="shot-detail-section">
      <div className="sidebar-label">3B Plan Sahnesi (.blend)</div>
      <div className="actions-row" style={{ gap: 8 }}>
        <button type="button" className="btn btn-sm" disabled={call.running} onClick={build}>
          {call.running ? '3B sahne kuruluyor...' : 'Plan 3B Sahnesini Kur'}
        </button>
      </div>
      <BlenderCallStatus call={call} runningText={`${shotId} sahnesi kuruluyor.`} doneText="3B sahne hazır." />
    </div>
  );
}
