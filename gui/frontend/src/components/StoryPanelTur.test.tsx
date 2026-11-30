import { render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { StoryPanel } from './StoryPanel';

const kanit = { kelime: 400, pik_satir: 17, kimlikli: 17, slugline: 0 };
const story = (tur: string | null, sinDurum = 'yok') => ({
  ...(tur ? { anlatim_tur: { tur, otomatik: true, kanit } } : {}),
  anlatim: { var: true, karakter: 100 },
  sinopsis: { durum: sinDurum, model: '', zaman: '', onay: null, karakter: 10 },
  senaryo: { durum: 'yok', sahne: 0, detayli: 0, model: '', zaman: '', onay: null, kaynak: '' },
  sinopsis_metin: sinDurum === 'yok' ? '' : 'Taslak metin',
  sahneler: [], yeni_oneriler: [],
});
const stub = (body: unknown) => vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, status: 200, text: async () => JSON.stringify(body) } as Response)));
const kur = () => render(<StoryPanel slug="f" anlatim="x" notify={vi.fn()} trigger={0} onAddEntity={vi.fn()} onGoContinuity={vi.fn()} tabIstegi={{ tab: 'sinopsis', n: 1 }} />);
afterEach(() => vi.unstubAllGlobals());

describe('StoryPanel anlatım türüne göre yol', () => {
  it('plan listesi: ana adım plan ve sahne, sinopsis ikincil', async () => {
    stub(story('plan_listesi'));
    kur();
    expect(await screen.findByRole('button', { name: /Plan ve sahneleri oluştur \(özetlemeden\)/ })).toBeTruthy();
    expect(screen.getByRole('button', { name: 'İsterseniz kısa özet üret' })).toBeTruthy();
    expect(screen.queryByRole('button', { name: 'Sinopsisi yaz' })).toBeNull();
  });
  it('fikir ve eski sunucu: eski Sinopsisi yaz yolu', async () => {
    stub(story('fikir'));
    const { unmount } = kur();
    expect(await screen.findByRole('button', { name: 'Sinopsisi yaz' })).toBeTruthy();
    unmount();
    stub(story(null));
    kur();
    expect(await screen.findByRole('button', { name: 'Sinopsisi yaz' })).toBeTruthy();
    expect(screen.queryByRole('button', { name: /özetlemeden/ })).toBeNull();
  });
  it('üst bileşene hikâye durumunu bildirir', async () => {
    stub(story('fikir', 'taslak'));
    const onStory = vi.fn();
    render(<StoryPanel slug="f" anlatim="x" notify={vi.fn()} trigger={0} onAddEntity={vi.fn()} onGoContinuity={vi.fn()} onStory={onStory} />);
    await waitFor(() => expect(onStory).toHaveBeenCalled());
  });
});
