import { useState, type JSX } from 'react';

export function SinopsisKarari({
  veri,
  gonderiliyor,
  onKarar,
  onYenidenYaz,
}: {
  veri: { metin: string };
  gonderiliyor: boolean;
  onKarar: (v: { karar: 'sinopsis'; not: string; metin?: string }) => void;
  onYenidenYaz: () => void;
}): JSX.Element {
  const [metin, setMetin] = useState(veri.metin ?? '');
  const [not, setNot] = useState('');

  const temizNot = not.trim();
  const onayKapali = gonderiliyor || temizNot.length === 0;

  const onayla = () => {
    if (onayKapali) return;
    if (metin !== veri.metin) {
      onKarar({ karar: 'sinopsis', not: temizNot, metin });
    } else {
      onKarar({ karar: 'sinopsis', not: temizNot });
    }
  };

  return (
    <section>
      <h2>Sinopsis</h2>
      <p className="sub">
        Sinopsis taslağı yazıldı. Okuyup düzenleyin, sonra onaylayın. Onaylarsanız
        pilot mastera kadar durmaz; H3 çekimi GPU bütçesi içinde kendiliğinden
        başlar.
      </p>
      <div className="card">
        <textarea
          aria-label="Sinopsis metni"
          className="story"
          rows={6}
          value={metin}
          onChange={(e) => setMetin(e.target.value)}
        />
      </div>
      <textarea
        rows={2}
        aria-label="Onay notu"
        placeholder="Onay notu zorunlu: hikâye onayı sizin sözünüzle kaydedilir."
        value={not}
        onChange={(e) => setNot(e.target.value)}
      />
      <div className="row">
        <button
          className="btn main"
          type="button"
          disabled={onayKapali}
          onClick={onayla}
        >
          Sinopsisi onayla ve mastera kadar ilerle
        </button>
        <button
          className="btn"
          type="button"
          disabled={gonderiliyor}
          onClick={onYenidenYaz}
        >
          Yeniden yaz
        </button>
      </div>
    </section>
  );
}
