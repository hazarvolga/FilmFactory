import { useEffect, useId, useRef, useState } from 'react';
import { muzikModuYaz, type MuzikModu } from '../../../lib/uretimDurum';

interface Props {
  slug: string;
  mod: MuzikModu;
  /** Yazım başarılı: sayfa `uretim-durum`u hemen (tek) okur. */
  onDegisti: () => void;
  notify: (msg: string) => void;
}

const SECENEKLER: ReadonlyArray<{ mod: MuzikModu; ad: string; aciklama: string }> = [
  { mod: 'music_first', ad: 'Music-First', aciklama: 'tema ve tempo çekimden önce, Skor\'da kesime göre son ayar' },
  { mod: 'picture_first', ad: 'Picture-First', aciklama: 'Animatik\'te geçici müzik, skor picture lock\'tan sonra' },
];

const hataMetni = (e: unknown) => (e instanceof Error && e.message.trim() ? e.message : 'Müzik sırası kaydedilemedi.');

/**
 * Film başına müzik sırası (Brief). Yalnız kullanıcının tıklamasıyla `PUT /muzik-modu` yazar; hata olursa seçim eski
 * değere döner. Şerit sırasını ve pilotu değiştirmez (R13): yalnız Skor'un yumuşak ön koşulu ve metinler.
 */
export function MuzikModuAnahtari({ slug, mod, onDegisti, notify }: Props) {
  const [secili, setSecili] = useState<MuzikModu>(mod);
  const [yaziyor, setYaziyor] = useState(false);
  const surer = useRef(false);
  const ad = useId();
  useEffect(() => { if (!surer.current) setSecili(mod); }, [mod]);

  const degistir = async (yeni: MuzikModu) => {
    if (surer.current || yeni === secili) return;
    const eski = secili;
    surer.current = true;
    setSecili(yeni);
    setYaziyor(true);
    try {
      await muzikModuYaz(slug, yeni);
      onDegisti();
    } catch (e) {
      setSecili(eski);
      notify(hataMetni(e));
    } finally {
      surer.current = false;
      setYaziyor(false);
    }
  };

  return (
    <fieldset className="akis-muzik-modu" role="radiogroup" aria-label="Müzik sırası" disabled={yaziyor}>
      <legend>Müzik sırası</legend>
      {SECENEKLER.map((s) => (
        <label key={s.mod} className="akis-muzik-secenek">
          <input type="radio" name={ad} value={s.mod} checked={secili === s.mod} onChange={() => { void degistir(s.mod); }} />
          <span><b>{s.ad}</b>: {s.aciklama}</span>
        </label>
      ))}
    </fieldset>
  );
}
