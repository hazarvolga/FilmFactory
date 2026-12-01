import { useRef, useState } from 'react';
import { apiFetch } from '../../api';
import { useJobSubscription } from '../../hooks/useJob';
import { describeBlenderError } from '../../lib/blenderErrors';
import { sonHataSatiri } from '../../lib/sonHataSatiri';
import { ConfirmJobModal } from '../ConfirmJobModal';
import { Select } from '../ui/Select';

interface Props {
  slug: string;
  shotId: string;
  notify: (msg: string) => void;
  reload: () => void;
  onJobStarted?: (jobId: string) => void;
}

type Motor = 'eevee' | 'cycles';

interface ProvaYaniti {
  ok: boolean;
  exit_code: number;
  kare?: number | null;
  resolution?: string | null;
  estimated_minutes?: number | null;
  ram_preflight?: { available_gb?: number } | null;
  gpu_status?: { busy?: boolean; active_job_label?: string | null } | null;
  confirm_token?: string | null;
  stdout?: string;
  stderr?: string;
}

interface Bekleyen {
  govde: { plan: string; motor: Motor; codec: 'h264' };
  token: string;
  ozet: string;
  stdout?: string;
}

/** Prova yanıtından onay penceresindeki tek satırlık özet: süre, kare, çözünürlük, RAM ve GPU durumu. */
function provaOzeti(p: ProvaYaniti, motor: Motor): string {
  const parcalar = [
    p.estimated_minutes != null ? `Tahmini süre ~${p.estimated_minutes} dk` : 'Süre tahmini yok',
    p.kare ? `${p.kare} kare` : null,
    p.resolution || null,
    `Motor ${motor} · h264`,
    p.ram_preflight?.available_gb != null ? `Boş RAM ${p.ram_preflight.available_gb.toFixed(1)} GB` : null,
    p.gpu_status?.busy ? `GPU meşgul (${p.gpu_status.active_job_label || 'başka iş'}), sıra bekler` : null,
  ];
  return parcalar.filter(Boolean).join(' · ');
}

/** Blender motorlu tek planın çekimi: önce prova (süre tahmini + onay jetonu), yönetmen onaylarsa başlatır. */
export function BlenderShootButton({ slug, shotId, notify, reload, onJobStarted }: Props) {
  const [motor, setMotor] = useState<Motor>('eevee');
  /** Prova ya da başlatma isteği yanıt bekliyor; ana düğme kilitli. */
  const [mesgul, setMesgul] = useState<false | 'prova' | 'baslat'>(false);
  const [calisiyor, setCalisiyor] = useState(false);
  const [bekleyen, setBekleyen] = useState<Bekleyen | null>(null);
  const [provaHatasi, setProvaHatasi] = useState<string | null>(null);
  const [busyNotice, setBusyNotice] = useState<string | null>(null);
  const kilit = useRef(false);
  const jobSub = useJobSubscription();

  const hataGoster = (err: unknown, yedek: string) => {
    const h = describeBlenderError(err, yedek);
    if (h.busy) setBusyNotice(h.message);
    else notify(h.message);
  };

  const prova = async () => {
    if (kilit.current) return;
    kilit.current = true;
    setMesgul('prova');
    setProvaHatasi(null);
    setBusyNotice(null);
    const govde = { plan: shotId, motor, codec: 'h264' as const };
    try {
      const p = await apiFetch<ProvaYaniti>(`/api/projects/${slug}/shoot/blender/dry-run`, {
        method: 'POST', body: JSON.stringify(govde),
      });
      if (!p.ok || !p.confirm_token) {
        const neden = sonHataSatiri(`${p.stdout || ''}\n${p.stderr || ''}`.split('\n'));
        setProvaHatasi(neden || `Prova başarısız (kod ${p.exit_code}).`);
        return;
      }
      setBekleyen({ govde, token: p.confirm_token, ozet: provaOzeti(p, motor), stdout: p.stdout });
    } catch (err) {
      hataGoster(err, 'Blender provası çalıştırılamadı');
    } finally {
      kilit.current = false;
      setMesgul(false);
    }
  };

  const baslat = async () => {
    if (!bekleyen || kilit.current) return;
    const { govde, token } = bekleyen;
    kilit.current = true;
    setBekleyen(null);
    setMesgul('baslat');
    try {
      const res = await apiFetch<{ job_id: string }>(`/api/projects/${slug}/shoot/blender/start`, {
        method: 'POST', body: JSON.stringify({ ...govde, confirm_token: token }),
      });
      setCalisiyor(true);
      onJobStarted?.(res.job_id);
      notify(`${shotId}: Blender çekimi başladı (${govde.motor}).`);
      const satirlar: string[] = [];
      jobSub.subscribe(res.job_id, (ev) => {
        if (ev.type === 'log' && typeof ev.line === 'string') satirlar.push(ev.line);
        if (ev.type !== 'done' && ev.type !== 'error') return;
        setCalisiyor(false);
        if (ev.exit_code === 0) {
          notify(`${shotId}: Blender çekimi tamamlandı.`);
          reload();
          return;
        }
        const neden = sonHataSatiri(satirlar);
        notify(neden
          ? `${shotId}: Blender çekimi başarısız: ${neden}`
          : `${shotId}: Blender çekimi başarısız (kod ${ev.exit_code ?? '?'}). Günlüğe bakın.`);
      });
    } catch (err) {
      hataGoster(err, 'Blender çekimi başlatılamadı');
    } finally {
      kilit.current = false;
      setMesgul(false);
    }
  };

  return (
    <div className="kod-action-row" style={{ marginTop: 6, flexWrap: 'wrap' }}>
      <Select className="shot-file-select mono" aria-label={`${shotId} Blender motoru`} value={motor}
        onChange={(v) => setMotor(v === 'cycles' ? 'cycles' : 'eevee')} disabled={mesgul !== false || calisiyor}>
        <option value="eevee">Motor: Eevee (hızlı)</option>
        <option value="cycles">Motor: Cycles (gerçekçi)</option>
      </Select>
      <button type="button" className="btn btn-sm btn-accent" disabled={mesgul !== false || calisiyor} onClick={() => void prova()}>
        {calisiyor ? 'Blender çekiyor...' : mesgul === 'baslat' ? 'Başlatılıyor...' : mesgul ? 'Prova yapılıyor...' : 'Blender ile çek'}
      </button>
      {provaHatasi && <p className="hint warn-text" role="alert">Prova: {provaHatasi}</p>}
      {busyNotice && (
        <div className="banner-warn" role="status">
          <span>{busyNotice}</span>
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => setBusyNotice(null)}>Kapat</button>
        </div>
      )}
      <ConfirmJobModal
        pending={bekleyen ? { label: `${shotId} Blender çekimi`, dry: { estimate: bekleyen.ozet, stdout: bekleyen.stdout } } : null}
        onCancel={() => setBekleyen(null)}
        onConfirm={() => void baslat()}
      />
    </div>
  );
}
