import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { BlenderKeyframesButton } from './BlenderKeyframesButton';

type Ev = { type: string; line?: string; exit_code?: number };
const { abone } = vi.hoisted(() => ({ abone: { olaylar: [] as Ev[] } }));
vi.mock('../../api', async (orijinal) => ({
  ...(await orijinal<typeof import('../../api')>()),
  subscribeJobLogs: (_id: string, cb: (ev: Ev) => void) => {
    setTimeout(() => abone.olaylar.forEach(cb), 0);
    return () => undefined;
  },
}));

const BUTON = 'Yeni 3B İlk + Son Kare Üret';
const SEBEP = 'Bu plana bağlı .glb 3B model yok. Önce Kadro ve mekânlar adımında bir nesneye ya da mekâna .glb ekleyip plana bağlayın.';

const BASLAT = '3B kareleri başlat';
const TAHMIN = 'Blender EEVEE ile 2 kare ve FLUX boyama · GPU işi · süre ölçülmedi';

function kur(glbVar?: boolean | null) {
  const f = vi.fn(async (_u: string | URL, i?: RequestInit) => {
    const govde = JSON.parse(String(i?.body ?? '{}'));
    const yanit = govde.dry_run ? { dry_run: true, confirm_token: 'kt', tahmin: TAHMIN } : { job_id: 'j1' };
    return { ok: true, status: 200, statusText: '', text: async () => JSON.stringify(yanit) } as Response;
  });
  vi.stubGlobal('fetch', f);
  const notify = vi.fn();
  const reload = vi.fn();
  render(<BlenderKeyframesButton slug="amat" shotId="sc01_sh01" notify={notify} reload={reload} glbVar={glbVar} />);
  return { f, notify, reload };
}

beforeEach(() => { abone.olaylar = []; });
afterEach(() => vi.unstubAllGlobals());

describe('BlenderKeyframesButton ön koşul', () => {
  it('glbVar false: düğme pasif, neden ve bağlantı görünür, tıklamada istek yok', async () => {
    const { f } = kur(false);
    const dugme = screen.getByRole('button', { name: BUTON });
    expect(dugme).toBeDisabled();
    expect(screen.getByText(SEBEP)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Kadro ve mekânlar/ })).toHaveAttribute('href', '#/film/amat/kimlikler');
    await userEvent.click(dugme);
    expect(f).not.toHaveBeenCalled();
  });

  it.each([[true], [undefined], [null]])('glbVar %s: ilk tık yalnız ön kontrol, ikinci tık belirteçle başlatır', async (glbVar) => {
    const { f } = kur(glbVar);
    expect(screen.queryByText(SEBEP)).toBeNull();
    await userEvent.click(screen.getByRole('button', { name: BUTON }));
    await waitFor(() => expect(f).toHaveBeenCalledTimes(1));
    expect(String(f.mock.calls[0][0])).toBe('/api/projects/amat/shots/sc01_sh01/blender-keyframes');
    expect(f.mock.calls[0][1]?.method).toBe('POST');
    const onKontrol = JSON.parse(String(f.mock.calls[0][1]?.body));
    expect(Object.keys(onKontrol)).toEqual(['seed', 'dry_run']);
    expect(await screen.findByText(TAHMIN)).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: BASLAT }));
    await waitFor(() => expect(f).toHaveBeenCalledTimes(2));
    expect(JSON.parse(String(f.mock.calls[1][1]?.body))).toEqual({ seed: onKontrol.seed, confirm_token: 'kt' });
  });
});

describe('BlenderKeyframesButton iş sonucu', () => {
  const calistir = async () => {
    const t = kur(true);
    await userEvent.click(screen.getByRole('button', { name: BUTON }));
    await userEvent.click(await screen.findByRole('button', { name: BASLAT }));
    return t;
  };

  it('hata + günlük satırı: bildirim son hata satırını içerir ("HATA: " ve bitti satırı ayıklanır)', async () => {
    abone.olaylar = [
      { type: 'log', line: 'Blender açılıyor' },
      { type: 'log', line: 'HATA: sc01_sh01 planina bagli .glb 3B model yok. Once Kadro\'dan bir nesne/mekana .glb ekleyip plana baglayin.' },
      { type: 'log', line: '[bitti · cikis=1]' },
      { type: 'error', exit_code: 1 },
    ];
    const { notify, reload } = await calistir();
    await waitFor(() => expect(notify).toHaveBeenCalledWith(
      'sc01_sh01: 3B ilk+son kare üretilemedi: sc01_sh01 planina bagli .glb 3B model yok. Once Kadro\'dan bir nesne/mekana .glb ekleyip plana baglayin.'));
    expect(reload).not.toHaveBeenCalled();
  });

  it('hata, günlük satırı yok: eski metin', async () => {
    abone.olaylar = [{ type: 'error', exit_code: 1 }];
    const { notify } = await calistir();
    await waitFor(() => expect(notify).toHaveBeenCalledWith('sc01_sh01: 3B ilk+son kare üretimi başarısız (kod 1). Günlüğe bakın.'));
  });

  it('başarı: eski bildirim ve reload', async () => {
    abone.olaylar = [{ type: 'log', line: 'tamam' }, { type: 'done', exit_code: 0 }];
    const { notify, reload } = await calistir();
    await waitFor(() => expect(reload).toHaveBeenCalledTimes(1));
    expect(notify).toHaveBeenCalledWith(expect.stringMatching(/^sc01_sh01: Yeni 3B ilk\+son kare hazır \(seed \d+\)\.$/));
  });
});
