import { useEffect, useState } from 'react';
import type { Sahne3DParams } from '../../types';
import { Select } from '../ui/Select';

type Hareket = NonNullable<Sahne3DParams['hareket']>;

/** Sunucu ASCII anahtar bekler; etiket Türkçe. */
const RENKLER: { key: string; label: string; hex: string }[] = [
  { key: 'turuncu', label: 'Turuncu', hex: '#ff7a1a' },
  { key: 'kirmizi', label: 'Kırmızı', hex: '#e02020' },
  { key: 'mavi', label: 'Mavi', hex: '#2a6df4' },
  { key: 'yesil', label: 'Yeşil', hex: '#22b04a' },
  { key: 'sari', label: 'Sarı', hex: '#ffd21a' },
  { key: 'mor', label: 'Mor', hex: '#8a3fd1' },
  { key: 'pembe', label: 'Pembe', hex: '#ff6fae' },
  { key: 'beyaz', label: 'Beyaz', hex: '#ffffff' },
  { key: 'gri', label: 'Gri', hex: '#808080' },
  { key: 'altin', label: 'Altın', hex: '#e6b422' },
];

const HAREKETLER: { id: Hareket; label: string }[] = [
  { id: 'sabit', label: 'Sabit' },
  { id: 'yukselme', label: 'Yükselme' },
  { id: 'alcalma', label: 'Alçalma' },
  { id: 'yorunge', label: 'Yörünge' },
];

const HEX_RE = /^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$/;
const MESAFE_VARSAYILAN = 1.5;

export function hexGecerli(v: string): boolean {
  return HEX_RE.test(v.trim());
}

interface Props {
  shotId: string;
  sahne3d?: Sahne3DParams;
  hata?: string | null;
  /** Tüm sözlüğü gönderir (sunucu sözlüğü bütünüyle değiştirir). */
  onPatch: (next: Sahne3DParams) => Promise<void> | void;
}

/** Sahne 3B ana nesne ayarları: renk, ışık saçma, hareket, mesafe. */
export function Sahne3DNesneAyarlari({ shotId, sahne3d, hata, onPatch }: Props) {
  const mevcut = sahne3d || {};
  const renk = (mevcut.nesne_renk || '').toLowerCase();
  const adli = RENKLER.some((r) => r.key === renk);
  const [ozel, setOzel] = useState(renk && !adli ? renk : '');
  const [ozelHata, setOzelHata] = useState<string | null>(null);
  const [emisyon, setEmisyon] = useState<number>(mevcut.emisyon ?? 0);
  const [mesafe, setMesafe] = useState<string>(mevcut.hareket_mesafe != null ? String(mevcut.hareket_mesafe) : '');
  const [mesafeHata, setMesafeHata] = useState<string | null>(null);
  const hareket: Hareket = mevcut.hareket || 'sabit';

  useEffect(() => { setEmisyon(mevcut.emisyon ?? 0); }, [mevcut.emisyon]);
  useEffect(() => { setMesafe(mevcut.hareket_mesafe != null ? String(mevcut.hareket_mesafe) : ''); }, [mevcut.hareket_mesafe]);
  useEffect(() => { if (renk && !adli) setOzel(renk); }, [renk, adli]);

  const renkSec = (key: string) => {
    setOzelHata(null);
    if (renk === key) {
      const { nesne_renk: _kaldir, ...kalan } = mevcut;
      void onPatch(kalan);
      return;
    }
    void onPatch({ ...mevcut, nesne_renk: key });
  };

  const ozelUygula = () => {
    const v = ozel.trim();
    if (!hexGecerli(v)) {
      setOzelHata('Geçersiz renk: #rgb ya da #rrggbb biçiminde yazın (ör. #ff7a1a).');
      return;
    }
    setOzelHata(null);
    void onPatch({ ...mevcut, nesne_renk: v.toLowerCase() });
  };

  const emisyonKaydet = () => {
    if (emisyon === (mevcut.emisyon ?? 0)) return;
    void onPatch({ ...mevcut, emisyon });
  };

  const mesafeKaydet = () => {
    const ham = mesafe.trim();
    if (ham === '') {
      setMesafeHata(null);
      if (mevcut.hareket_mesafe == null) return;
      const { hareket_mesafe: _kaldir, ...kalan } = mevcut;
      void onPatch(kalan);
      return;
    }
    const n = Number(ham);
    if (!Number.isFinite(n) || n < 0.01 || n > 50) {
      setMesafeHata('Mesafe 0.01 ile 50 metre arasında olmalı.');
      return;
    }
    setMesafeHata(null);
    if (n === mevcut.hareket_mesafe) return;
    void onPatch({ ...mevcut, hareket_mesafe: n });
  };

  return (
    <fieldset className="kod-action-row" style={{ marginTop: 6, flexWrap: 'wrap', border: 'none', padding: 0 }}
      aria-label={`${shotId} 3B ayarları`}>
      <legend className="sidebar-label" style={{ padding: 0 }}>3B ayarları</legend>
      <div role="group" aria-label={`${shotId} nesne rengi`} style={{ display: 'flex', gap: 4, alignItems: 'center', flexWrap: 'wrap' }}>
        {RENKLER.map((r) => (
          <button
            key={r.key}
            type="button"
            title={r.label}
            aria-label={`${shotId} renk ${r.label}`}
            aria-pressed={renk === r.key}
            onClick={() => renkSec(r.key)}
            data-yuvarlak
            style={{
              width: 20, height: 20, borderRadius: '50%', background: r.hex, cursor: 'pointer',
              border: renk === r.key ? '2px solid currentColor' : '1px solid rgba(128,128,128,.6)',
            }}
          />
        ))}
        <input
          className="shot-file-select mono"
          style={{ width: 90 }}
          aria-label={`${shotId} özel renk`}
          placeholder="Özel #hex"
          value={ozel}
          onChange={(e) => { setOzel(e.target.value); setOzelHata(null); }}
          onKeyDown={(e) => { if (e.key === 'Enter') ozelUygula(); }}
        />
        <button type="button" className="btn btn-sm" onClick={ozelUygula}>Özel rengi uygula</button>
      </div>
      {ozelHata && <span role="alert" className="hint" style={{ color: 'var(--danger, #c0392b)' }}>{ozelHata}</span>}

      <label className="hint" style={{ display: 'inline-flex', gap: 6, alignItems: 'center' }}>
        Işık saçma
        <input
          type="range"
          min={0}
          max={5}
          step={0.5}
          aria-label={`${shotId} ışık saçma`}
          value={emisyon}
          onChange={(e) => setEmisyon(Number(e.target.value))}
          onPointerUp={emisyonKaydet}
          onKeyUp={emisyonKaydet}
          onBlur={emisyonKaydet}
        />
        <span className="mono">{emisyon}</span>
      </label>

      <Select
        className="shot-file-select mono"
        aria-label={`${shotId} nesne hareketi`}
        value={hareket}
        onChange={(v) => void onPatch({ ...mevcut, hareket: v as Hareket })}
      >
        {HAREKETLER.map((h) => <option key={h.id} value={h.id}>Hareket: {h.label}</option>)}
      </Select>

      {hareket !== 'sabit' && (
        <input
          className="shot-file-select mono"
          type="number"
          min={0.01}
          max={50}
          step={0.1}
          style={{ width: 130 }}
          aria-label={`${shotId} hareket mesafesi (m)`}
          title="Hareket mesafesi, metre (0.01 ile 50)"
          placeholder={`Mesafe m (${MESAFE_VARSAYILAN})`}
          value={mesafe}
          onChange={(e) => setMesafe(e.target.value)}
          onBlur={mesafeKaydet}
        />
      )}
      {mesafeHata && <span role="alert" className="hint" style={{ color: 'var(--danger, #c0392b)' }}>{mesafeHata}</span>}
      {hata && <span role="alert" className="hint" style={{ color: 'var(--danger, #c0392b)' }}>{hata}</span>}
    </fieldset>
  );
}
