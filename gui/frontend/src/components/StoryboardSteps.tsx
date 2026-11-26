import type { IntentOverview, StoryboardData } from '../types';

interface Props {
  data: StoryboardData;
  intent: IntentOverview | null;
  onBuildBoard: () => void;
}

interface Step {
  label: string;
  done: boolean;
  hint: string;
}

/** The five storyboard steps in order, with what to do next in plain words (no command line). */
export function StoryboardSteps({ data, intent, onBuildBoard }: Props) {
  const shots = data.shots;
  const n = shots.length;
  const niyetOk = intent?.zorunlu ? intent.shots.filter((s) => s.state === 'ok').length : n;
  const withFrame = shots.filter((s) => s.keyframe).length;
  const twoFrame = intent?.shots.filter((s) => s.two_frame) || [];
  const endOk = twoFrame.filter((s) => s.end_keyframe).length;
  const eyeOk = shots.filter((s) => s.approval_status === 'ok' || (s.gates.bakis_yonu && s.gates.anatomi && s.gates.fizik)).length;
  const boardReady = data.boards.length > 0;
  const sbGate = data.approvals?.kapilar.find((k) => k.ad === 'storyboard');
  const sbOk = Boolean(sbGate) && !sbGate?.sorun;
  const sbRequired = Boolean(data.approvals?.zorunlu);

  const steps: Step[] = [
    { label: 'Plan niyetleri', done: niyetOk === n,
      hint: `${niyetOk}/${n} onayli. Karta tiklayin, cumlenizi yazin ve "Niyeti onayla" deyin.` },
    { label: 'Kareler', done: withFrame === n && endOk === twoFrame.length,
      hint: `${withFrame}/${n} keyframe${twoFrame.length ? `, ${endOk}/${twoFrame.length} bitis karesi` : ''}. Kartta "Keyframe uret".` },
    { label: 'Goz denetimi', done: eyeOk === n,
      hint: `${eyeOk}/${n} kare. Her kartta Bakis yonu, Anatomi ve Fizik rozetlerini kontrol edip isaretleyin.` },
    { label: 'Pafta', done: boardReady, hint: boardReady ? 'Pafta hazir.' : 'Kareler tamamsa paftayi olusturun.' },
    { label: 'Storyboard onayi', done: sbOk, hint: sbRequired
        ? 'Paftaya bakip asagidaki onay kutusuna kendi notunuzu yazin.'
        : 'Bu film eski hatta: onay kutusu yok. Paftaya bakip kareleri kontrol etmeniz yeterli.' },
  ];
  const next = steps.findIndex((s) => !s.done);

  return (
    <nav className="sb-steps panel" aria-label="Storyboard adimlari">
      <ol>
        {steps.map((s, i) => (
          <li key={s.label} className={s.done ? 'done' : i === next ? 'next' : ''} aria-current={i === next ? 'step' : undefined}>
            <span className="sb-num">{s.done ? '\u2713' : i + 1}</span>
            <span>{s.label}</span>
          </li>
        ))}
      </ol>
      {next >= 0 ? (
        <div className="sb-next">
          <span><strong>Siradaki:</strong> {steps[next].hint}</span>
          {steps[next].label === 'Pafta' && <button className="btn btn-sm btn-primary" onClick={onBuildBoard}>Pafta olustur</button>}
        </div>
      ) : (
        <div className="sb-next"><span>Storyboard tamam. Muzik ve cekim adimlarina gecebilirsiniz.</span></div>
      )}
    </nav>
  );
}
