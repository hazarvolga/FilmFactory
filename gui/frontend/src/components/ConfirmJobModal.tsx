interface Pending {
  label: string;
  dry: { estimate?: string; stdout?: string };
}

interface Props {
  pending: Pending | null;
  onCancel: () => void;
  onConfirm: () => void;
  /** Alt bilgi satırı; verilmezse GPU uyarısı gösterilir (CPU ya da ücretli bulut işleri kendi metnini verir). */
  hint?: string;
}

/** Shows what a GPU job will do and how long it may take; nothing starts before the director confirms. */
export function ConfirmJobModal({ pending, onCancel, onConfirm, hint }: Props) {
  if (!pending) return null;
  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label={`${pending.label} onayi`}>
      <div className="modal">
        <div className="modal-head"><strong>{pending.label}: başlatılsın mı?</strong></div>
        <div className="modal-body">
          {pending.dry.estimate && <p>{pending.dry.estimate}</p>}
          {pending.dry.stdout && <pre className="log-console">{pending.dry.stdout.trim()}</pre>}
          <p className="hint">{hint ?? 'GPU kullanır. Başka bir çekim çalışıyorsa sıra bekler.'}</p>
        </div>
        <div className="modal-foot">
          <button className="btn btn-ghost" onClick={onCancel}>Vazgeç</button>
          <button className="btn btn-primary" onClick={onConfirm}>Başlat</button>
        </div>
      </div>
    </div>
  );
}
