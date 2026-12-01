import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AnlatimTurRozet } from './AnlatimTurRozet';
import { PlanIceAktar } from './story/PlanIceAktar';
import { turRozetMetni, type AnlatimTur } from '../lib/story';
import { secimYap } from '../test-utils/select';

const kanit = { kelime: 400, pik_satir: 17, kimlikli: 17, slugline: 0 };
const plan: AnlatimTur = { tur: 'plan_listesi', otomatik: true, kanit };

function stubFetch(handler: (url: string, init?: RequestInit) => { status?: number; body: unknown }) {
  const f = vi.fn(async (url: string, init?: RequestInit) => {
    const r = handler(String(url), init);
    const status = r.status ?? 200;
    return { ok: status < 400, status, statusText: '', text: async () => JSON.stringify(r.body) } as Response;
  });
  vi.stubGlobal('fetch', f);
  return f;
}
afterEach(() => vi.unstubAllGlobals());

describe('turRozetMetni', () => {
  it('her tür için metin üretir, alan yoksa null', () => {
    expect(turRozetMetni(plan)).toBe('Algılandı: Plan listesi (17 satır, 17 kimlikli)');
    expect(turRozetMetni({ tur: 'tam_senaryo', otomatik: true, kanit: { ...kanit, slugline: 9 } })).toBe('Algılandı: Tam senaryo (9 sahne başlığı)');
    expect(turRozetMetni({ tur: 'sinopsis', otomatik: true, kanit })).toBe('Algılandı: Sinopsis');
    expect(turRozetMetni({ tur: 'fikir', otomatik: true, kanit })).toBe('Algılandı: Fikir');
    expect(turRozetMetni({ tur: 'fikir', otomatik: false, kanit })).toBe('Elle seçildi: Fikir');
    expect(turRozetMetni(undefined)).toBeNull();
  });
});

describe('AnlatimTurRozet', () => {
  it('plan listesi: rozet ve özetlenmeyecek cümlesi', () => {
    render(<AnlatimTurRozet slug="f" tur={plan} onTur={vi.fn()} notify={vi.fn()} />);
    expect(screen.getByTestId('anlatim-tur-rozet').textContent).toBe('Algılandı: Plan listesi (17 satır, 17 kimlikli)');
    expect(screen.getByTestId('anlatim-tur-aciklama').textContent).toContain('özetlenmeyecek');
  });
  it('fikir: genişletilecek cümlesi; alan yoksa rozet ve seçici yok', () => {
    const { rerender } = render(<AnlatimTurRozet slug="f" tur={{ tur: 'fikir', otomatik: true, kanit }} onTur={vi.fn()} notify={vi.fn()} />);
    expect(screen.getByTestId('anlatim-tur-aciklama').textContent).toContain('genişletilecek');
    rerender(<AnlatimTurRozet slug="f" tur={undefined} onTur={vi.fn()} notify={vi.fn()} />);
    expect(screen.queryByTestId('anlatim-tur-rozet')).toBeNull();
    expect(screen.queryByLabelText('Anlatım türü')).toBeNull();
    expect(screen.getByTestId('anlatim-tur-aciklama').textContent).toContain('genişletilecek');
  });
  it('elle seçildi gösterilir', () => {
    render(<AnlatimTurRozet slug="f" tur={{ ...plan, otomatik: false }} onTur={vi.fn()} notify={vi.fn()} />);
    expect(screen.getByTestId('anlatim-tur-rozet').textContent).toContain('Elle seçildi');
  });
  it('seçici seçilen türü POST eder ve sonucu iletir', async () => {
    const yeni = { tur: 'sinopsis', otomatik: false, kanit };
    const f = stubFetch(() => ({ body: { anlatim_tur: yeni } }));
    const onTur = vi.fn();
    render(<AnlatimTurRozet slug="film" tur={plan} onTur={onTur} notify={vi.fn()} />);
    await secimYap(userEvent, screen.getByLabelText('Anlatım türü'), 'sinopsis');
    await waitFor(() => expect(onTur).toHaveBeenCalledWith(yeni));
    const [url, init] = f.mock.calls[0] as [string, RequestInit];
    expect(url).toBe('/api/projects/film/story/anlatim-tur');
    expect(init.method).toBe('POST');
    expect(JSON.parse(String(init.body))).toEqual({ tur: 'sinopsis' });
  });
});

describe('PlanIceAktar', () => {
  const onizleme = { yazildi: false, planlar: ['sc01_sh01', 'sc01_sh02'], sahneler: 2, atlanan: [{ id: 'sc09_sh01', neden: 'süre okunamadı' }], yedek: '' };

  it('önce yaz=false önizleme, onayla ile yaz=true', async () => {
    const bodies: unknown[] = [];
    stubFetch((_u, init) => {
      const b = JSON.parse(String(init?.body));
      bodies.push(b);
      return { body: b.yaz ? { ...onizleme, yazildi: true, yedek: 'yedek1' } : onizleme };
    });
    const onWritten = vi.fn();
    const beforeRun = vi.fn(async () => undefined);
    render(<PlanIceAktar slug="film" beforeRun={beforeRun} notify={vi.fn()} onWritten={onWritten} />);
    await userEvent.click(screen.getByRole('button', { name: /Plan ve sahneleri oluştur/ }));
    expect(await screen.findByText(/2 plan, 2 sahne yazılacak/)).toBeTruthy();
    expect(screen.getByText(/sc09_sh01/)).toBeTruthy();
    expect(screen.getByText(/süre okunamadı/)).toBeTruthy();
    expect(bodies).toEqual([{ yaz: false }]);
    await userEvent.click(screen.getByRole('button', { name: /Onayla ve yaz/ }));
    await waitFor(() => expect(onWritten).toHaveBeenCalled());
    expect(bodies).toEqual([{ yaz: false }, { yaz: true }]);
    expect(beforeRun).toHaveBeenCalledTimes(1);
  });

  it('409/422 Türkçe mesajı gösterilir ve bildirilir, yazma yapılmaz', async () => {
    stubFetch(() => ({ status: 409, body: { detail: 'Bu filmde onaylı sahneler var; yeniden yazmak için işaretleyin.' } }));
    const notify = vi.fn();
    const onWritten = vi.fn();
    render(<PlanIceAktar slug="film" beforeRun={async () => undefined} notify={notify} onWritten={onWritten} />);
    await userEvent.click(screen.getByRole('button', { name: /Plan ve sahneleri oluştur/ }));
    expect((await screen.findByRole('alert')).textContent).toContain('onaylı sahneler var');
    expect(notify).toHaveBeenCalledWith(expect.stringContaining('onaylı sahneler var'));
    expect(onWritten).not.toHaveBeenCalled();
  });

  it('boş sonuçta yazma düğmesi çıkmaz', async () => {
    stubFetch(() => ({ body: { yazildi: false, planlar: [], sahneler: 0, atlanan: [], yedek: '' } }));
    render(<PlanIceAktar slug="film" beforeRun={async () => undefined} notify={vi.fn()} onWritten={vi.fn()} />);
    await userEvent.click(screen.getByRole('button', { name: /Plan ve sahneleri oluştur/ }));
    expect(await screen.findByText(/Aktarılacak yeni plan ya da sahne yok/)).toBeTruthy();
    expect(screen.queryByRole('button', { name: /Onayla ve yaz/ })).toBeNull();
  });
});
