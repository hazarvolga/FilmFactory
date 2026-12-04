import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { TeslimHub, sadeDetay } from './TeslimHub';

vi.mock('./TeslimEkrani', () => ({
  TeslimEkrani: () => <section aria-label="Teslim çalışma alanı">eski teslim</section>,
}));

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
}
afterEach(() => vi.restoreAllMocks());

const MASTER = {
  slug: 'f', aspect: '16:9', default_size: '3840x2160', default_preset: '', default_engine: '', default_codec: '',
  look: 0, color_standard: 'Rec.709', target_lufs: -14, clips_4k: [],
  masters: [{ name: 'f_4k.mp4', rel_path: '08_teslim/masters/f_4k.mp4' }],
  license_report_exists: false, license_report_md: '',
};
const bolum = (durum: string, maddeler: { id: string; ad: string; durum: string; detay: string }[]) => ({
  durum, maddeler,
  blok_sayisi: maddeler.filter((m) => m.durum === 'blok').length,
  uyari_sayisi: maddeler.filter((m) => m.durum === 'uyari').length,
  ok_sayisi: maddeler.filter((m) => m.durum === 'ok').length,
});
const KAPILAR = {
  durum: 'blok', hazir: false,
  script_gate: bolum('blok', [
    { id: 'brief', ad: 'Brief', durum: 'blok', detay: "brief'te zorunlu alan(lar) bos: Amac, Sure" },
    { id: 'cov', ad: 'Coverage Map', durum: 'uyari', detay: '03_previz/coverage_map.json henuz uretilmemis.' },
  ]),
  look_gate: bolum('uyari', [
    { id: 'kf', ad: 'Keyframe Kapisi', durum: 'uyari', detay: "goz denetimi kaydi yok: sc01_sh02 ('onay ver --kapi keyframe --shot <id> --bakis ok')" },
  ]),
  production_gate: bolum('ok', [{ id: 'take', ad: 'Secili Take', durum: 'ok', detay: 'Tamam' }]),
  editorial_gate: bolum('uyari', [{ id: 'mix', ad: 'Ses Miksi', durum: 'uyari', detay: 'mix-v1.wav: olculen -17.31 LUFS (hedef -14 +/- 1 LUFS).' }]),
};
const ALTYAZI = { hazir: true, kaynak_dil: 'tr', diller: ['tr', 'en'], satir_sayisi: 12, dosyalar: [] };

interface Kurulum { master?: unknown; masterDurum?: number; kapilarDurum?: number; altyazi?: unknown }

function kur({ master = MASTER, masterDurum = 200, kapilarDurum = 200, altyazi = ALTYAZI }: Kurulum = {}) {
  return vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
    const url = String(input);
    if (url.endsWith('/license/report')) return json({ has_critical: false, master: { ...MASTER, license_report_exists: true } });
    if (url.endsWith('/kapilar')) return kapilarDurum === 200 ? json(KAPILAR) : json({ detail: 'Kapılar okunamadı.' }, kapilarDurum);
    if (url.endsWith('/subtitles')) return json(altyazi);
    if (url.endsWith('/master')) return masterDurum === 200 ? json(master) : json({ detail: 'Master okunamadı.' }, masterDurum);
    return json({});
  });
}

describe('sadeDetay', () => {
  it('komut satırı ipuçlarını ve dosya adlarını ayıklar, kalan cümleyi korur', () => {
    expect(sadeDetay("goz denetimi kaydi yok: sc01_sh02 ('onay ver --kapi keyframe --shot <id> --bakis ok')")).toBe('goz denetimi kaydi yok: sc01_sh02');
    expect(sadeDetay('mix-v1.wav: olculen -17.31 LUFS (hedef -14 +/- 1 LUFS).')).toBe('olculen -17.31 LUFS (hedef -14 +/- 1 LUFS).');
    expect(sadeDetay('03_previz/coverage_map.json henuz uretilmemis.')).toBe('henuz uretilmemis.');
    expect(sadeDetay('Look DNA mevcut ancak kilitlenmemis (dna kilitle).')).toBe('Look DNA mevcut ancak kilitlenmemis.');
    expect(sadeDetay('Tamam')).toBe('Tamam');
    expect(sadeDetay('Plan Listesi (shotlist.json)')).toBe('Plan Listesi');
  });
});

describe('TeslimHub', () => {
  it('kontrol grupları ve maddeleri gösterir; seçim değişince orta değişir', async () => {
    kur();
    const { container } = render(<TeslimHub slug="f" />);
    const liste = await screen.findByRole('listbox', { name: 'Son kontroller' });
    const secenekler = within(liste).getAllByRole('option');
    expect(secenekler.map((s) => s.textContent)).toEqual([
      expect.stringContaining('Senaryo'), expect.stringContaining('Görünüm'), expect.stringContaining('Üretim'), expect.stringContaining('Kurgu ve Teslim'),
    ]);
    expect(within(secenekler[0]!).getByText('Engel')).toBeInTheDocument();
    expect(screen.getByText("brief'te zorunlu alan(lar) bos: Amac, Sure")).toBeInTheDocument();
    fireEvent.click(within(liste).getByText('Görünüm'));
    expect(await screen.findByText('goz denetimi kaydi yok: sc01_sh02')).toBeInTheDocument();
    expect(container.textContent).not.toMatch(/--kapi|--shot|coverage_map\.json/);
  });

  it('teslim özeti master, altyazı ve lisans durumunu gösterir; onay kutusu ve süs düğme yoktur', async () => {
    kur();
    render(<TeslimHub slug="f" />);
    const ozet = await screen.findByRole('list', { name: 'Teslim özeti' });
    await waitFor(() => expect(within(ozet).getByText('f_4k.mp4')).toBeInTheDocument());
    expect(within(ozet).getByText('TR, EN')).toBeInTheDocument();
    expect(within(ozet).getByText('Eksik')).toBeInTheDocument();
    expect(within(ozet).getByText('Bu sürümde künye üretimi yok.')).toBeInTheDocument();
    expect(screen.queryAllByRole('checkbox')).toHaveLength(0);
    expect(screen.queryByRole('button', { name: /Teslim paketini hazırla/ })).not.toBeInTheDocument();
  });

  it('Lisans raporunu oluştur ucu çağırır ve özet Hazır olur', async () => {
    const mock = kur();
    const degisti = vi.fn();
    render(<TeslimHub slug="f" onDegisti={degisti} />);
    fireEvent.click(await screen.findByRole('button', { name: 'Lisans raporunu oluştur' }));
    await waitFor(() => expect(mock.mock.calls.some(([u, i]) => String(u).endsWith('/license/report') && i?.method === 'POST')).toBe(true));
    const cagri = mock.mock.calls.find(([u]) => String(u).endsWith('/license/report'));
    expect(JSON.parse(String(cagri?.[1]?.body))).toEqual({ gelir_usd: 0 });
    const ozet = screen.getByRole('list', { name: 'Teslim özeti' });
    await waitFor(() => expect(within(ozet).getAllByText('Hazır').length).toBeGreaterThanOrEqual(2));
    expect(degisti).toHaveBeenCalled();
  });

  it('kontroller okunamazsa sol liste bunu söyler ve işaret göstermez', async () => {
    kur({ kapilarDurum: 500 });
    render(<TeslimHub slug="f" />);
    expect(await screen.findByText('Kontroller okunamadı')).toBeInTheDocument();
    expect(screen.queryByRole('listbox', { name: 'Son kontroller' })).not.toBeInTheDocument();
  });

  it('master yoksa özet Eksik der; altyazı yoksa Yok der', async () => {
    kur({ master: { ...MASTER, masters: [] }, altyazi: { ...ALTYAZI, hazir: false, diller: [] } });
    render(<TeslimHub slug="f" />);
    const ozet = await screen.findByRole('list', { name: 'Teslim özeti' });
    await waitFor(() => expect(within(ozet).getAllByText('Eksik')).toHaveLength(2));
    expect(within(ozet).getByText('Yok')).toBeInTheDocument();
  });

  it('salt okunur iken lisans düğmesi devre dışı, kontrol seçimi açık', async () => {
    kur();
    render(<TeslimHub slug="f" saltOkunur />);
    expect(await screen.findByRole('button', { name: 'Lisans raporunu oluştur' })).toBeDisabled();
    fireEvent.click(await screen.findByText('Üretim'));
    expect(await screen.findByText('Tamam')).toBeInTheDocument();
  });

  it('master okunamazsa hata görünür ve Gelişmiş açılır', async () => {
    kur({ masterDurum: 500 });
    render(<TeslimHub slug="f" />);
    expect(await screen.findByRole('alert')).toHaveTextContent('Master okunamadı.');
    fireEvent.click(screen.getByRole('tab', { name: 'Gelişmiş' }));
    expect(screen.getByRole('region', { name: 'Teslim çalışma alanı' })).toBeInTheDocument();
  });

  it('metinde 5.1, HDR ve dosya adı jargonu geçmez', async () => {
    kur();
    const { container } = render(<TeslimHub slug="f" />);
    await screen.findByRole('listbox', { name: 'Son kontroller' });
    expect(container.textContent).not.toMatch(/5\.1|HDR|LICENSE_REPORT|sinema\.py/);
  });
});
