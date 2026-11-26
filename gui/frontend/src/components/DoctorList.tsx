import type { DoctorResult } from '../types';

/** `sinema.py doctor` rows: what is ready, what is missing and why it matters. */
export function DoctorList({ doctor }: { doctor: DoctorResult }) {
  return (
    <>
      {doctor.ace_step_capabilities.missing_fsq_reason && (
        <div className="banner-warn"><span>{doctor.ace_step_capabilities.missing_fsq_reason}</span></div>
      )}
      <div className="queue-list">
        {doctor.items.map((item, i) => (
          <div key={`${item.ad}-${i}`} className="queue-row doctor-row">
            <span className={`gate-chip ${item.ok ? 'gate-done' : item.seviye === 'ZORUNLU' ? 'gate-skip' : 'gate-wait'}`}>
              {item.seviye}
            </span>
            <strong>{item.ad}</strong>
            <span className="mono doctor-detail" title={item.ne_icin}>{item.detay}</span>
            <span className={`mono ${item.ok ? 'ok-text' : 'warn-text'}`}>{item.ok ? 'HAZIR' : 'EKSIK'}</span>
          </div>
        ))}
      </div>
    </>
  );
}
