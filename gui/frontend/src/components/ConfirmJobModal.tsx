interface Pending {
  label: string;
  dry: { estimate?: string; stdout?: string };
}

interface Props {
  pending: Pending | null;
  onCancel: () => void;
  onConfirm: () => void;
}

/** Shows what a GPU job will do and how long it may take; nothing starts before the director confirms. */
export function ConfirmJobModal({ pending, onCancel, onConfirm }: Props) {
  if (!pending) return null;
  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label={`${pending.label} onayi`}>
      <div className="modal">
        <div className="modal-head"><strong>{pending.label}: baslatilsin mi?</strong></div>
        <div className="modal-body">
          {pending.dry.estimate && <p>{pending.dry.estimate}</p>}
          {pending.dry.stdout && <pre className="log-console">{pending.dry.stdout.trim()}</pre>}
          <p className="hint">GPU kullanir. Baska bir cekim calisiyorsa sira bekler.</p>
        </div>
        <div className="modal-foot">
          <button className="btn btn-ghost" onClick={onCancel}>Vazgec</button>
          <button className="btn btn-primary" onClick={onConfirm}>Baslat</button>
        </div>
      </div>
    </div>
  );
}
