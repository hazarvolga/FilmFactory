import { render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { MasterEskiGorunum, SkorSesEskiGorunum, TeslimEskiGorunum } from './EskiGorunumler';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
}

const MUZIK = { slug: 'f', fsq_available: false, mx_tam_rel: null, mx_sculpted_rel: null, score_plan_present: false, cues: [] };
const SES = {
  slug: 'f', sound: { items: [] }, sfx_items: [], timeline: { katmanlar: [], toplam_sn: 0 },
  mix_plan: {}, mix_renders: [], latest_mix_rel: null, stems: [], vo_files: [],
};
const MASTER = {
  slug: 'f', aspect: '16:9', default_size: '3840x2160', default_preset: 'p', default_engine: 'e', default_codec: 'hevc',
  look: 0, color_standard: 'bt709', target_lufs: -14, clips_4k: [], masters: [], rough_cuts: [],
  license_report_exists: false, license_report_md: '',
};

function sahteSunucu() {
  const fetchMock = vi.fn<typeof fetch>((input) => {
    const url = String(input);
    if (url === '/api/projects/f/music') return Promise.resolve(jsonResponse(MUZIK));
    if (url === '/api/projects/f/audio') return Promise.resolve(jsonResponse(SES));
    if (url === '/api/projects/f/master') return Promise.resolve(jsonResponse(MASTER));
    return Promise.resolve(jsonResponse({}));
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

afterEach(() => vi.restoreAllMocks());

describe('Eski Studio görünümleri aynen (K10, K11, K12)', () => {
  it('Skor ve ses: eski BesteciView ve SesMiksView kendi verilerini okur', async () => {
    const fetchMock = sahteSunucu();
    render(<SkorSesEskiGorunum slug="f" />);
    await waitFor(() => {
      const urller = fetchMock.mock.calls.map((c) => String(c[0]));
      expect(urller).toContain('/api/projects/f/music');
      expect(urller).toContain('/api/projects/f/audio');
    });
  });

  it('Master: eski master görünümü başlığıyla gelir', async () => {
    sahteSunucu();
    render(<MasterEskiGorunum slug="f" />);
    expect(await screen.findByText(/4K Rec\.709 Master ve Dağıtım/)).toBeInTheDocument();
  });

  it('Teslim: lisans raporu eski görünümden gelir', async () => {
    sahteSunucu();
    render(<TeslimEskiGorunum slug="f" />);
    expect(await screen.findByText('Lisans ve Teslimat Raporu (LICENSE_REPORT.md)')).toBeInTheDocument();
  });
});
