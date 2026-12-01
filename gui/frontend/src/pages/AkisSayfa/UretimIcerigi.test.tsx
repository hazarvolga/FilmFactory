import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import type { ProjectState, TelemetryData } from '../../types';
import { UretimIcerigi } from './UretimIcerigi';

// Gömülen ekranlar hafif sahtelerle değiştirilir; aldıkları prop'lar kaydedilir.
const { kayit, baglanmalar } = vi.hoisted(() => ({
  kayit: {} as Record<string, Record<string, unknown>[]>,
  baglanmalar: [] as string[],
}));

async function sahte(ad: string) {
  const { createElement, useEffect } = await import('react');
  return (props: Record<string, unknown>) => {
    (kayit[ad] ??= []).push(props);
    useEffect(() => { baglanmalar.push(`${ad}:${String(props.mode ?? '')}`); }, []);
    return createElement('div', { 'data-testid': `arac-${ad}` }, ad);
  };
}

vi.mock('../../components/StoryboardView', async () => ({ StoryboardView: await sahte('StoryboardView') }));
vi.mock('../../components/BesteciView', async () => ({ BesteciView: await sahte('BesteciView') }));
vi.mock('../../components/SesMiksView', async () => ({ SesMiksView: await sahte('SesMiksView') }));
vi.mock('../../components/CekimKuyrukView', async () => ({ CekimKuyrukView: await sahte('CekimKuyrukView') }));
vi.mock('../../components/DailiesView', async () => ({ DailiesView: await sahte('DailiesView') }));
vi.mock('../../components/KurguView', async () => ({ KurguView: await sahte('KurguView') }));
vi.mock('../../components/MasterTeslimView', async () => ({ MasterTeslimView: await sahte('MasterTeslimView') }));

const notify = vi.fn();
const onJobStarted = vi.fn();
const projectState = { title: 'f', aspect: '21:9', gui_stages: [] } as unknown as ProjectState;
const telemetry = { gpu: { busy: false } } as unknown as TelemetryData;
const ORTAK = { slug: 'f', refreshTick: 7, notify, onJobStarted, projectState, telemetry };

const isPropu = { slug: 'f', refreshTick: 7, notify, onJobStarted };
const DURUMLAR: Array<[string, string, Record<string, unknown>]> = [
  ['storyboard', 'StoryboardView', isPropu],
  ['besteci', 'BesteciView', isPropu],
  ['ses', 'SesMiksView', isPropu],
  ['cekim', 'CekimKuyrukView', { slug: 'f', refreshTick: 7, projectState, telemetry, notify, onJobStarted }],
  ['dailies', 'DailiesView', { slug: 'f', refreshTick: 7, aspect: '21:9', notify }],
  ['kurgu', 'KurguView', isPropu],
  ['master', 'MasterTeslimView', { slug: 'f', mode: 'master', refreshTick: 7, notify, onJobStarted }],
  ['lisans', 'MasterTeslimView', { slug: 'f', mode: 'lisans', refreshTick: 7, notify, onJobStarted }],
];
const ADLAR = [...new Set(DURUMLAR.map(([, ad]) => ad))];

describe('UretimIcerigi', () => {
  it('ekran yüklenirken "Yükleniyor…" durumu görünür', async () => {
    render(<UretimIcerigi {...ORTAK} sekme="kurgu" />);
    expect(screen.getByRole('status')).toHaveTextContent('Yükleniyor…');
    expect(await screen.findByTestId('arac-KurguView')).toBeInTheDocument();
  });

  it.each(DURUMLAR)('%s → %s, eski sekmeyle aynı prop\'larla', async (sekme, ad, beklenen) => {
    kayit[ad] = [];
    render(<UretimIcerigi {...ORTAK} sekme={sekme} />);
    expect(await screen.findByTestId(`arac-${ad}`)).toBeInTheDocument();
    for (const baska of ADLAR.filter((a) => a !== ad)) expect(screen.queryByTestId(`arac-${baska}`)).toBeNull();
    const props = kayit[ad][kayit[ad].length - 1];
    expect(Object.keys(props).sort()).toEqual(Object.keys(beklenen).sort());
    for (const [k, v] of Object.entries(beklenen)) expect(props[k]).toBe(v);
  });

  it('DailiesView, projectState yokken aspect anahtarını yine taşır (undefined)', async () => {
    kayit.DailiesView = [];
    render(<UretimIcerigi {...ORTAK} projectState={null} sekme="dailies" />);
    await screen.findByTestId('arac-DailiesView');
    const props = kayit.DailiesView[kayit.DailiesView.length - 1];
    expect('aspect' in props).toBe(true);
    expect(props.aspect).toBeUndefined();
  });

  it('4K Master ile Lisans arasında geçiş ekranı yeniden bağlar (eski sekmelerdeki gibi)', async () => {
    baglanmalar.length = 0;
    const { rerender } = render(<UretimIcerigi {...ORTAK} sekme="master" />);
    await screen.findByTestId('arac-MasterTeslimView');
    rerender(<UretimIcerigi {...ORTAK} sekme="lisans" />);
    await screen.findByTestId('arac-MasterTeslimView');
    expect(baglanmalar).toEqual(['MasterTeslimView:master', 'MasterTeslimView:lisans']);
  });

  it('bilinmeyen sekme için yedek ileti gösterir, hiçbir ekran çizilmez', () => {
    render(<UretimIcerigi {...ORTAK} sekme="yok" />);
    expect(screen.getByText('Bu adımın aracı bulunamadı.')).toBeInTheDocument();
    for (const ad of ADLAR) expect(screen.queryByTestId(`arac-${ad}`)).toBeNull();
  });
});
