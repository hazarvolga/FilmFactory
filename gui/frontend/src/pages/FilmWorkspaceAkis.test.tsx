import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { DEFAULT_STAGE, parseHash } from '../hooks/useRoute';
import { FilmWorkspace } from './FilmWorkspace';

const adim = (id: string, ad: string, durum: string, hedef: object, eylem = 'Devam') =>
  ({ id, ad, grup: 'Hikâye', durum, ozet: '', neden: `${ad} nedeni`, eylem, hedef, kilit_nedeni: durum === 'kilitli' ? 'Önce: Kimlikler' : '', bayat: false });
const AKIS = {
  film: 'f', simdi: 'kimlikler', sonra: 'senaryo', bitti: false, ilerleme: { yapildi: 1, toplam: 3 }, sonraki_ekran: { sekme: 'storyboard', ad: 'Niyet ve storyboard' },
  adimlar: [adim('temel', 'Temel bilgiler', 'yapildi', { sekme: 'brief', alt: 'temel' }),
    adim('kimlikler', 'Kimlikler', 'simdi', { sekme: 'mimari', alt: 'characters' }, 'Kimlikleri öner'),
    adim('senaryo', 'Senaryo', 'kilitli', { sekme: 'brief', alt: 'hikaye', hikaye_sekmesi: 'senaryo' })],
};

function stub() {
  vi.stubGlobal('fetch', vi.fn(async (input: string | URL) => {
    const url = String(input);
    const govde = url.endsWith('/akis') ? AKIS : url.endsWith('/state') ? { title: 'f', aspect: '16:9', fps: 24, territory: ['TR'], gpu_hours_total: 0 } : {};
    return { ok: true, status: 200, text: async () => JSON.stringify(govde) } as Response;
  }));
}

afterEach(() => { vi.unstubAllGlobals(); });

describe('FilmWorkspace yönlendirici akış', () => {
  it('film varsayılan olarak akış ekranında açılır', () => {
    expect(DEFAULT_STAGE).toBe('akis');
    expect(parseHash('#/film/amat-v03')).toEqual({ page: 'film', slug: 'amat-v03', stage: 'akis' });
  });

  it('akış ekranı gösterilir; ana düğme ilgili sekmeye gider', async () => {
    stub();
    const onStage = vi.fn();
    render(<FilmWorkspace slug="f" stage="akis" onStage={onStage} telemetry={null} notify={vi.fn()} onJobsChanged={vi.fn()} onProjectsChanged={vi.fn()} />);
    expect(await screen.findByTestId('akis-simdi')).toHaveTextContent('Kimlikler');
    expect(screen.getByRole('tab', { name: 'Akış', selected: true })).toBeInTheDocument();
    expect(screen.queryByText(/Bu adim icin ekran yok/)).toBeNull();
    await userEvent.click(screen.getByRole('button', { name: /Kimlikleri öner/ }));
    expect(onStage).toHaveBeenCalledWith('mimari');
  });

  it('Akış sekmesi numaralı adımların dışında; diğer sekmelerden akışa dönülür', async () => {
    stub();
    const onStage = vi.fn();
    render(<FilmWorkspace slug="f" stage="bilinmeyen" onStage={onStage} telemetry={null} notify={vi.fn()} onJobsChanged={vi.fn()} onProjectsChanged={vi.fn()} />);
    await userEvent.click(await screen.findByRole('tab', { name: 'Akış' }));
    expect(onStage).toHaveBeenCalledWith('akis');
  });

  it('rehber şeridi akış dışındaki ekranlarda görünür, ana eylemi doğru yere götürür', async () => {
    stub();
    const onStage = vi.fn();
    render(<FilmWorkspace slug="f" stage="bilinmeyen" onStage={onStage} telemetry={null} notify={vi.fn()} onJobsChanged={vi.fn()} onProjectsChanged={vi.fn()} />);
    const serit = await screen.findByTestId('rehber-seridi');
    expect(serit).toHaveTextContent('Şimdi: Kimlikler');
    await userEvent.click(within(serit).getByRole('button', { name: /Kimlikleri öner/ }));
    expect(onStage).toHaveBeenCalledWith('mimari');
    await userEvent.click(within(serit).getByRole('button', { name: 'Tüm adımlar' }));
    expect(onStage).toHaveBeenCalledWith('akis');
  });

  it('akış sayfasında ayrı şerit yok (sayfa zaten tüm adımları gösterir)', async () => {
    stub();
    render(<FilmWorkspace slug="f" stage="akis" onStage={vi.fn()} telemetry={null} notify={vi.fn()} onJobsChanged={vi.fn()} onProjectsChanged={vi.fn()} />);
    await screen.findByTestId('akis-simdi');
    expect(screen.queryByTestId('rehber-seridi')).toBeNull();
  });
});
