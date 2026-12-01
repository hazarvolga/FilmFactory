import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { parseHash } from '../hooks/useRoute';
import { okuGorunum, yazGorunum } from '../lib/akisGorunum';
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
    const govde = url.endsWith('/akis') ? AKIS : url.endsWith('/storyboard') ? { slug: 'f', aspect: '16:9', aspect_specs: { keyframe_res: '1344x768', master_res: '3840x2160' }, fps: 24, shots: [], boards: [], animatics: [] } : url.endsWith('/intent') ? { zorunlu: false, shots: [], niyet_gate: null } : url.endsWith('/state') ? { title: 'f', aspect: '16:9', fps: 24, territory: ['TR'], gpu_hours_total: 0, aspect_specs: { keyframe_res: '1344x768', master_res: '3840x2160' }, gui_stages: [] } : {};
    return { ok: true, status: 200, text: async () => JSON.stringify(govde) } as Response;
  }));
}

afterEach(() => { vi.unstubAllGlobals(); window.localStorage.clear(); });

describe('FilmWorkspace yönlendirici akış', () => {
  it('film varsayılan olarak yeni akış sayfasında açılır; tercih eski ise eski akışta', () => {
    expect(parseHash('#/film/amat-v03')).toEqual({ page: 'film', slug: 'amat-v03', stage: 'akis2' });
    yazGorunum('eski');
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
    expect(onStage).toHaveBeenCalledWith('akis2');
  });

  it('tercih eski iken Akış sekmesi ve "Tüm adımlar" eski akışa gider', async () => {
    yazGorunum('eski');
    stub();
    const onStage = vi.fn();
    render(<FilmWorkspace slug="f" stage="bilinmeyen" onStage={onStage} telemetry={null} notify={vi.fn()} onJobsChanged={vi.fn()} onProjectsChanged={vi.fn()} />);
    await userEvent.click(await screen.findByRole('tab', { name: 'Akış' }));
    expect(onStage).toHaveBeenLastCalledWith('akis');
    onStage.mockClear();
    await userEvent.click(within(await screen.findByTestId('rehber-seridi')).getByRole('button', { name: 'Tüm adımlar' }));
    expect(onStage).toHaveBeenCalledWith('akis');
  });

  it('eski sayfadaki "Yeni görünüm" tıklanınca tercih yeni yazılır, aşama kendiliğinden değişmez', async () => {
    yazGorunum('eski');
    stub();
    const onStage = vi.fn();
    render(<FilmWorkspace slug="f" stage="akis" onStage={onStage} telemetry={null} notify={vi.fn()} onJobsChanged={vi.fn()} onProjectsChanged={vi.fn()} />);
    const baglanti = await screen.findByRole('link', { name: 'Yeni görünüm' });
    expect(baglanti).toHaveAttribute('href', '#/film/f/akis2');
    expect(okuGorunum()).toBe('eski');
    expect(onStage).not.toHaveBeenCalled();
    await userEvent.click(baglanti);
    expect(okuGorunum()).toBe('yeni');
    expect(onStage).not.toHaveBeenCalled();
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
    expect(onStage).toHaveBeenCalledWith('akis2');
  });

  it('akış sayfasında ayrı şerit yok (sayfa zaten tüm adımları gösterir)', async () => {
    stub();
    render(<FilmWorkspace slug="f" stage="akis" onStage={vi.fn()} telemetry={null} notify={vi.fn()} onJobsChanged={vi.fn()} onProjectsChanged={vi.fn()} />);
    await screen.findByTestId('akis-simdi');
    expect(screen.queryByTestId('rehber-seridi')).toBeNull();
  });
});

describe('FilmWorkspace sekme klavyesi', () => {
  const kur = (stage: string, onStage = vi.fn()) => {
    stub();
    render(<FilmWorkspace slug="f" stage={stage} onStage={onStage} telemetry={null} notify={vi.fn()} onJobsChanged={vi.fn()} onProjectsChanged={vi.fn()} />);
    return onStage;
  };

  it('Tab sekme grubuna yalnız aktif sekmeden girer (Akış değil)', async () => {
    kur('storyboard');
    const grup = await screen.findByRole('tablist', { name: 'Film adımları' });
    const sekmeler = within(grup).getAllByRole('tab');
    const tabbable = sekmeler.filter((t) => t.getAttribute('tabindex') === '0');
    expect(tabbable).toHaveLength(1);
    expect(tabbable[0]).toHaveAttribute('aria-selected', 'true');
    expect(within(grup).getByRole('tab', { name: 'Akış' })).toHaveAttribute('tabindex', '-1');
  });

  it('ArrowRight Akış sekmesinden ilk adıma geçer ve onStage çağırır; End son sekmeye, Home Akış\'a', async () => {
    yazGorunum('eski');
    const onStage = kur('akis');
    const akis = await screen.findByRole('tab', { name: 'Akış' });
    akis.focus();
    await userEvent.keyboard('{ArrowRight}');
    expect(onStage).toHaveBeenLastCalledWith('brief');
    await userEvent.keyboard('{End}');
    expect(onStage).toHaveBeenCalledTimes(2);
    expect(onStage).toHaveBeenLastCalledWith('lisans');
    await userEvent.keyboard('{Home}');
    // Seçili Akış sekmesine (Home) tıklamak yerinde kalır; sahneyi değiştirmez.
    expect(onStage).toHaveBeenCalledTimes(2);
  });

  it('seçili Akış sekmesine tıklamak eski açık akış sayfasından atmaz (tercih yeni olsa da)', async () => {
    yazGorunum('yeni');
    const onStage = kur('akis');
    const akis = await screen.findByRole('tab', { name: 'Akış', selected: true });
    await userEvent.click(akis);
    akis.focus();
    await userEvent.keyboard('{Home}');
    expect(onStage).not.toHaveBeenCalled();
  });

  it('başka sekmeden Home tercihi izler (tercih yeni: akis2)', async () => {
    yazGorunum('yeni');
    const onStage = kur('storyboard');
    const sekme = await screen.findByRole('tab', { name: /Niyet & Storyboard/ });
    sekme.focus();
    await userEvent.keyboard('{Home}');
    expect(onStage).toHaveBeenLastCalledWith('akis2');
  });

  it('bilinmeyen aşamada hiçbir sekme seçili değilken Akış sekmesine Tab ile ulaşılır', async () => {
    kur('bilinmeyen');
    const akis = await screen.findByRole('tab', { name: 'Akış' });
    expect(akis).toHaveAttribute('tabindex', '0');
  });
});
