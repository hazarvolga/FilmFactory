import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, within } from '@testing-library/react';
import type { PilotYaniti } from '../api';
import { KararSahnesi } from './KararSahnesi';

function veriYap(karar: string, adim: string, kv: Record<string, unknown> = {}): PilotYaniti {
  return {
    pilot: {
      durum: 'karar_bekliyor', adim, karar, sor: [], gecmis: [], uyarilar: [], teslim: null, son_hata: null,
    },
    omurga: {
      adimlar: [{ id: adim, ad: 'Karar adımı', durum: 'bekliyor', ekran: 2 }],
      siradaki: adim,
      kip: 'yonetmen',
    },
    ekranlar: { '2': 'Hikâye' },
    karar_verisi: kv,
  } as PilotYaniti;
}

function cizer(veri: PilotYaniti, calismaAlani: React.ReactNode | null = <p>calisma alani</p>) {
  const onGonder = vi.fn();
  render(<KararSahnesi slug="deneme" veri={veri} gonderiliyor={false} onGonder={onGonder} calismaAlani={calismaAlani} onOzetAc={vi.fn()} />);
  return { onGonder };
}

beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(new Response(JSON.stringify({}), { status: 200 }))));
});
afterEach(() => vi.unstubAllGlobals());

describe('KararSahnesi', () => {
  it('karar bekliyorken karar kartı sağ panelde ve çalışma alanı ortada görünür', () => {
    cizer(veriYap('sinopsis', 'sinopsis', { metin: 'Kaptan haritaya eğilir.' }));
    const sag = screen.getByRole('region', { name: 'Ayrıntı paneli' });
    expect(within(sag).getByText('Yönetmen kararı')).toBeInTheDocument();
    expect(within(sag).getByText(/Kaptan haritaya eğilir/)).toBeInTheDocument();
    const orta = screen.getByRole('region', { name: 'Çalışma alanı' });
    expect(within(orta).getByText('calisma alani')).toBeInTheDocument();
  });

  it('adım ekrana eşlenemezse karar yine sağ panelde ve orta alan Proje özeti kısayoludur', () => {
    const onOzetAc = vi.fn();
    render(
      <KararSahnesi
        slug="deneme"
        veri={veriYap('sinopsis', 'sinopsis', { metin: 'Metin' })}
        gonderiliyor={false}
        onGonder={vi.fn()}
        calismaAlani={null}
        onOzetAc={onOzetAc}
      />,
    );
    expect(
      within(screen.getByRole('region', { name: 'Ayrıntı paneli' })).getByPlaceholderText(
        'Onay notu zorunlu: hikâye onayı sizin sözünüzle kaydedilir.',
      ),
    ).toBeInTheDocument();
    const orta = screen.getByRole('region', { name: 'Çalışma alanı' });
    fireEvent.click(within(orta).getByRole('button', { name: 'Proje özetine git' }));
    expect(onOzetAc).toHaveBeenCalledTimes(1);
  });

  it('sinopsis kararı mevcut yükle karar_ver gönderir', () => {
    const { onGonder } = cizer(veriYap('sinopsis', 'sinopsis', { metin: 'Metin' }));
    fireEvent.change(screen.getByPlaceholderText('Onay notu zorunlu: hikâye onayı sizin sözünüzle kaydedilir.'), {
      target: { value: 'Uygun' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Sinopsisi onayla ve mastera kadar ilerle' }));
    expect(onGonder).toHaveBeenCalledWith('karar_ver', { karar: 'sinopsis', not: 'Uygun' });
  });

  it('onay kararı not ile karar_ver gönderir', () => {
    const { onGonder } = cizer(veriYap('plan_onay', 'plan_onay', { ozet: 'Plan hazır' }));
    expect(screen.getByText('Plan hazır')).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Onay notu'), { target: { value: 'Tamam' } });
    fireEvent.click(screen.getByRole('button', { name: /onayla/i }));
    expect(onGonder).toHaveBeenCalledWith('karar_ver', { karar: 'plan_onay', not: 'Tamam' });
  });

  it.each([
    ['master_teslim', 'master', { codecler: [], boyutlar: [] }],
    ['look_oneri', 'look_oneri', {}],
  ])('%s kararı sağ panelde render edilir', (karar, adim, kv) => {
    cizer(veriYap(karar, adim, kv));
    const sag = screen.getByRole('region', { name: 'Ayrıntı paneli' });
    expect(within(sag).getByText('Yönetmen kararı')).toBeInTheDocument();
    expect(sag.querySelector('section')).not.toBeNull();
  });
});
