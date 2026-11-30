import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { BriefView } from './BriefView';
import { StoryPanel } from './StoryPanel';

const BRIEF = ['# Brief: T', '', '- Tür: Fragman', '- Amaç (bu film ne işe yarayacak): Tanıtım', '- Süre hedefi: 1 dk', '- Platform ve en-boy oranı: YouTube 16:9', '- Gösterim bölgesi: TR', '- GPU bütçesi: 1 saat'].join('\n');
const kanit = { kelime: 400, pik_satir: 17, kimlikli: 17, slugline: 0 };
const STORY = {
  anlatim_tur: { tur: 'plan_listesi', otomatik: true, kanit }, anlatim: { var: true, karakter: 100 },
  sinopsis: { durum: 'taslak', model: '', zaman: '', onay: null, karakter: 40 },
  senaryo: { durum: 'taslak', sahne: 3, detayli: 3, model: '', zaman: '', onay: null, kaynak: '' },
  sinopsis_metin: 'Eski türetilmiş sinopsis metni.', sahneler: [], yeni_oneriler: [],
};
const LINKS = { sayilar: { sahne: 0, plan: 0 }, eksik_kayit: [], kullanilmayan: {}, planlar_sahnesiz: [], sahne_planisiz: [], sahne_sessiz: [], detaysiz: [] };

function stub() {
  vi.stubGlobal('fetch', vi.fn(async (input: string | URL) => {
    const url = String(input);
    const govde = url.endsWith('/brief') ? { brief_md: BRIEF, anlatim: 'x', content_line_count: 6, territory: ['TR'], h3_lisans_kabul: true, h3_gerekli: false, brief_gate_error: '', h3_gate_error: '', aspect: '16:9' }
      : url.endsWith('/story') ? STORY : url.endsWith('/story/baglanti') ? LINKS : url.endsWith('/continuity') ? { continuity: {} } : url.includes('/models') ? { roles: [], cache_only: [] } : {};
    return { ok: true, status: 200, statusText: '', text: async () => JSON.stringify(govde) } as Response;
  }));
}

afterEach(() => { vi.unstubAllGlobals(); });

describe('Hikâye Zinciri tek kart, sekmeli yapı', () => {
  it('anlatım ve hikâye aynı kartta: sekmeler Anlatım, Plan listesi, Sahneler ve senaryo, Kontroller', async () => {
    stub();
    render(<BriefView slug="f" mode="brief" onMode={vi.fn()} onSaved={vi.fn()} notify={vi.fn()} />);
    await userEvent.click(await screen.findByRole('tab', { name: /Hikâye Zinciri/ }));
    const sekmeler = await screen.findByRole('tablist', { name: 'Hikâye halkaları' });
    expect(Array.from(sekmeler.querySelectorAll('[role=tab]')).map((t) => (t.textContent || '').replace(/\d+$/, '').trim()))
      .toEqual(['Anlatım', 'Plan listesi', 'Sahneler ve senaryo', 'Kontroller']);
    expect(document.querySelector('.hikaye-grid')).toBeNull();
    expect(document.querySelectorAll('.story-panel-r')).toHaveLength(1);
  });

  it('sahne varsa sahneler sekmesi açılır; Anlatım sekmesi metin kutusunu aynı kartta gösterir', async () => {
    stub();
    render(<BriefView slug="f" mode="brief" onMode={vi.fn()} onSaved={vi.fn()} notify={vi.fn()} />);
    await userEvent.click(await screen.findByRole('tab', { name: /Hikâye Zinciri/ }));
    expect(await screen.findByRole('tab', { name: /Sahneler ve senaryo/, selected: true })).toBeInTheDocument();
    expect(screen.queryByLabelText('Filmin anlatımı')).toBeNull();
    await userEvent.click(screen.getByRole('tab', { name: 'Anlatım' }));
    const kutu = await screen.findByLabelText('Filmin anlatımı');
    expect(document.querySelector('.story-panel-r')?.contains(kutu)).toBe(true);
  });

  it('plan listesi girdisinde eski türetilmiş sinopsis kapalı bölümde durur', async () => {
    stub();
    render(<StoryPanel slug="f" anlatim="x" notify={vi.fn()} trigger={0} onAddEntity={vi.fn()} onGoContinuity={vi.fn()} tabIstegi={{ tab: 'sinopsis', n: 1 }} />);
    const ozet = await screen.findByText(/Türetilmiş kısa özet/);
    expect(ozet.closest('details')).not.toHaveAttribute('open');
    expect(screen.getByRole('button', { name: /Plan ve sahneleri oluştur/ })).toBeInTheDocument();
  });

  it('plan listesi yolunda "Sinopsisi onayla" gösterilmez; fikir yolunda gösterilir', async () => {
    stub();
    const { unmount } = render(<StoryPanel slug="f" anlatim="x" notify={vi.fn()} trigger={0} onAddEntity={vi.fn()} onGoContinuity={vi.fn()} tabIstegi={{ tab: 'sinopsis', n: 1 }} />);
    await screen.findByText(/Türetilmiş kısa özet/);
    expect(screen.queryByRole('button', { name: 'Sinopsisi onayla' })).toBeNull();
    unmount();
    vi.stubGlobal('fetch', vi.fn(async (input: string | URL) => {
      const url = String(input);
      const govde = url.endsWith('/story') ? { ...STORY, anlatim_tur: { tur: 'fikir', otomatik: true, kanit }, senaryo: { ...STORY.senaryo, sahne: 0 } }
        : url.endsWith('/story/baglanti') ? LINKS : {};
      return { ok: true, status: 200, statusText: '', text: async () => JSON.stringify(govde) } as Response;
    }));
    render(<StoryPanel slug="f" anlatim="x" notify={vi.fn()} trigger={0} onAddEntity={vi.fn()} onGoContinuity={vi.fn()} tabIstegi={{ tab: 'sinopsis', n: 1 }} />);
    expect(await screen.findByLabelText('Onay notu')).toBeInTheDocument();
  });
});
