import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { KurguHub, sonKurguVideosu } from './KurguHub';

vi.mock('./KurguEkrani', () => ({
  KurguEkrani: () => <section aria-label="Kurgu çalışma alanı">eski kurgu</section>,
}));

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
}
afterEach(() => vi.restoreAllMocks());

const EDIT = {
  slug: 'f',
  edit_json: {
    fps: 24,
    klipler: [
      { shot: 'sc01_sh01', take: '04_cekim/takes/a.mp4', giris: 0, cikis: 48 },
      { shot: 'sc01_sh02', take: '04_cekim/takes/b.mp4', giris: 24, cikis: 96 },
    ],
  },
  clip_meta: [
    { shot: 'sc01_sh01', thumb_rel_path: '03_previz/keyframes/a.png', notes_tr: 'pazarı kur' },
    { shot: 'sc01_sh02', thumb_rel_path: null, notes_tr: 'kovalamaca' },
  ],
  hareket_ready: false,
  anlar_ready: false,
  exports: [
    { name: 'rough_v1.mp4', rel_path: '05_kurgu/rough_v1.mp4', ext: 'mp4', mtime: 10 },
    { name: 'rough_v2.mp4', rel_path: '05_kurgu/rough_v2.mp4', ext: 'mp4', mtime: 20 },
    { name: 'rough_v2.fcpxml', rel_path: '05_kurgu/rough_v2.fcpxml', ext: 'fcpxml', mtime: 21 },
  ],
};
const BOS = { ...EDIT, edit_json: { fps: 24, klipler: [] }, clip_meta: [], exports: [] };
const ONAY = (kilitli: boolean) => ({
  hat_surumu: '2.5.0', zorunlu: true, kapilar: [], closed_gates: [], warnings: [], keyframe: {}, gramer: [],
  kaynak: kilitli ? { picture_lock: 'yonetmen' } : {},
});
const PICKUP = { pickups: [{ pickup_id: 'p1', durum: 'bekliyor' }, { pickup_id: 'p2', durum: 'cekildi' }], gecerli_durumlar: [], gecerli_coverage_turleri: [], gecerli_oncelikler: [] };

interface Kurulum { edit?: unknown; editDurum?: number; kilitli?: boolean }

function kur({ edit = EDIT, editDurum = 200, kilitli = false }: Kurulum = {}) {
  let kilit = kilitli;
  return vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
    const url = String(input);
    const metot = init?.method ?? 'GET';
    if (url.endsWith('/approvals/picture-lock')) {
      kilit = metot === 'POST';
      return json(ONAY(kilit));
    }
    if (url.endsWith('/approvals')) return json(ONAY(kilit));
    if (url.endsWith('/edit/sync-selected')) return json({ synced: true, clip_count: 2, edit });
    if (url.endsWith('/edit/rough')) return json({ ok: true, job_id: 'is-1' });
    if (url.endsWith('/pickup')) return json(PICKUP);
    if (url.endsWith('/edit')) return editDurum === 200 ? json(edit) : json({ detail: 'Kurgu okunamadı.' }, editDurum);
    return json({});
  });
}

function cagri(mock: ReturnType<typeof kur>, son: string, metot = 'POST') {
  return mock.mock.calls.find(([u, i]) => String(u).endsWith(son) && (i?.method ?? 'GET') === metot);
}

describe('sonKurguVideosu', () => {
  it('dışa aktarımlardan en yeni video dosyasını seçer, kurgu dosyalarını atlar', () => {
    expect(sonKurguVideosu(EDIT.exports)?.rel_path).toBe('05_kurgu/rough_v2.mp4');
    expect(sonKurguVideosu([{ name: 'x.edl', rel_path: 'x.edl', ext: 'edl' }])).toBeNull();
  });
});

describe('KurguHub', () => {
  it('solda klipler süreleriyle; ortada son kurgu videosu ve klip şeridi', async () => {
    kur();
    const { container } = render(<KurguHub slug="f" />);
    const liste = await screen.findByRole('listbox', { name: 'Klipler' });
    const satirlar = within(liste).getAllByRole('option');
    expect(satirlar).toHaveLength(2);
    expect(satirlar[0]).toHaveTextContent('sc01_sh01');
    expect(satirlar[0]).toHaveTextContent('00:02');
    expect(satirlar[1]).toHaveTextContent('00:03');
    await waitFor(() => expect(container.querySelector('video')?.getAttribute('src')).toContain('rough_v2.mp4'));
    expect(screen.getByRole('group', { name: 'Klip şeridi' }).children).toHaveLength(2);
  });

  it('kurgu boşken yer tutucu ve doldurma önerisi; kaba kurgu devre dışı', async () => {
    kur({ edit: BOS });
    render(<KurguHub slug="f" />);
    expect(await screen.findByText('Henüz kurgu videosu yok')).toBeInTheDocument();
    expect(screen.getByText('Klip yok')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Kaba kurgu çıkar' })).toBeDisabled();
    expect(screen.getByRole('button', { name: "Seçili take'lerden doldur" })).toBeEnabled();
  });

  it("Seçili take'lerden doldur ucu çağırır; Kaba kurgu çıkar eski ekranın varsayılan gövdesini gönderir", async () => {
    const mock = kur();
    const degisti = vi.fn();
    render(<KurguHub slug="f" onDegisti={degisti} />);
    fireEvent.click(await screen.findByRole('button', { name: "Seçili take'lerden doldur" }));
    await waitFor(() => expect(cagri(mock, '/edit/sync-selected')).toBeTruthy());
    fireEvent.click(screen.getByRole('button', { name: 'Kaba kurgu çıkar' }));
    await waitFor(() => expect(cagri(mock, '/edit/rough')).toBeTruthy());
    expect(JSON.parse(String(cagri(mock, '/edit/rough')![1]!.body))).toEqual({ render_yok: false, katman_bindir: false, mute_clip_audio: true });
    expect(await screen.findByRole('status')).toHaveTextContent('Kaba kurgu başladı');
    expect(degisti).toHaveBeenCalled();
  });

  it('Resim kilidini onayla not boşken etkindir ve tıklanınca boş notla istek gönderir', async () => {
    const mock = kur();
    render(<KurguHub slug="f" />);
    const onayla = await screen.findByRole('button', { name: 'Resim kilidini onayla' });
    expect(onayla).toBeEnabled();
    fireEvent.click(onayla);
    await waitFor(() => expect(JSON.parse(String(cagri(mock, '/approvals/picture-lock')![1]!.body))).toEqual({ note: '' }));
  });

  it('resim kilidi yönetmen notuyla onaylanır; kilitliyken kaldırılabilir', async () => {
    const mock = kur();
    render(<KurguHub slug="f" />);
    const onayla = await screen.findByRole('button', { name: 'Resim kilidini onayla' });
    expect(onayla).toBeEnabled();
    fireEvent.change(screen.getByLabelText('Notunuz (isteğe bağlı)'), { target: { value: 'Kesim tamam' } });
    fireEvent.click(onayla);
    await waitFor(() => expect(JSON.parse(String(cagri(mock, '/approvals/picture-lock')![1]!.body))).toEqual({ note: 'Kesim tamam' }));
    fireEvent.click(await screen.findByRole('button', { name: 'Kilidi kaldır' }));
    await waitFor(() => expect(cagri(mock, '/approvals/picture-lock', 'DELETE')).toBeTruthy());
    expect(await screen.findByRole('button', { name: 'Resim kilidini onayla' })).toBeInTheDocument();
  });

  it('ek çekim kuyruğunda bekleyen sayısını gösterir', async () => {
    kur();
    render(<KurguHub slug="f" />);
    expect(await screen.findByText('1 bekliyor')).toBeInTheDocument();
  });

  it('salt okunur iken yazan düğmeler ve not alanı kapalı, klip seçimi açık', async () => {
    kur();
    render(<KurguHub slug="f" saltOkunur />);
    expect(await screen.findByRole('button', { name: 'Kaba kurgu çıkar' })).toBeDisabled();
    expect(screen.getByRole('button', { name: "Seçili take'lerden doldur" })).toBeDisabled();
    expect(screen.getByLabelText('Notunuz (isteğe bağlı)')).toBeDisabled();
    fireEvent.click(within(screen.getByRole('listbox', { name: 'Klipler' })).getByText('sc01_sh02'));
    expect(within(screen.getByRole('listbox', { name: 'Klipler' })).getAllByRole('option')[1]).toHaveAttribute('aria-selected', 'true');
  });

  it('kurgu okunamazsa hata görünür, liste yanıltıcı metin göstermez, Gelişmiş açılır', async () => {
    kur({ editDurum: 500 });
    render(<KurguHub slug="f" />);
    expect(await screen.findByRole('alert')).toHaveTextContent('Kurgu okunamadı.');
    expect(screen.getByText('Klipler okunamadı')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('tab', { name: 'Gelişmiş' }));
    expect(screen.getByRole('region', { name: 'Kurgu çalışma alanı' })).toBeInTheDocument();
  });

  it('metinde dosya adı ve komut jargonu geçmez', async () => {
    kur();
    const { container } = render(<KurguHub slug="f" />);
    await screen.findByRole('listbox', { name: 'Klipler' });
    expect(container.textContent).not.toMatch(/edit\.json|EDL|FCPXML|render_yok|Kilit 2/);
  });
});
