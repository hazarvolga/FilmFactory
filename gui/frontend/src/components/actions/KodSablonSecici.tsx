import type { KodSablon } from './ShotEngineControls';
import { Select } from '../ui/Select';

export const SABLON_ETIKETLERI: { id: KodSablon; label: string }[] = [
  { id: 'pafta', label: 'Bilgi kartı' },
  { id: 'baslik', label: 'Başlık' },
  { id: 'veri', label: 'Veri' },
  { id: 'jenerik', label: 'Jenerik' },
  { id: 'mimari', label: 'Mimari 3B' },
  { id: 'sahne3d', label: 'Sahne 3B' },
];

interface Props {
  shotId: string;
  value: KodSablon;
  otomatik: boolean;
  hata?: string | null;
  onChange: (next: KodSablon) => void;
}

/** Kod motoru şablon seçici: etkin şablonu gösterir, otomatikse işaretler. */
export function KodSablonSecici({ shotId, value, otomatik, hata, onChange }: Props) {
  return (
    <span style={{ display: 'inline-flex', flexDirection: 'column', gap: 2 }}>
      <Select
        className="shot-file-select mono"
        aria-label={`${shotId} kod şablonu`}
        value={value}
        onChange={(v) => onChange(v as KodSablon)}
      >
        {SABLON_ETIKETLERI.map((s) => (
          <option key={s.id} value={s.id}>
            {s.label}{otomatik && s.id === value ? ' (otomatik)' : ''}
          </option>
        ))}
      </Select>
      <span className="hint" style={{ fontSize: 11 }}>
        {otomatik
          ? 'Otomatik: şablonu sistem planın içeriğine göre seçti. Listeden seçerseniz seçiminiz kaydedilir ve sabitlenir.'
          : 'Elle seçildi: bu plan her zaman bu şablonla üretilir.'}
      </span>
      {hata && <span role="alert" className="hint" style={{ color: 'var(--danger, #c0392b)', fontSize: 11 }}>{hata}</span>}
    </span>
  );
}
