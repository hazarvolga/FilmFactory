import { sayfaDurumEtiketi, type SayfaAdim } from '../../lib/akisSayfa';

interface Props {
  adim: SayfaAdim;
  sira: number;
  toplam: number;
  simdiMi: boolean;
}

/** Menünün altında tek satır, üç sütun: adım adı · açıklama · "Şimdi · adım n/8". */
export function BaslikSatiri({ adim, sira, toplam, simdiMi }: Props) {
  const etiket = simdiMi ? 'Şimdi' : sayfaDurumEtiketi(adim.durum);
  return (
    <section className="akis-baslik" data-testid="akis-baslik" aria-live="polite">
      <h2 className="akis-baslik-ad">{adim.ad}</h2>
      <p className="akis-baslik-aciklama">{adim.aciklama}</p>
      <p className={`akis-baslik-durum d-${adim.durum}`}>{etiket} · adım {sira}/{toplam}</p>
    </section>
  );
}
