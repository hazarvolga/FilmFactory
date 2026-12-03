import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AnimatikEkrani } from './AnimatikEkrani';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
}

const CUE = {
  id: '1M1', tema: 'A', sahne: 'sc01', gorev: 'Açılış', giris: 0, cikis: 35, bpm: 90, meter: '4/4',
  keyscale: 'A minor', hit: [], vo: [], secili: null, maket: null, adaylar: [],
};

function kur(modu: 'music_first' | 'picture_first' = 'music_first') {
  const fetchMock = vi.fn<typeof fetch>((input, init) => {
    const url = String(input);
    const method = init?.method ?? 'GET';
    if (url === '/api/projects/f/storyboard') {
      return Promise.resolve(jsonResponse({ slug: 'f', aspect: '16:9', fps: 24, shots: [], animatics: [] }));
    }
    if (url === '/api/projects/f/uretim-durum') {
      return Promise.resolve(jsonResponse({ muzik_modu: modu, muzik_modu_kayitli: true, hatalar: [] }));
    }
    if (url === '/api/projects/f/music') {
      return Promise.resolve(jsonResponse({ slug: 'f', fsq_available: false, mx_tam_rel: null, mx_sculpted_rel: null, score_plan_present: true, cues: [CUE] }));
    }
    if (url === '/api/projects/f/muzik-modu' && method === 'PUT') {
      return Promise.resolve(jsonResponse({ muzik_modu: 'picture_first', muzik_modu_kayitli: true, hatalar: [] }));
    }
    if (url === '/api/projects/f/music/cues/1M1/tempo' && method === 'POST') {
      return Promise.resolve(jsonResponse({ output: 'tempo ok', music: { slug: 'f', fsq_available: false, mx_tam_rel: null, mx_sculpted_rel: null, score_plan_present: true, cues: [CUE] } }));
    }
    return Promise.resolve(jsonResponse({}));
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

afterEach(() => vi.restoreAllMocks());

describe('AnimatikEkrani · müzik sırası, tempo haritası, maket (K6.1)', () => {
  it('eski müzik sırası anahtarı gelir ve seçim PUT /muzik-modu yazar', async () => {
    const fetchMock = kur();
    render(<AnimatikEkrani slug="f" />);
    const picture = await screen.findByRole('radio', { name: /Picture-First/ });
    expect(screen.getByRole('radio', { name: /Music-First/ })).toBeChecked();
    fireEvent.click(picture);
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/f/muzik-modu',
        expect.objectContaining({ method: 'PUT', body: JSON.stringify({ mod: 'picture_first' }) }),
      );
    });
  });

  it('Tempo haritası ve Maket düğmeleri cue uçlarına POST eder', async () => {
    const fetchMock = kur();
    render(<AnimatikEkrani slug="f" />);
    fireEvent.click(await screen.findByRole('button', { name: 'Tempo haritasi' }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith('/api/projects/f/music/cues/1M1/tempo', expect.objectContaining({ method: 'POST' }));
    });
    expect(screen.getByRole('button', { name: /Maket \(click track\)/ })).toBeInTheDocument();
  });

  it('Ken Burns yakınlaştırma seçenekleri açılır liste değil çiptir', async () => {
    kur();
    render(<AnimatikEkrani slug="f" />);
    await screen.findByText('Animatik Üret / Yeniden Üret');
    expect(screen.queryByRole('combobox', { name: /Ken Burns/ })).toBeNull();
    expect(screen.getByRole('radiogroup', { name: /Ken Burns/ })).toBeInTheDocument();
    const cip = screen.getByRole('radio', { name: /1\.10 \(Belirgin\)/ });
    fireEvent.click(cip);
    expect(cip).toBeChecked();
  });
});
