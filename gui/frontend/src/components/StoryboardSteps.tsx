import type { IntentOverview, StoryboardData } from '../types';

interface Props {
  data: StoryboardData;
  intent: IntentOverview | null;
  onBuildBoard: () => void;
  onApproveAllNiyet?: () => void;
  approvingAllNiyet?: boolean;
}

interface Step {
  label: string;
  done: boolean;
  hint: string;
}

/** The five storyboard steps in order, with what to do next in plain words (no command line). */
export function StoryboardSteps({ data, intent, onBuildBoard, onApproveAllNiyet, approvingAllNiyet = false }: Props) {
  const shots = data.shots;
  const n = shots.length;
  const niyetOk = intent?.zorunlu ? intent.shots.filter((s) => s.state === 'ok').length : n;
  const approvableNiyet = intent?.zorunlu
    ? intent.shots.filter((s) => Boolean(s.card) && !s.question && s.state !== 'ok').length
    : 0;
  // Keyframe ve göz denetimi yalnız AI (H3) planları içindir; Blender/kod planları keyframe gerektirmez.
  const kfShots = shots.filter((s) => (s.engine ?? 'h3') === 'h3');
  const nk = kfShots.length;
  const withFrame = kfShots.filter((s) => s.keyframe).length;
  const twoFrame = intent?.shots.filter((s) => s.two_frame) || [];
  const endOk = twoFrame.filter((s) => s.end_keyframe).length;
  const eyeOk = kfShots.filter((s) => s.approval_status === 'ok' || (s.gates.bakis_yonu && s.gates.anatomi && s.gates.fizik)).length;
  const boardReady = data.boards.length > 0;
  const sbGate = data.approvals?.kapilar.find((k) => k.ad === 'storyboard');
  const sbOk = Boolean(sbGate) && !sbGate?.sorun;
  const sbRequired = Boolean(data.approvals?.zorunlu);

  const steps: Step[] = [
    { label: 'Plan niyetleri', done: niyetOk === n,
      hint: `${niyetOk}/${n} onaylı. Karta tıklayın, cümlenizi yazın ve "Niyeti onayla" deyin.` },
    { label: 'Kareler', done: nk === 0 || (withFrame === nk && endOk === twoFrame.length),
      hint: nk === 0 ? 'Bu filmde keyframe gerekmez (Blender/kod planları).' : `${withFrame}/${nk} keyframe${twoFrame.length ? `, ${endOk}/${twoFrame.length} bitiş karesi` : ''}. Kartta "Keyframe üret".` },
    { label: 'Göz denetimi', done: nk === 0 || eyeOk === nk,
      hint: nk === 0 ? 'Bu filmde göz denetimi gerekmez (keyframe yok).' : `${eyeOk}/${nk} kare. Her kartta Bakış yönü, Anatomi ve Fizik rozetlerini kontrol edip işaretleyin.` },
    { label: 'Pafta', done: boardReady, hint: boardReady ? 'Pafta hazır.' : 'Kareler tamamsa paftayı oluşturun.' },
    { label: 'Storyboard onayı', done: sbOk, hint: sbRequired
        ? 'Paftaya bakıp aşağıdaki onay kutusuna kendi notunuzu yazın.'
        : 'Bu film eski hatta: onay kutusu yok. Paftaya bakıp kareleri kontrol etmeniz yeterli.' },
  ];
  const next = steps.findIndex((s) => !s.done);

  return (
    <nav className="sb-steps panel" aria-label="Storyboard adımları">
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
          <span><strong>Sıradaki:</strong> {steps[next].hint}</span>
          {approvableNiyet > 0 && onApproveAllNiyet && (
            <button className="btn btn-sm btn-primary" disabled={approvingAllNiyet} onClick={onApproveAllNiyet}>
              {approvingAllNiyet ? 'Onaylanıyor...' : `Tüm niyetleri onayla (${approvableNiyet})`}
            </button>
          )}
          {steps[next].label === 'Pafta' && <button className="btn btn-sm btn-primary" onClick={onBuildBoard}>Pafta Oluştur</button>}
        </div>
      ) : (
        <div className="sb-next"><span>Storyboard tamam. Müzik ve çekim adımlarına geçebilirsiniz.</span></div>
      )}
    </nav>
  );
}
