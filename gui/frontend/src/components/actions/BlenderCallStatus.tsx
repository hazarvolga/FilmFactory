import { pathValues, type BlenderCallState } from './useBlenderCall';

interface Props {
  call: BlenderCallState<unknown>;
  runningText: string;
  doneText: string;
}

/** Ortak durum satırı: uzun bekleme çubuğu, GPU meşgul uyarısı, hata ve sonuç yolları. */
export function BlenderCallStatus({ call, runningText, doneText }: Props) {
  return (
    <>
      {call.running && (
        <div className="actions-row" style={{ gap: 8 }} role="status">
          <span className="preview-loading-track"><span className="preview-loading-bar" /></span>
          <span className="hint">{runningText} Blender çalışıyor, 3 dakikaya kadar sürebilir; sayfayı kapatmayın.</span>
        </div>
      )}
      {call.error && (
        <div className={call.busy ? 'banner-warn' : 'banner-danger'} role={call.busy ? 'status' : 'alert'} style={{ marginBottom: 0 }}>
          <span>{call.error}</span>
        </div>
      )}
      {call.result !== null && !call.running && (
        <div className="hint" role="status">
          {doneText}{pathValues(call.result).map((p) => <span key={p} className="mono" style={{ display: 'block' }}>{p}</span>)}
        </div>
      )}
    </>
  );
}
