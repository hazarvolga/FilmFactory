import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { SkorSesHub, kanallaraAyir, katmanlariTopla } from './SkorSesHub';

vi.mock('./SkorSesEkrani', () => ({
  SkorSesEkrani: () => <section aria-label="Skor ve ses çalışma alanı">eski skor ve ses</section>,
}));

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
}
afterEach(() => vi.restoreAllMocks());

const MUZIK = {
  slug: 'f',
  cues: [
    { id: '1M1', sahne: 'Kıyıya varış', tema: 'A', giris: 0, cikis: 96, secili: '06_ses/muzik/1M1_secili.wav', maket: '06_ses/muzik/1M1_maket.wav', adaylar: [] },
    { id: '1M2', sahne: '', tema: 'A', giris: 96, cikis: 120, secili: null, maket: '06_ses/muzik/1M2_maket.wav', adaylar: [] },
    { id: '1M3', sahne: '', tema: 'B', giris: 120, cikis: 150, secili: null, maket: null, adaylar: [] },
  ],
};
const SES = {
  slug: 'f',
  timeline: { katmanlar: [], toplam_sn: 0 },
  mix_plan: {
    sure: 20,
    katmanlar: [
      { bus: 'dialogue', file: '06_ses/vo/vo1.wav', at: 2, gain_db: 0 },
      { bus: 'music', file: '06_ses/muzik/MX.wav', at: 0, gain_db: -3 },
    ],
    bus_durum: { music: { gain_db: -6, mute: false, solo: false } },
  },
  mix_renders: [],
  latest_mix_rel: '06_ses/mix/mix-v1.wav',
};
const DALGA = { rel_path: 'x', duration_s: 5, energy_curve: [0.2, 1, 0.4] };

interface Kurulum { muzik?: unknown; ses?: unknown; muzikDurum?: number; sesDurum?: number; yamaDurum?: number }

function kur({ muzik = MUZIK, ses = SES, muzikDurum = 200, sesDurum = 200, yamaDurum = 200 }: Kurulum = {}) {
  return vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
    const url = String(input);
    if (init?.method === 'PATCH') {
      if (yamaDurum !== 200) return json({ detail: 'Kanal kaydedilemedi.' }, yamaDurum);
      return json({ ok: true, audio: ses });
    }
    if (url.endsWith('/audio/mix/render')) return json({ ok: true, output: '', audio: ses });
    if (url.endsWith('/audio/measure')) return json({ ok: true, measurement: { integrated_lufs: -15.2 }, raw: '' });
    if (url.includes('/audio/waveform')) return json(DALGA);
    if (url.endsWith('/music')) return muzikDurum === 200 ? json(muzik) : json({ detail: 'Müzik okunamadı.' }, muzikDurum);
    if (url.endsWith('/audio')) return sesDurum === 200 ? json(ses) : json({ detail: 'Ses okunamadı.' }, sesDurum);
    return json({});
  });
}

function yamalar(mock: ReturnType<typeof kur>) {
  return mock.mock.calls.filter(([, init]) => init?.method === 'PATCH');
}

describe('katmanlariTopla ve kanallaraAyir', () => {
  it('miks planı katmanlarını kanala göre gruplar; boş kanallar listede kalır', () => {
    const kanallar = kanallaraAyir(katmanlariTopla(SES as never));
    expect(kanallar.map((k) => k.ad)).toEqual(['Diyalog', 'Efekt', 'Ortam', 'Müzik']);
    expect(kanallar[0]!.katmanlar[0]).toMatchObject({ dosya: '06_ses/vo/vo1.wav', at: 2 });
    expect(kanallar[1]!.katmanlar).toHaveLength(0);
  });

  it('miks planı boşsa kurgu ses şeridini kullanır; rol adlarını kanala çevirir, bilinmeyeni Diğer satırına koyar', () => {
    const ses = {
      ...SES,
      mix_plan: { katmanlar: [] },
      timeline: {
        toplam_sn: 9,
        katmanlar: [
          { rol: 'vo', ad: 'Anlatıcı', at: 1, sure: 3, gain_db: null, kaynak: 'elle', var: true, rel_path: '06_ses/vo/a.wav' },
          { rol: 'foley', ad: 'Adım', at: 4, sure: 1, gain_db: null, kaynak: 'elle', var: true, rel_path: '06_ses/sfx/adim.wav' },
          { rol: 'gizemli', ad: 'Bilinmeyen', at: 5, sure: 1, gain_db: null, kaynak: 'elle', var: false, rel_path: null },
        ],
      },
    };
    const kanallar = kanallaraAyir(katmanlariTopla(ses as never));
    expect(kanallar.map((k) => k.ad)).toEqual(['Diyalog', 'Efekt', 'Foley', 'Ortam', 'Müzik', 'Diğer']);
    expect(kanallar[0]!.katmanlar[0]).toMatchObject({ ad: 'Anlatıcı', sureSn: 3 });
  });
});

describe('SkorSesHub', () => {
  it('cue listesini süre ve rozetleriyle gösterir', async () => {
    kur();
    render(<SkorSesHub slug="f" />);
    const satirlar = await screen.findAllByRole('option');
    expect(satirlar).toHaveLength(3);
    expect(within(satirlar[0]!).getByText('Seçili')).toBeInTheDocument();
    expect(within(satirlar[0]!).getByText(/01:36/)).toBeInTheDocument();
    expect(within(satirlar[1]!).getByText('Maket')).toBeInTheDocument();
  });

  it('oynatıcı seçili dosyayı, yoksa maketi kullanır; ikisi de yoksa yer tutucu gösterir', async () => {
    kur();
    render(<SkorSesHub slug="f" />);
    const satirlar = await screen.findAllByRole('option');
    expect(screen.getByLabelText('Cue 1M1')).toHaveAttribute('src', expect.stringContaining('1M1_secili.wav'));
    fireEvent.click(satirlar[1]!);
    expect(screen.getByLabelText('Cue 1M2')).toHaveAttribute('src', expect.stringContaining('1M2_maket.wav'));
    fireEvent.click(satirlar[2]!);
    expect(screen.getByText('Bu cue için ses yok')).toBeInTheDocument();
  });

  it('kanal şeridi katmanı dalga formuyla çizer ve boş kanalı Boş yazar', async () => {
    const mock = kur();
    render(<SkorSesHub slug="f" />);
    const serit = await screen.findByRole('region', { name: 'Ses zaman çizelgesi' });
    await waitFor(() => expect(within(serit).getAllByRole('img', { name: /dalga formu/ })).toHaveLength(2));
    expect(within(serit).getAllByText('Boş')).toHaveLength(2);
    const dalgaCagrilari = mock.mock.calls.map(([u]) => String(u)).filter((u) => u.includes('/audio/waveform'));
    expect(dalgaCagrilari.some((u) => u.includes(encodeURIComponent('06_ses/vo/vo1.wav')))).toBe(true);
  });

  it('kanal seviyesi kayıtlı değerle açılır; fader değişince gecikmeli olarak kaydedilir', async () => {
    const mock = kur();
    render(<SkorSesHub slug="f" />);
    const fader = await screen.findByRole('slider', { name: 'Müzik seviyesi' });
    expect(fader).toHaveValue('-6');
    fireEvent.change(fader, { target: { value: '-9' } });
    fireEvent.change(fader, { target: { value: '-12' } });
    expect(yamalar(mock)).toHaveLength(0);
    await waitFor(() => expect(yamalar(mock)).toHaveLength(1));
    const [url, init] = yamalar(mock)[0]!;
    expect(String(url)).toContain('/audio/mix-plan/bus/music');
    expect(JSON.parse(String(init?.body))).toEqual({ gain_db: -12 });
  });

  it('M ve S düğmeleri durumu gösterir ve kanalı kaydeder', async () => {
    const mock = kur();
    render(<SkorSesHub slug="f" />);
    const sessiz = await screen.findByRole('button', { name: 'Diyalog sessiz' });
    expect(sessiz).toHaveAttribute('aria-pressed', 'false');
    fireEvent.click(sessiz);
    expect(sessiz).toHaveAttribute('aria-pressed', 'true');
    fireEvent.click(screen.getByRole('button', { name: 'Müzik solo' }));
    await waitFor(() => expect(yamalar(mock)).toHaveLength(2));
    const govdeler = yamalar(mock).map(([u, init]) => [String(u).split('/').pop(), JSON.parse(String(init?.body))]);
    expect(govdeler).toContainEqual(['dialogue', { mute: true }]);
    expect(govdeler).toContainEqual(['music', { solo: true }]);
  });

  it('kanal kaydı başarısız olursa eski değere döner ve hatayı gösterir', async () => {
    kur({ yamaDurum: 500 });
    render(<SkorSesHub slug="f" />);
    const sessiz = await screen.findByRole('button', { name: 'Müzik sessiz' });
    fireEvent.click(sessiz);
    expect(await screen.findByRole('alert')).toHaveTextContent('Kanal kaydedilemedi.');
    expect(sessiz).toHaveAttribute('aria-pressed', 'false');
  });

  it('Miksi önizle render ucunu, Ölçüm yap ölçüm ucunu çağırır ve LUFS değerini gösterir', async () => {
    const mock = kur();
    render(<SkorSesHub slug="f" />);
    fireEvent.click(await screen.findByRole('button', { name: 'Miksi önizle' }));
    await waitFor(() => expect(mock.mock.calls.some(([u, i]) => String(u).endsWith('/audio/mix/render') && i?.method === 'POST')).toBe(true));
    fireEvent.click(screen.getByRole('button', { name: 'Ölçüm yap' }));
    expect(await screen.findByText('-15.2 LUFS')).toBeInTheDocument();
    const olcum = mock.mock.calls.find(([u]) => String(u).endsWith('/audio/measure'))!;
    expect(JSON.parse(String(olcum[1]?.body))).toEqual({ rel_path: '06_ses/mix/mix-v1.wav' });
    expect(screen.getByLabelText('Son miks')).toHaveAttribute('src', expect.stringContaining('mix-v1.wav'));
  });

  it('saltOkunur iken fader, M/S ve eylemler devre dışıdır; oynatıcı açık kalır', async () => {
    kur();
    render(<SkorSesHub slug="f" saltOkunur />);
    expect(await screen.findByRole('slider', { name: 'Müzik seviyesi' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Müzik sessiz' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Miksi önizle' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Ölçüm yap' })).toBeDisabled();
    expect(screen.getByLabelText('Cue 1M1')).toBeInTheDocument();
  });

  it("cue'suz ve katmansız filmde çökmez; yer tutucu gösterir ve miks önizleme kapalıdır", async () => {
    kur({ muzik: { slug: 'f', cues: [] }, ses: { ...SES, mix_plan: { katmanlar: [] }, latest_mix_rel: null } });
    render(<SkorSesHub slug="f" />);
    expect(await screen.findByText("Henüz müzik cue'su yok")).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Miksi önizle' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Ölçüm yap' })).toBeDisabled();
  });

  it('müzik ve ses okunamazsa hatayı gösterir, yanıltıcı boş liste yazmaz; Gelişmiş sekmesi açılır', async () => {
    kur({ muzikDurum: 500, sesDurum: 500 });
    render(<SkorSesHub slug="f" />);
    const uyarilar = await screen.findAllByRole('alert');
    expect(uyarilar.map((u) => u.textContent).join(' ')).toContain('Müzik okunamadı.');
    expect(screen.getByText("Cue'lar okunamadı")).toBeInTheDocument();
    expect(screen.queryByText("Henüz müzik cue'su yok")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('tab', { name: 'Gelişmiş' }));
    expect(screen.getByRole('region', { name: 'Skor ve ses çalışma alanı' })).toBeInTheDocument();
  });
});
