import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ProjeCalismaAlani } from './ProjeCalismaAlani';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe('ProjeCalismaAlani', () => {
  it('Ekran 1 (Başlangıç) Brief alanlarını yükler ve kaydettiğinde PUT /brief ve PUT /brief/anlatim çağırır', async () => {
    const onYenile = vi.fn();
    const fetchMock = vi.fn<typeof fetch>((input, init) => {
      const url = String(input);
      if (url === '/api/projects/gece-treni/brief' && (!init || !init.method || init.method === 'GET')) {
        return Promise.resolve(
          jsonResponse({
            slug: 'gece-treni',
            brief_md: '# İlk brief',
            anlatim: 'Eski anlatım',
            content_line_count: 1,
            territory: ['TR'],
            h3_lisans_kabul: false,
            h3_gerekli: true,
            aspect: '16:9',
            fps: 24,
          }),
        );
      }
      if (url === '/api/projects/gece-treni/brief' && init?.method === 'PUT') {
        return Promise.resolve(
          jsonResponse({
            brief: {
              slug: 'gece-treni',
              brief_md: '# Güncel brief\nTon: gerilim\nSüre: 60 sn',
              anlatim: 'Yeni anlatım metni',
              content_line_count: 3,
              territory: ['TR', 'EU'],
              h3_lisans_kabul: true,
              h3_gerekli: true,
              aspect: '16:9',
              fps: 24,
            },
          }),
        );
      }
      if (url === '/api/projects/gece-treni/brief/anlatim' && init?.method === 'PUT') {
        return Promise.resolve(jsonResponse({ ok: true }));
      }
      return Promise.resolve(jsonResponse({}));
    });
    vi.stubGlobal('fetch', fetchMock);

    render(
      <ProjeCalismaAlani
        slug="gece-treni"
        ekranNo={1}
        ekranAdi="Başlangıç"
        adimlar={[
          {
            id: 'temel',
            ad: 'Temel bilgiler',
            durum: 'bekliyor',
            ekran: 1,
            neden: 'Brief doldurulmalı',
          },
        ]}
        gecmis={[]}
        uyarilar={[]}
        pilotDurum="bosta"
        onYenile={onYenile}
      />,
    );

    const briefAlani = await screen.findByLabelText('Brief metni');
    expect(briefAlani).toHaveValue('# İlk brief');

    fireEvent.change(screen.getByLabelText('Anlatım (hikâye metni)'), {
      target: { value: 'Yeni anlatım metni' },
    });
    fireEvent.change(briefAlani, {
      target: { value: '# Güncel brief\nTon: gerilim\nSüre: 60 sn' },
    });
    fireEvent.change(screen.getByLabelText('Gösterim bölgesi'), {
      target: { value: 'tr, eu' },
    });
    fireEvent.click(screen.getByLabelText('MiniMax H3 lisans koşullarını kabul ediyorum'));
    fireEvent.click(screen.getByRole('button', { name: "Brief'i kaydet" }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/brief',
        expect.objectContaining({
          method: 'PUT',
          body: JSON.stringify({
            brief_md: '# Güncel brief\nTon: gerilim\nSüre: 60 sn',
            territory: ['TR', 'EU'],
            h3_lisans_kabul: true,
          }),
        }),
      );
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/brief/anlatim',
        expect.objectContaining({
          method: 'PUT',
          body: JSON.stringify({ metin: 'Yeni anlatım metni' }),
        }),
      );
    });

    expect(await screen.findByText('Brief kaydedildi.')).toBeInTheDocument();
    expect(onYenile).toHaveBeenCalledTimes(1);
  });

  it('Ekran 1 dışındaki ekranlarda omurga adımlarını ve eksiklik nedenlerini kart listesiyle gösterir', () => {
    const fetchMock = vi.fn<typeof fetch>();
    vi.stubGlobal('fetch', fetchMock);

    render(
      <ProjeCalismaAlani
        slug="gece-treni"
        ekranNo={2}
        ekranAdi="Hikâye"
        adimlar={[
          { id: 'temel', ad: 'Temel bilgiler', durum: 'gecti', ekran: 1 },
          { id: 'anlatim', ad: 'Brief', durum: 'gecti', ekran: 2 },
          {
            id: 'sinopsis',
            ad: 'Sinopsis',
            durum: 'kaldi',
            ekran: 2,
            neden: 'Sinopsis henüz onaylanmadı.',
          },
        ]}
        gecmis={[{ adim: 'anlatim', soz: 'Kaydedildi', kaynak: 'yonetmen' }]}
        uyarilar={[]}
        pilotDurum="bosta"
        onYenile={vi.fn()}
      />,
    );

    expect(screen.getByRole('heading', { name: 'Hikâye' })).toBeInTheDocument();
    expect(screen.getByText('Brief')).toBeInTheDocument();
    expect(screen.getByText('Sinopsis')).toBeInTheDocument();
    expect(screen.getByText('Sinopsis henüz onaylanmadı.')).toBeInTheDocument();
    expect(screen.queryByText('Temel bilgiler')).not.toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });
});
