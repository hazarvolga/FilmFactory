import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { MasterHub, cozunurlukSecenekleri, qcOzeti } from './MasterHub';

vi.mock('./MasterEkrani', () => ({
  MasterEkrani: () => <section aria-label="Master çalışma alanı">eski master</section>,
}));

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
}
afterEach(() => vi.restoreAllMocks());

const MASTER = {
  slug: 'f',
  aspect: '16:9',
  default_size: '3840x2160',
  default_preset: 'youtube_4k',
  default_engine: 'realesrgan',
  default_codec: 'hevc10',
  look: 0,
  color_standard: 'Rec.709',
  target_lufs: -14,
  clips_4k: [],
  masters: [
    { name: 'f_4k_v2.mp4', rel_path: '08_teslim/masters/f_4k_v2.mp4', size_mb: 120 },
    { name: 'f_4k_v1.mov', rel_path: '08_teslim/masters/f_4k_v1.mov', size_mb: 300 },
  ],
  rough_cuts: [{ name: 'rough_v3.mp4', rel_path: '05_kurgu/rough_v3.mp4' }],
  license_report_exists: false,
  license_report_md: '',
};
const BOS = { ...MASTER, masters: [], rough_cuts: [] };
const ONAY = (kilitli: boolean) => ({
  hat_surumu: '2.5.0', zorunlu: true, kapilar: [], closed_gates: [], warnings: [], keyframe: {}, gramer: [],
  kaynak: kilitli ? { picture_lock: 'yonetmen' } : {},
});

interface Kurulum { master?: unknown; kilitli?: boolean; masterDurum?: number; qc?: unknown }

function kur({ master = MASTER, kilitli = true, masterDurum = 200, qc = { ok: true, exit_code: 0, output: 'tamam' } }: Kurulum = {}) {
  return vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
    const url = String(input);
    if (url.endsWith('/master/conform')) return json({ ok: true, job_id: 'is-1' });
    if (url.endsWith('/master/qc')) return json(qc);
    if (url.endsWith('/approvals')) return json(ONAY(kilitli));
    if (url.endsWith('/master')) return masterDurum === 200 ? json(master) : json({ detail: 'Master okunamadı.' }, masterDurum);
    return json({});
  });
}

function govde(mock: ReturnType<typeof kur>, son: string): unknown {
  const cagri = mock.mock.calls.find(([u]) => String(u).endsWith(son));
  return cagri ? JSON.parse(String(cagri[1]?.body)) : undefined;
}

describe('cozunurlukSecenekleri', () => {
  it('en-boy oranına göre en çok üç seçenek verir; varsayılan boyut listede yoksa başa ekler', () => {
    expect(cozunurlukSecenekleri('16:9', '3840x2160').map((s) => s.value)).toEqual(['1920x1080', '2560x1440', '3840x2160']);
    expect(cozunurlukSecenekleri('21:9', '3840x1608').map((s) => s.value)).toEqual(['1920x804', '3840x1608']);
    expect(cozunurlukSecenekleri('9:16', '1080x1920').map((s) => s.value)).toEqual(['1080x1920', '2160x3840']);
    expect(cozunurlukSecenekleri('16:9', '1280x720').map((s) => s.value)[0]).toBe('1280x720');
  });
});

describe('qcOzeti', () => {
  it('araç JSON çıktısından kısa sorun ve uyarı cümleleri ile ölçülen ses yüksekliğini çıkarır', () => {
    const output = JSON.stringify({
      result: 'FAIL',
      failures: ["Rec.709 degil (color_range=yok (beklenen tv)); QuickTime sahte HDR gosterir, 'bitir upscale' ile yeniden yaz"],
      warnings: ['loudness -21.85 LUFS, target -14.0'],
      loudness: { I: -21.85 },
    });
    expect(qcOzeti({ ok: false, exit_code: 2, output })).toEqual({
      sorunlar: ['Rec.709 degil'],
      uyarilar: ['loudness -21.85 LUFS'],
      lufs: -21.85,
    });
  });

  it('JSON olmayan çıktıda ilk dolu satırı sorun olarak verir', () => {
    expect(qcOzeti({ ok: false, exit_code: 1, output: '\nDosya okunamadi\nayrinti' })).toEqual({ sorunlar: ['Dosya okunamadi'], uyarilar: [], lufs: null });
  });
});

describe('MasterHub', () => {
  it('master yokken yer tutucu gösterir, kalite kontrolü devre dışıdır', async () => {
    kur({ master: BOS });
    render(<MasterHub slug="f" />);
    expect(await screen.findByText('Henüz master yok')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Kalite kontrolü çalıştır' })).toBeDisabled();
    expect(screen.getByText('Kurgu yok')).toBeInTheDocument();
  });

  it('master listesi solda; seçili master videoda oynar, başka master seçilince video değişir', async () => {
    kur();
    const { container } = render(<MasterHub slug="f" />);
    const liste = await screen.findByRole('listbox', { name: 'Master dosyaları' });
    expect(within(liste).getAllByRole('option')).toHaveLength(2);
    await waitFor(() => expect(container.querySelector('video')?.getAttribute('src')).toContain('f_4k_v2.mp4'));
    fireEvent.click(within(liste).getByText('f_4k_v1.mov'));
    await waitFor(() => expect(container.querySelector('video')?.getAttribute('src')).toContain('f_4k_v1.mov'));
  });

  it('görüntü kilidi yokken Master oluştur devre dışıdır ve nedeni yazılır', async () => {
    kur({ kilitli: false });
    render(<MasterHub slug="f" />);
    expect(await screen.findByText('Görüntü kilidi onaylanmadan master oluşturulamaz.')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Master oluştur' })).toBeDisabled();
    expect(screen.getByText('Bekliyor')).toBeInTheDocument();
  });

  it('kilit açıkken Master oluştur conform ucuna eski ekranla aynı gövdeyi gönderir; çözünürlük çipi boyutu değiştirir', async () => {
    const mock = kur();
    const degisti = vi.fn();
    render(<MasterHub slug="f" onDegisti={degisti} />);
    await screen.findByText('Onaylı');
    fireEvent.click(screen.getByRole('radio', { name: /1440p/ }));
    fireEvent.click(screen.getByRole('button', { name: 'Master oluştur' }));
    await waitFor(() => expect(govde(mock, '/master/conform')).toEqual({ size: '2560x1440', engine: 'realesrgan', loudnorm: true }));
    expect(await screen.findByRole('status')).toHaveTextContent('Master üretimi başladı');
    expect(degisti).toHaveBeenCalled();
  });

  it('kalite kontrolü çalışmadan onay işareti yoktur; ok yanıtında üç satır işaretlenir', async () => {
    const mock = kur();
    render(<MasterHub slug="f" />);
    const qc = await screen.findByRole('list', { name: 'Kalite kontrolü' });
    expect(within(qc).getAllByText('Henüz denetlenmedi')).toHaveLength(3);
    fireEvent.click(screen.getByRole('button', { name: 'Kalite kontrolü çalıştır' }));
    await waitFor(() => expect(within(qc).getAllByLabelText('Geçti')).toHaveLength(3));
    expect(govde(mock, '/master/qc')).toEqual({ rel_path: '08_teslim/masters/f_4k_v2.mp4', target_lufs: -14, master: true });
    expect(within(qc).getByText('.mp4')).toBeInTheDocument();
  });

  it('kalite kontrolü sorun bildirirse işaret çıkmaz; kısa sorun listesi ve ölçülen ses yüksekliği görünür, ham çıktı görünmez', async () => {
    const output = JSON.stringify({ result: 'FAIL', failures: ['Rec.709 degil (color_range=yok)'], warnings: [], loudness: { I: -17.3 } });
    kur({ qc: { ok: false, exit_code: 2, output } });
    const { container } = render(<MasterHub slug="f" />);
    fireEvent.click(await screen.findByRole('button', { name: 'Kalite kontrolü çalıştır' }));
    const uyari = await screen.findByRole('alert');
    expect(uyari).toHaveTextContent('Kalite kontrolü 1 sorun buldu');
    expect(uyari).toHaveTextContent('Rec.709 degil');
    expect(container.textContent).not.toContain('color_range');
    expect(screen.getByText('-17.3 LUFS ölçüldü (hedef -14)')).toBeInTheDocument();
    expect(screen.queryAllByLabelText('Geçti')).toHaveLength(0);
  });

  it('salt okunur iken iki eylem de devre dışıdır, master seçimi açık kalır', async () => {
    kur();
    render(<MasterHub slug="f" saltOkunur />);
    await screen.findByText('Onaylı');
    expect(screen.getByRole('button', { name: 'Master oluştur' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Kalite kontrolü çalıştır' })).toBeDisabled();
    expect(screen.getAllByRole('option')[1]).not.toHaveAttribute('aria-disabled', 'true');
  });

  it('master verisi okunamazsa hata görünür, liste yanıltıcı metin göstermez, Gelişmiş açılır', async () => {
    kur({ masterDurum: 500 });
    render(<MasterHub slug="f" />);
    expect(await screen.findByRole('alert')).toHaveTextContent('Master okunamadı.');
    expect(screen.getByText('Master listesi okunamadı')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('tab', { name: 'Gelişmiş' }));
    expect(screen.getByRole('region', { name: 'Master çalışma alanı' })).toBeInTheDocument();
  });

  it('metinde ham teknik terim geçmez', async () => {
    kur();
    const { container } = render(<MasterHub slug="f" />);
    await screen.findByText('Onaylı');
    expect(container.textContent).not.toMatch(/LOOK=0|hvc1|realesrgan|loudnorm|conform/i);
  });
});
