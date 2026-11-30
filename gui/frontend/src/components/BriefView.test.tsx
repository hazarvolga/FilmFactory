import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { BriefView } from './BriefView';

const COMPLETE_BRIEF = [
  '# Brief: Test Film',
  '',
  '- Amaç (bu film ne işe yarayacak): Mimari tanıtım filmi',
  '- Süre hedefi: 30 sn',
  '- Platform ve en-boy oranı: YouTube 16:9',
  '- Gösterim bölgesi: TR',
  '- Kurgu modu: standart',
].join('\n');

function stubBriefApi(briefOverrides: Record<string, unknown> = {}, senaryo: Record<string, unknown> = {}) {
  const briefPayload = {
    brief_md: COMPLETE_BRIEF,
    anlatim: 'Kısa bir anlatım.',
    content_line_count: 6,
    territory: ['TR'],
    h3_lisans_kabul: false,
    brief_gate_error: '',
    h3_gate_error: '',
    aspect: '16:9',
    ...briefOverrides,
  };

  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: string | URL) => {
      const url = String(input);
      if (url.endsWith('/brief')) {
        return { ok: true, status: 200, text: async () => JSON.stringify(briefPayload) } as Response;
      }
      if (url.endsWith('/continuity')) {
        return { ok: true, status: 200, text: async () => JSON.stringify({ continuity: {} }) } as Response;
      }
      if (url.endsWith('/story')) {
        return {
          ok: true,
          status: 200,
          text: async () =>
            JSON.stringify({
              anlatim: { var: true, karakter: 18 },
              sinopsis: { durum: 'yok', model: '', zaman: '', onay: null, karakter: 0 },
              senaryo: { durum: 'yok', sahne: 0, detayli: 0, model: '', zaman: '', onay: null, kaynak: '', ...senaryo },
              sinopsis_metin: '',
              sahneler: [],
              yeni_oneriler: [],
            }),
        } as Response;
      }
      if (url.includes('/models')) {
        return { ok: true, status: 200, text: async () => JSON.stringify({ roles: [], cache_only: [] }) } as Response;
      }
      return { ok: true, status: 200, text: async () => '{}' } as Response;
    }),
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('BriefView H3 lisans durumu', () => {
  it('h3_gerekli=false iken H3 lisansı eksiği göstermez, Yayın & Lisans rozeti Açık olur ve bilgilendirme notu gösterir', async () => {
    stubBriefApi({ h3_gerekli: false, h3_lisans_kabul: false, h3_gate_error: '' });

    render(
      <BriefView
        slug="meridian-tower-bim"
        mode="brief"
        onMode={vi.fn()}
        onSaved={vi.fn()}
        notify={vi.fn()}
      />,
    );

    const lisansTab = await screen.findByRole('tab', { name: /Yayın & Lisans/ });
    await waitFor(() => {
      expect(lisansTab.textContent).toContain('Açık');
    });

    expect(screen.queryByRole('button', { name: /MiniMax H3 lisansını okuyup onaylayın/ })).toBeNull();
    expect(screen.queryByText('H3 lisansı')).toBeNull();

    await userEvent.click(lisansTab);
    expect(screen.getByText(/Bu filmde H3 planı yok; lisans onayı gerekmez\./)).toBeTruthy();
  });

  it('h3_gerekli=true ve h3_lisans_kabul=false iken H3 lisansı eksiği ve Onay gerekli rozeti gösterir', async () => {
    stubBriefApi({ h3_gerekli: true, h3_lisans_kabul: false, h3_gate_error: '' });

    render(
      <BriefView
        slug="h3-film"
        mode="brief"
        onMode={vi.fn()}
        onSaved={vi.fn()}
        notify={vi.fn()}
      />,
    );

    const lisansTab = await screen.findByRole('tab', { name: /Yayın & Lisans/ });
    await waitFor(() => {
      expect(lisansTab.textContent).toContain('Onay gerekli');
    });

    expect(screen.getByText('H3 lisansı')).toBeTruthy();

    await userEvent.click(lisansTab);
    expect(screen.getByLabelText(/MiniMax H3 Community License V\.4/)).toBeTruthy();
    expect(screen.queryByText(/Bu filmde H3 planı yok; lisans onayı gerekmez\./)).toBeNull();
  });

  it('h3_gerekli alanı gelmezse geriye dönük uyumluluk için true varsayar', async () => {
    stubBriefApi({ h3_lisans_kabul: false, h3_gate_error: '' });

    render(
      <BriefView
        slug="legacy-film"
        mode="brief"
        onMode={vi.fn()}
        onSaved={vi.fn()}
        notify={vi.fn()}
      />,
    );

    const lisansTab = await screen.findByRole('tab', { name: /Yayın & Lisans/ });
    await waitFor(() => {
      expect(lisansTab.textContent).toContain('Onay gerekli');
    });
    expect(screen.getByText('H3 lisansı')).toBeTruthy();
  });
});

describe('BriefView başlık ve Yaratıcı Ayrıntılar 2 sütunlu düzen', () => {
  const FULL_BRIEF = [
    '# Brief: Test Film',
    '',
    '- Amaç (bu film ne işe yarayacak): Mimari tanıtım filmi',
    '- Süre hedefi: 30 sn',
    '- Platform ve en-boy oranı: YouTube 16:9',
    '- Gösterim bölgesi: TR',
    '- GPU bütçesi: 1 saat',
    '- Ton / duygu: sakin, sinematik',
    '- Kurgu / yönetmen tarzı: tarkovsky',
    '- Referanslar: Blade Runner 2049',
    '- Yasaklar: logo yok',
    '- Ses: anlatım yok',
    '- Müzik: minimal piyano',
    '- Teslim: MP4',
    '- Özel Kamera Notu: 35mm anamorfik',
  ].join('\n');

  it('kapı açıkken yeşil şerit ve "Kapı açık" rozeti yok; tek ana eylem durum cümlesiyle başlıkta yer alır', async () => {
    const onMode = vi.fn();
    stubBriefApi({ brief_md: FULL_BRIEF, h3_gerekli: false, h3_lisans_kabul: false, h3_gate_error: '' });

    render(
      <BriefView
        slug="meridian-tower-bim"
        mode="brief"
        onMode={onMode}
        onSaved={vi.fn()}
        notify={vi.fn()}
      />,
    );

    expect(await screen.findByTestId('brief-durum')).toHaveTextContent('Sinopsis ve sahneler henüz yazılmadı.');
    expect(screen.queryByText('Kapı açık')).toBeNull();
    expect(screen.queryByText(/Brief ve MiniMax H3 bölge kapısı açık/)).toBeNull();

    await userEvent.click(screen.getByRole('button', { name: /Sinopsise git →/ }));
    expect(onMode).not.toHaveBeenCalled();
    expect(await screen.findByRole('tab', { name: /Sinopsis/ })).toHaveAttribute('aria-selected', 'true');
  });

  it('senaryo onaylıyken ana eylem Görsel sürekliliğe geç olur', async () => {
    const onMode = vi.fn();
    stubBriefApi({ brief_md: FULL_BRIEF, h3_gerekli: false, h3_lisans_kabul: false, h3_gate_error: '' },
      { durum: 'onayli', sahne: 17, detayli: 17 });
    render(<BriefView slug="meridian-tower-bim" mode="brief" onMode={onMode} onSaved={vi.fn()} notify={vi.fn()} />);

    expect(await screen.findByTestId('brief-durum')).toHaveTextContent('Hikâye hazır');
    await userEvent.click(screen.getByRole('button', { name: /Görsel sürekliliğe geç →/ }));
    expect(onMode).toHaveBeenCalledWith('mimari');
  });

  it('Yaratıcı Ayrıntılar iç içe alt sekme olmadan 2 sütunlu ızgara ve Kurgu select açılır listesi gösterir', async () => {
    stubBriefApi({ brief_md: FULL_BRIEF, h3_gerekli: false, h3_lisans_kabul: false, h3_gate_error: '' });

    render(
      <BriefView
        slug="meridian-tower-bim"
        mode="brief"
        onMode={vi.fn()}
        onSaved={vi.fn()}
        notify={vi.fn()}
      />,
    );

    const ayrintiTab = await screen.findByRole('tab', { name: /Yaratıcı Ayrıntılar/ });
    await userEvent.click(ayrintiTab);

    // İç içe alt sekme yok (yalnız üstteki 4 ana sekme)
    expect(screen.getAllByRole('tab')).toHaveLength(4);

    // İki sütun başlığı ve tüm alanlar aynı anda görünür
    expect(screen.getByText('Görsel & Anlatı Anayasası')).toBeTruthy();
    expect(screen.getByText('Kurallar, Ses & Teslimat')).toBeTruthy();
    expect(screen.getByLabelText('Ton / duygu')).toHaveValue('sakin, sinematik');
    expect(screen.getByLabelText('Kurgu / yönetmen tarzı')).toHaveAttribute('role', 'combobox');
    expect(screen.getByLabelText('Kurgu / yönetmen tarzı')).toHaveAttribute('data-value', 'tarkovsky');
    expect(screen.getByLabelText('Referanslar')).toHaveValue('Blade Runner 2049');
    expect(screen.getByLabelText('Yasaklar')).toHaveValue('logo yok');
    expect(screen.getByLabelText('Ses')).toHaveValue('anlatım yok');
    expect(screen.getByLabelText('Müzik')).toHaveValue('minimal piyano');
    expect(screen.getByLabelText('Teslim')).toHaveValue('MP4');
    expect(screen.getByLabelText('Özel Kamera Notu')).toHaveValue('35mm anamorfik');
  });
});
