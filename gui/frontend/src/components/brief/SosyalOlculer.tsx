import { dogrulamaRozeti, guvenliAlanMetni } from '../../lib/briefTemel';
import type { SosyalProfil } from '../../lib/story';

interface Props {
  profil: SosyalProfil | null;
  /** Son kayıttan gelen tek satırlık durum (ne ayarlandı ya da neden ayarlanamadı). */
  durum?: string;
  /** Kayıtlı en-boy uygulanamadıysa true: durum satırı uyarı rengiyle gösterilir. */
  durumUyari?: boolean;
}

/** Tür = Sosyal medya: Yayın hedefinden türeyen ölçüler (salt okunur). Yönetmenin ölçü bilmesi gerekmez. */
export function SosyalOlculer({ profil, durum = '', durumUyari = false }: Props) {
  if (!profil) return <p className="hint" data-testid="sosyal-olculer-yukleniyor">Ölçüler okunuyor...</p>;
  const sure = `önerilen azami ${profil.max_sure_sn} sn`;
  const satirlar: [string, string][] = [
    ['En-boy', profil.aspect],
    ['Master', profil.master_res],
    ['Önizleme', profil.preview_res],
    ['Süre', `${sure}, varsayılan ${profil.varsayilan_sure_sn} sn`],
    ['Kanca', `ilk ${profil.kanca_sn} sn`],
    ['Güvenli alan', guvenliAlanMetni(profil.guvenli_alan)],
  ];
  return (
    <div className="panel sosyal-olculer" data-testid="sosyal-olculer" style={{ padding: '10px 12px', marginTop: 8 }}>
      <div className="panel-title">
        <span>Ölçüler (otomatik){profil.hedef ? `: ${profil.hedef}` : ''}</span>
        <span className={`gate-badge ${profil.dogrulandi ? 'pass' : 'wait'}`} data-testid="sosyal-dogrulama" title={profil.dogrulama_notu || undefined}>
          {dogrulamaRozeti(profil)}
        </span>
      </div>
      <dl className="sosyal-olculer-liste" style={{ display: 'grid', gridTemplateColumns: 'max-content 1fr', gap: '2px 12px', margin: 0 }}>
        {satirlar.map(([ad, deger]) => (
          <div key={ad} style={{ display: 'contents' }}>
            <dt className="hint">{ad}</dt>
            <dd className="mono" style={{ margin: 0 }}>{deger}</dd>
          </div>
        ))}
      </dl>
      {durum && (
        <p className={`hint ${durumUyari ? 'warn-text' : ''}`} role="status" data-testid="sosyal-durum" style={{ marginBottom: 0 }}>{durum}</p>
      )}
    </div>
  );
}
