import { useId, useState } from 'react';
import { FIELDS } from '../../lib/brief';

/** Üretim hattında doğrudan tüketicisi olmayan satırlar: yönetmene "etkiler" denmez (eski BriefForm ile aynı). */
const BAGLI_DEGIL: Record<string, string> = {
  ton: "Yalnız Kurgu 'otomatik' iken kurgu stilini seçmek için kullanılır.",
  referans: 'Henüz üretime bağlı değil: öneri ve onay özetinde yer alır.',
  zorunlu: 'Henüz üretime bağlı değil: anlatım yoksa taslağa kopyalanır.',
  izleyici: 'Henüz üretime bağlı değil: anlatım yoksa taslağa kopyalanır.',
  ses: 'Henüz üretime bağlı değil: anlatım yoksa taslağa kopyalanır.',
  muzik: 'Henüz üretime bağlı değil: anlatım yoksa taslağa kopyalanır.',
  yasak: "Henüz üretime bağlı değil: görsel yasaklar için Look ekranındaki 'Bu filmde hiç görünmemesi gerekenler' alanını kullanın.",
};

export const KURGU_ETIKETLERI: Record<string, string> = {
  otomatik: 'Otomatik (ton ve süreden öner)',
  duz: 'Düz kurgu',
  murch: 'Walter Murch (duygusal ritim)',
  schoonmaker: 'Thelma Schoonmaker (enerjik kesme)',
  kahn: 'Michael Kahn (klasik anlatı)',
  menke: 'Sally Menke (diyalog & gerilim)',
  'lee-smith': 'Lee Smith (paralel gerilim)',
  sixel: 'Margaret Sixel (yüksek kinetik)',
  walker: 'Joe Walker (atmosferik & derin)',
  machliss: 'Paul Machliss (müzik-senkron)',
  allen: 'Dede Allen (sert geçiş)',
  eisenstein: 'Eisenstein (çarpışan montaj)',
  godard: 'Godard (jump-cut & ritim)',
  tarkovsky: 'Tarkovsky (uzun plan & nefes)',
  kurosawa: 'Kurosawa (hareket & aksiyon)',
  'fragman-evi': 'Fragman Evi (hızlı vurgu)',
};
const OZEL = '__ozel__';

function KurguSecimi({ deger, saltOkunur, onDegis }: { deger: string; saltOkunur: boolean; onDegis: (v: string) => void }) {
  const id = useId();
  const temiz = deger.trim();
  const [ozelKip, setOzelKip] = useState(false);
  const bilinen = temiz === '' || temiz in KURGU_ETIKETLERI;
  const ozel = ozelKip || !bilinen;
  return (
    <>
      <label htmlFor={id} className="alan-etiket">Kurgu tarzı</label>
      <select id={id} className="giris" disabled={saltOkunur} value={ozel ? OZEL : temiz}
        onChange={(e) => {
          if (e.target.value === OZEL) { setOzelKip(true); return; }
          setOzelKip(false);
          onDegis(e.target.value);
        }}>
        <option value="">Seçilmedi (düz kurgu)</option>
        {Object.entries(KURGU_ETIKETLERI).map(([k, etiket]) => <option key={k} value={k}>{etiket}</option>)}
        <option value={OZEL}>Özel tarz yaz…</option>
      </select>
      {ozel && <input className="giris" aria-label="Kurgu tarzı (özel)" placeholder="Özel kurgu ritmi yazın"
        value={deger} readOnly={saltOkunur} onChange={(e) => onDegis(e.target.value)} />}
    </>
  );
}

/** Başlangıç'ın tek brief alanı: yardım, "Taslaktan" etiketi, dayanak, bağlılık notu ve seçenek çipleri. */
export function BriefAlani({ anahtar, etiket, deger, saltOkunur, taslak, dayanak, tamSatir, onDegis }: {
  anahtar: string;
  etiket: string;
  deger: string;
  saltOkunur: boolean;
  taslak: boolean;
  dayanak?: string;
  tamSatir?: boolean;
  onDegis: (v: string) => void;
}) {
  const id = useId();
  const meta = FIELDS.find((f) => f.key === anahtar);
  const secenekler = anahtar === 'kurgu' ? [] : meta?.options ?? [];
  return (
    <div className={`brief-alan${tamSatir ? ' brief-tam-satir' : ''}`}>
      {anahtar === 'kurgu' ? <KurguSecimi deger={deger} saltOkunur={saltOkunur} onDegis={onDegis} /> : (
        <>
          <label htmlFor={id} className="alan-etiket">{etiket}</label>
          <input id={id} className="giris" value={deger} readOnly={saltOkunur}
            placeholder={meta?.placeholder} title={meta?.help} onChange={(e) => onDegis(e.target.value)} />
        </>
      )}
      {taslak && <span className="chip taslak-etiket">Taslaktan</span>}
      {taslak && dayanak && <p className="muted" data-testid={`dayanak-${anahtar}`}>Dayanak: “{dayanak}”</p>}
      {BAGLI_DEGIL[anahtar] && <p className="muted" data-testid={`bagli-degil-${anahtar}`}>{BAGLI_DEGIL[anahtar]}</p>}
      {secenekler.length > 0 && !saltOkunur && (
        <div className="row" role="group" aria-label={`${etiket} seçenekleri`}>
          {secenekler.map((s) => (
            <button key={s} type="button" className="btn small" aria-pressed={deger === s} onClick={() => onDegis(s)}>{s}</button>
          ))}
        </div>
      )}
    </div>
  );
}
