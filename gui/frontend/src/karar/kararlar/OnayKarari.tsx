import { useState, type JSX } from 'react';

export function OnayKarari({
  karar,
  ad,
  veri,
  gonderiliyor,
  onKarar,
}: {
  karar: string;
  ad: string;
  veri: { ozet?: string };
  gonderiliyor: boolean;
  onKarar: (v: { karar: string; not: string }) => void;
}): JSX.Element {
  const [not, setNot] = useState('');
  const temizNot = not.trim();
  const kapali = gonderiliyor || temizNot.length === 0;

  return (
    <section>
      <h2>{ad}</h2>
      <p className="sub">{veri.ozet ?? 'Onay bekleniyor.'}</p>
      <textarea
        rows={2}
        aria-label="Onay notu"
        placeholder="Onay notu zorunlu"
        value={not}
        onChange={(e) => setNot(e.target.value)}
      />
      <div className="row">
        <button
          className="btn main"
          type="button"
          disabled={kapali}
          onClick={() => {
            if (!kapali) onKarar({ karar, not: temizNot });
          }}
        >
          Onayla
        </button>
      </div>
    </section>
  );
}
