import { dramaturjiPaketi, ondalikTr, tempoDurumu, type TurAd } from '../../lib/briefTemel';

interface Props {
  sure: string;
  plan: string;
  tur: TurAd | '';
}

/** Süre / plan sayısı canlı tempo ipucu ve türe göre otomatik seçilen dramaturji paketi (salt okunur). */
export function TempoIpucu({ sure, plan, tur }: Props) {
  const tempo = tempoDurumu(sure, plan);
  return (
    <div className="tempo-satir">
      {tempo && (
        <p className={`hint tempo-ipucu ${tempo.tutarli ? 'tempo-ok' : 'tempo-warn'}`} role="status" data-testid="tempo-ipucu">
          Ortalama plan süresi {ondalikTr(tempo.ortalamaSn)} sn{' · '}
          <strong>{tempo.tutarli ? 'tempo tutarlı' : 'tempo sıra dışı, süreyi ya da plan sayısını gözden geçirin'}</strong>
        </p>
      )}
      <p className="hint" data-testid="dramaturji-paketi">Dramaturji paketi: <span className="mono">{dramaturjiPaketi(tur)}</span></p>
    </div>
  );
}
