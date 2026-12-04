import { render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { KurguEskiGorunum } from './KurguEskiGorunum';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
}

const EDIT = {
  slug: 'f',
  edit_json: {
    fps: 24, baslik: 'F', cozunurluk: [1920, 1080],
    klipler: [{ dosya: '04_cekim/takes/a.mp4', giris: 0, cikis: 3 }],
    ses: [],
  },
  clip_meta: [],
  oneriler: { stil: 'menke', gecis_onerisi: 'sert kesim', renk_kilidi: false },
  hareket_ready: false,
  anlar_ready: false,
  overlay_shots: [],
  exports: [],
};

afterEach(() => vi.restoreAllMocks());

describe('KurguEskiGorunum · eski Kurgu kartları (K9.1, K9.2)', () => {
  it('eski kurgu görünümünü zaman çizelgesi ve kurgu önerisi kartlarıyla gösterir', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn<typeof fetch>((input) => {
        const url = String(input);
        if (url === '/api/projects/f/edit') return Promise.resolve(jsonResponse(EDIT));
        if (url === '/api/projects/f/pickup') {
          return Promise.resolve(jsonResponse({ pickups: [], gecerli_durumlar: [], gecerli_coverage_turleri: [], gecerli_oncelikler: [] }));
        }
        return Promise.resolve(jsonResponse({}));
      }),
    );
    render(<KurguEskiGorunum slug="f" />);
    expect(await screen.findByText(/Zaman Çizelgesi ve Resolve Çıktıları/)).toBeInTheDocument();
    expect(screen.getByText('Motion Graphic / Tipografi katmanlarını bindir')).toBeInTheDocument();
  });
});
