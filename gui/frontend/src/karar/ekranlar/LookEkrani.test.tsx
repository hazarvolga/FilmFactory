import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { LookEkrani } from './LookEkrani';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

function bazLook(overrides: Record<string, unknown> = {}) {
  const dna = {
    schema_version: '1.0',
    kilitli: false,
    kilit_notu: '',
    renk_paleti: ['#12100e', '#e8a13a'],
    yonetmen_dili: {
      referans_etiket: 'barok_chiaroscuro',
      kamera_mizaci: 'ağırbaşlı el kamerası',
      kurgu_ritmi: 'sabırlı',
      alan_derinligi: 'sığ',
    },
    dp_lens_kilidi: {
      odak_araligi_mm: [35, 50],
      en_boy_orani: '2.39:1',
      kamera_hareket_siniri: 'yavaş itme',
      renk_notrlugu: 'nötr, LUT yok',
    },
    isik_profili: {
      ana_yon: 'soldan yan ışık',
      kontrast_duzeyi: 'yüksek',
      sicaklik_tanim: 'soğuk gölge, sıcak vurgu',
      golge_sertligi: 'orta-sert',
      pratik_kaynaklar: ['fener'],
    },
    yasakli_terimler: ['neon glow'],
    degismez_tokenlar: '35mm film dokusu',
  };
  return {
    dna,
    var: true,
    kilitli: false,
    uyarilar: [],
    sablon: dna,
    ...overrides,
  };
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe('LookEkrani', () => {
  it('Look DNA alanlarını ve renk paletini yükler, düzenler ve PUT /look-dna ile kaydeder', async () => {
    const onDegisti = vi.fn();
    const fetchMock = vi.fn<typeof fetch>((input, init) => {
      const url = String(input);
      if (url === '/api/projects/gece-treni/look-dna' && (!init || !init.method)) {
        return Promise.resolve(jsonResponse(bazLook()));
      }
      if (url === '/api/projects/gece-treni/look-dna' && init?.method === 'PUT') {
        const body = JSON.parse(String(init.body)) as { dna: Record<string, unknown> };
        return Promise.resolve(jsonResponse(bazLook({ dna: body.dna })));
      }
      return Promise.resolve(jsonResponse({}));
    });
    vi.stubGlobal('fetch', fetchMock);

    render(<LookEkrani slug="gece-treni" onDegisti={onDegisti} />);

    const kameraInput = await screen.findByLabelText('Kamera mizacı');
    expect(kameraInput).toHaveValue('ağırbaşlı el kamerası');
    expect(screen.getByLabelText('Renk paleti swatch şeridi')).toBeInTheDocument();

    fireEvent.change(kameraInput, { target: { value: 'sabit raylı takip' } });
    fireEvent.change(screen.getByLabelText('Yeni palet rengi'), {
      target: { value: '#9cc98a' },
    });
    fireEvent.click(screen.getByRole('button', { name: '+ Renk ekle' }));
    fireEvent.click(screen.getByRole('button', { name: 'Look DNA kaydet' }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/look-dna',
        expect.objectContaining({ method: 'PUT' }),
      );
    });
    const putCall = fetchMock.mock.calls.find(
      ([u, i]) => String(u) === '/api/projects/gece-treni/look-dna' && i?.method === 'PUT',
    );
    const payload = JSON.parse(String(putCall?.[1]?.body)) as {
      dna: { renk_paleti: string[]; yonetmen_dili: { kamera_mizaci: string } };
    };
    expect(payload.dna.yonetmen_dili.kamera_mizaci).toBe('sabit raylı takip');
    expect(payload.dna.renk_paleti).toContain('#9cc98a');
    expect(onDegisti).toHaveBeenCalledTimes(1);
  });

  it('Look DNA kilitleme ve gerekçe ile kilidi açma akışlarını çalıştırır', async () => {
    const onDegisti = vi.fn();
    const kilitli = bazLook({
      kilitli: true,
      dna: { ...bazLook().dna, kilitli: true, kilit_notu: 'Palet ve ışık tamam' },
    });
    const acik = bazLook({ kilitli: false });

    const fetchMock = vi.fn<typeof fetch>((input, init) => {
      const url = String(input);
      if (url === '/api/projects/gece-treni/look-dna') {
        return Promise.resolve(jsonResponse(bazLook()));
      }
      if (url === '/api/projects/gece-treni/look-dna/lock' && init?.method === 'POST') {
        return Promise.resolve(jsonResponse(kilitli));
      }
      if (url === '/api/projects/gece-treni/look-dna/unlock' && init?.method === 'POST') {
        return Promise.resolve(jsonResponse(acik));
      }
      return Promise.resolve(jsonResponse({}));
    });
    vi.stubGlobal('fetch', fetchMock);

    render(<LookEkrani slug="gece-treni" onDegisti={onDegisti} />);

    const kilitNot = await screen.findByLabelText('Kilit notu');
    fireEvent.change(kilitNot, { target: { value: 'Palet ve ışık tamam' } });
    fireEvent.click(screen.getByRole('button', { name: 'Look DNA kilitle' }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/look-dna/lock',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ not_: 'Palet ve ışık tamam' }),
        }),
      );
    });
    expect(await screen.findByText('Look DNA kilitli')).toBeInTheDocument();

    const gerekce = screen.getByLabelText('Kilidi açma gerekçesi');
    fireEvent.change(gerekce, { target: { value: 'Lens aralığı değişti' } });
    fireEvent.click(screen.getByRole('button', { name: 'Kilidi aç' }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/look-dna/unlock',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ neden: 'Lens aralığı değişti' }),
        }),
      );
    });
    expect(await screen.findByText('Look DNA kilidi açıldı.')).toBeInTheDocument();
    expect(onDegisti).toHaveBeenCalledTimes(2);
  });
});
