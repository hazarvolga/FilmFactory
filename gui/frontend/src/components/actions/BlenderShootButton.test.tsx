import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { BlenderShootButton } from './BlenderShootButton';

type Ev = { type: string; line?: string; exit_code?: number };
const { abone } = vi.hoisted(() => ({ abone: { olaylar: [] as Ev[], idler: [] as string[] } }));
vi.mock('../../api', async (orijinal) => ({
  ...(await orijinal<typeof import('../../api')>()),
  subscribeJobLogs: (id: string, cb: (ev: Ev) => void) => {
    abone.idler.push(id);
    setTimeout(() => abone.olaylar.forEach(cb), 0);
    return () => undefined;
  },
}));

const DUGME = 'Blender ile çek';
const DRY_URL = '/api/projects/amat/shoot/blender/dry-run';
const START_URL = '/api/projects/amat/shoot/blender/start';

const PROVA_OK = {
  ok: true, exit_code: 0, plan: 'sc01_sh01', motor: 'eevee', codec: 'h264', kare: 96,
  resolution: '1920x1080', estimated_minutes: 4.5,
  ram_preflight: { available_gb: 31.2, total_gb: 48 }, gpu_status: { busy: false },
  confirm_token: 'tok-1', stdout: 'Blender cekim: tahmini sure ~4.5 dk (96 kare, 1920x1080)', stderr: '',
};

type Yanit = { status: number; body: unknown };
function yanitla(r: Yanit): Response {
  return { ok: r.status < 400, status: r.status, statusText: '', text: async () => JSON.stringify(r.body) } as Response;
}

function kur(prova: Yanit = { status: 200, body: PROVA_OK }, baslat: Yanit = { status: 200, body: { ok: true, job_id: 'j9' } }) {
  const f = vi.fn(async (u: string | URL, _i?: RequestInit) => yanitla(String(u) === DRY_URL ? prova : baslat));
  vi.stubGlobal('fetch', f);
  const notify = vi.fn();
  const reload = vi.fn();
  const onJobStarted = vi.fn();
  render(<BlenderShootButton slug="amat" shotId="sc01_sh01" notify={notify} reload={reload} onJobStarted={onJobStarted} />);
  return { f, notify, reload, onJobStarted };
}

const cagrilar = (f: ReturnType<typeof vi.fn>, url: string) => f.mock.calls.filter((c) => String(c[0]) === url);
const govde = (c: unknown[]) => JSON.parse(String((c[1] as RequestInit).body));

beforeEach(() => { abone.olaylar = []; abone.idler = []; });
afterEach(() => vi.unstubAllGlobals());

describe('BlenderShootButton prova ve onay', () => {
  it('tıklama: tek prova POST {plan, motor, codec}, pencere tahmini gösterir, başlatma yok', async () => {
    const { f } = kur();
    await userEvent.click(screen.getByRole('button', { name: DUGME }));
    const dialog = await screen.findByRole('dialog');
    expect(cagrilar(f, DRY_URL)).toHaveLength(1);
    expect(cagrilar(f, DRY_URL)[0][1]?.method).toBe('POST');
    expect(govde(cagrilar(f, DRY_URL)[0])).toEqual({ plan: 'sc01_sh01', motor: 'eevee', codec: 'h264' });
    expect(dialog).toHaveTextContent('Tahmini süre ~4.5 dk');
    expect(dialog).toHaveTextContent('96 kare');
    expect(dialog).toHaveTextContent('1920x1080');
    expect(dialog).toHaveTextContent('Boş RAM 31.2 GB');
    expect(cagrilar(f, START_URL)).toHaveLength(0);
  });

  it('Vazgeç: başlatma isteği gitmez', async () => {
    const { f } = kur();
    await userEvent.click(screen.getByRole('button', { name: DUGME }));
    await screen.findByRole('dialog');
    await userEvent.click(screen.getByRole('button', { name: 'Vazgeç' }));
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(cagrilar(f, START_URL)).toHaveLength(0);
  });

  it('Başlat: tek başlatma POST, aynı gövde + confirm_token; iş kimliği bildirilir', async () => {
    const { f, onJobStarted } = kur();
    await userEvent.click(screen.getByRole('button', { name: DUGME }));
    await screen.findByRole('dialog');
    await userEvent.click(screen.getByRole('button', { name: 'Başlat' }));
    await waitFor(() => expect(onJobStarted).toHaveBeenCalledWith('j9'));
    const starts = cagrilar(f, START_URL);
    expect(starts).toHaveLength(1);
    expect(govde(starts[0])).toEqual({ plan: 'sc01_sh01', motor: 'eevee', codec: 'h264', confirm_token: 'tok-1' });
    expect(abone.idler).toEqual(['j9']);
  });

  it('çift tıklama: prova sürerken ikinci istek gitmez', async () => {
    let coz: (r: Response) => void = () => undefined;
    const f = vi.fn(() => new Promise<Response>((r) => { coz = r; }));
    vi.stubGlobal('fetch', f);
    render(<BlenderShootButton slug="amat" shotId="sc01_sh01" notify={vi.fn()} reload={vi.fn()} />);
    const dugme = screen.getByRole('button', { name: DUGME });
    await userEvent.click(dugme);
    await userEvent.click(dugme);
    expect(f).toHaveBeenCalledTimes(1);
    coz(yanitla({ status: 200, body: PROVA_OK }));
    await screen.findByRole('dialog');
  });

  it('prova ok:false: neden gösterilir, onay penceresi açılmaz', async () => {
    const { f } = kur({ status: 200, body: { ...PROVA_OK, ok: false, confirm_token: null, exit_code: 2,
      stdout: '', stderr: 'HATA: sc01_sh01 icin sahne bulunamadi' } });
    await userEvent.click(screen.getByRole('button', { name: DUGME }));
    expect(await screen.findByRole('alert')).toHaveTextContent('sc01_sh01 icin sahne bulunamadi');
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(cagrilar(f, START_URL)).toHaveLength(0);
  });

  it('başlatmada 409: meşgul uyarısı görünür', async () => {
    kur(undefined, { status: 409, body: { detail: 'GPU motoru meşgul: H3 cekim (40 sn)' } });
    await userEvent.click(screen.getByRole('button', { name: DUGME }));
    await screen.findByRole('dialog');
    await userEvent.click(screen.getByRole('button', { name: 'Başlat' }));
    expect(await screen.findByRole('status')).toHaveTextContent('GPU motoru meşgul: H3 cekim (40 sn)');
  });
});

describe('BlenderShootButton başlatma: meşgul durumu, süresi geçen jeton, çift tıklama', () => {
  it('Başlat ile yanıt arasında ana düğme kilitli ve "Başlatılıyor..." der', async () => {
    let coz: (r: Response) => void = () => undefined;
    const f = vi.fn((u: string | URL) => (String(u) === DRY_URL
      ? Promise.resolve(yanitla({ status: 200, body: PROVA_OK }))
      : new Promise<Response>((r) => { coz = r; })));
    vi.stubGlobal('fetch', f);
    render(<BlenderShootButton slug="amat" shotId="sc01_sh01" notify={vi.fn()} reload={vi.fn()} />);
    await userEvent.click(screen.getByRole('button', { name: DUGME }));
    await screen.findByRole('dialog');
    await userEvent.click(screen.getByRole('button', { name: 'Başlat' }));
    const ana = await screen.findByRole('button', { name: 'Başlatılıyor...' });
    expect(ana).toBeDisabled();
    coz(yanitla({ status: 200, body: { ok: true, job_id: 'j9' } }));
    expect(await screen.findByRole('button', { name: 'Blender çekiyor...' })).toBeDisabled();
  });

  it('428 (jetonun süresi geçti): neden gösterilir; sonraki tıklama TAZE prova ister ve YENİ jetonu kullanır', async () => {
    let n = 0;
    let baslatSayisi = 0;
    const f = vi.fn(async (u: string | URL) => {
      if (String(u) === DRY_URL) return yanitla({ status: 200, body: { ...PROVA_OK, confirm_token: `tok-${++n}` } });
      baslatSayisi += 1;
      return baslatSayisi === 1
        ? yanitla({ status: 428, body: { detail: 'Onay jetonunun süresi doldu; provayı yeniden çalıştırın.' } })
        : yanitla({ status: 200, body: { ok: true, job_id: 'j10' } });
    });
    vi.stubGlobal('fetch', f);
    const notify = vi.fn();
    render(<BlenderShootButton slug="amat" shotId="sc01_sh01" notify={notify} reload={vi.fn()} />);
    await userEvent.click(screen.getByRole('button', { name: DUGME }));
    await screen.findByRole('dialog');
    await userEvent.click(screen.getByRole('button', { name: 'Başlat' }));
    await waitFor(() => expect(notify).toHaveBeenCalledWith('Onay jetonunun süresi doldu; provayı yeniden çalıştırın.'));
    await userEvent.click(await screen.findByRole('button', { name: DUGME }));
    await screen.findByRole('dialog');
    expect(cagrilar(f, DRY_URL)).toHaveLength(2);
    await userEvent.click(screen.getByRole('button', { name: 'Başlat' }));
    await waitFor(() => expect(cagrilar(f, START_URL)).toHaveLength(2));
    expect(govde(cagrilar(f, START_URL)[0]).confirm_token).toBe('tok-1');
    expect(govde(cagrilar(f, START_URL)[1]).confirm_token).toBe('tok-2');
  });

  it('Başlat\'a çift tıklama tek başlatma isteği gönderir', async () => {
    const { f } = kur();
    await userEvent.click(screen.getByRole('button', { name: DUGME }));
    await screen.findByRole('dialog');
    await userEvent.dblClick(screen.getByRole('button', { name: 'Başlat' }));
    await waitFor(() => expect(cagrilar(f, START_URL)).toHaveLength(1));
    expect(cagrilar(f, START_URL)).toHaveLength(1);
  });
});

describe('BlenderShootButton iş sonucu', () => {
  const calistir = async () => {
    const t = kur();
    await userEvent.click(screen.getByRole('button', { name: DUGME }));
    await screen.findByRole('dialog');
    await userEvent.click(screen.getByRole('button', { name: 'Başlat' }));
    return t;
  };

  it('hata: bildirim son günlük satırını içerir, reload yok', async () => {
    abone.olaylar = [
      { type: 'log', line: 'Blender açılıyor' },
      { type: 'log', line: 'HATA: render betigi bulunamadi' },
      { type: 'log', line: '[bitti · cikis=1]' },
      { type: 'error', exit_code: 1 },
    ];
    const { notify, reload } = await calistir();
    await waitFor(() => expect(notify).toHaveBeenCalledWith('sc01_sh01: Blender çekimi başarısız: render betigi bulunamadi'));
    expect(reload).not.toHaveBeenCalled();
  });

  it('başarı: reload ve bildirim', async () => {
    abone.olaylar = [{ type: 'done', exit_code: 0 }];
    const { notify, reload } = await calistir();
    await waitFor(() => expect(reload).toHaveBeenCalledTimes(1));
    expect(notify).toHaveBeenCalledWith('sc01_sh01: Blender çekimi tamamlandı.');
  });
});
