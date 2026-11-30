import { hikayeAdimlari, hikayeBaglamSatiri, temelBayatMi } from '../../lib/hikayeAdim';
import { durumClass, type Story } from '../../lib/story';

interface Props {
  story: Story | null;
  briefMd: string;
  projeEnBoy: string;
  anlatimVar: boolean;
}

/** Hikâye Zinciri sekmesinin üstü: Temel Bilgiler bağlamı, bayat uyarısı, tek adım göstergesi. */
export function HikayeUst({ story, briefMd, projeEnBoy, anlatimVar }: Props) {
  const baglam = hikayeBaglamSatiri(briefMd, projeEnBoy);
  const adimlar = hikayeAdimlari(story, anlatimVar);
  return (
    <div className="hikaye-ust">
      {baglam && <p className="hint hikaye-baglam" data-testid="hikaye-baglam">{baglam}</p>}
      {temelBayatMi(story) && (
        <div className="banner-warn" role="status" data-testid="temel-bayat">
          <span>Temel bilgiler değişti, hikâye zincirini gözden geçirin</span>
        </div>
      )}
      <ol className="hikaye-adimlar" aria-label="Hikâye zinciri adımları">
        {adimlar.map((a, i) => (
          <li key={a.id} className={`hikaye-adim ${a.durum === 'bos' ? '' : durumClass(a.durum)}`} data-testid={`adim-${a.id}`}>
            <span className="hikaye-adim-no">{i + 1}</span>
            <span className="hikaye-adim-ad">{a.ad}</span>
            <span className="hint hikaye-adim-not">{a.not}</span>
          </li>
        ))}
      </ol>
    </div>
  );
}
