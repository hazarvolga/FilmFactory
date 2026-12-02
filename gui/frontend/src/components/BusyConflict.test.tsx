import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AutopilotBar } from './AutopilotBar';
import { ContinuitySuggest } from './ContinuitySuggest';
import type { OtoStatus } from '../types';

const BUSY_409_MSG = 'Yerel AI/GPU motoru meşgul: Süreklilik önerisi (14 sn). Otomatik yeniden denenmez; iş bitince aynı düğmeye tekrar basın. Kimin başlattığını ve kuyruğu \'Arka plan işleri\' penceresinde görebilirsiniz.';

function makeOtoStatus(overrides: Partial<OtoStatus> = {}): OtoStatus {
  return {
    film: 'demo',
    durum: 'hazir',
    aktif_durak: 1,
    mevcut_asama: 'sureklilik',
    sonraki_adim: 'keyframes',
    sonraki_sekme: 'storyboard',
    ozet: 'Sıradaki adım hazır',
    otomatik_onay_sayisi: 0,
    h3_lisans_gerekli: false,
    adimlar: [
      { id: 'keyframes', ad: 'Keyframe', durak: 1, sekme: 'storyboard', durum: 'hazir', kaynak: null, ozet: '' },
    ],
    son_hata: null,
    ...overrides,
  };
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('HTTP 409 meşgul uyarısı (amber banner-warn)', () => {
  it('AutopilotBar 409 aldığında kırmızı hata yerine sakin amber banner-warn gösterir', async () => {
    const notify = vi.fn();
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: string | URL) => {
        const url = String(input);
        if (url.endsWith('/api/system/quality-policy')) {
          return { ok: true, status: 200, text: async () => JSON.stringify({ prova_katman: 'kilit' }) } as Response;
        }
        if (url.endsWith('/oto')) {
          return { ok: true, status: 200, text: async () => JSON.stringify(makeOtoStatus()) } as Response;
        }
        if (url.endsWith('/oto/step')) {
          return {
            ok: false,
            status: 409,
            statusText: 'Conflict',
            text: async () => JSON.stringify({ detail: BUSY_409_MSG }),
          } as Response;
        }
        return { ok: true, status: 200, text: async () => '{}' } as Response;
      }),
    );

    render(
      <AutopilotBar
        slug="demo"
        refreshTick={0}
        onNavigateStage={vi.fn()}
        onJobStarted={vi.fn()}
        onStateChanged={vi.fn()}
        notify={notify}
      />,
    );

    const stepBtn = await screen.findByRole('button', { name: /Otomatik ilerle: Keyframe/i });
    await userEvent.click(stepBtn);

    const notice = await screen.findByRole('status');
    expect(notice).toHaveClass('banner-warn');
    expect(notice).not.toHaveClass('banner-danger');
    expect(notice).toHaveTextContent(BUSY_409_MSG);
    expect(notify).not.toHaveBeenCalled();

    await userEvent.click(screen.getByRole('button', { name: 'Kapat' }));
    await waitFor(() => {
      expect(screen.queryByText(BUSY_409_MSG)).not.toBeInTheDocument();
    });
  });

  it('ContinuitySuggest 409 aldığında sakin amber banner-warn gösterir', async () => {
    const notify = vi.fn();
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => ({
        ok: false,
        status: 409,
        statusText: 'Conflict',
        text: async () => JSON.stringify({ detail: BUSY_409_MSG }),
      }) as Response),
    );

    render(
      <ContinuitySuggest
        slug="demo"
        data={{}}
        onApply={vi.fn()}
        notify={notify}
        hasBrief
        onGoBrief={vi.fn()}
      />,
    );

    await userEvent.click(screen.getByRole('button', { name: "Brief'ten görsel kilit öner" }));

    const notice = await screen.findByRole('status');
    expect(notice).toHaveClass('banner-warn');
    expect(notice).toHaveTextContent(BUSY_409_MSG);
    expect(notify).not.toHaveBeenCalled();
  });
});
