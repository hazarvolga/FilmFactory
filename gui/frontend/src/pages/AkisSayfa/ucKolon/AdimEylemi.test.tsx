import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { AdimEylemi } from './AdimEylemi';
import type { AdimEylemTanimi } from './kolonTipleri';

const DEVAM: AdimEylemTanimi = { metin: 'Devam → 8 Dailies', tur: 'devam', hedefId: 'dailies', devreDisi: false, neden: null };

describe('AdimEylemi', () => {
  it('devam: düğme hedefi seçer', async () => {
    const onSec = vi.fn();
    render(<AdimEylemi tanim={DEVAM} geri={null} donus={null} onSec={onSec} />);
    await userEvent.click(screen.getByRole('button', { name: 'Devam → 8 Dailies' }));
    expect(onSec).toHaveBeenCalledWith('dailies');
  });

  it('devam: bekleyen kayıt yoksa anında geçer (kaydedici sorulur, çağrılacak kayıt yok)', () => {
    const onSec = vi.fn();
    const onDevamOncesi = vi.fn(() => null);
    render(<AdimEylemi tanim={DEVAM} geri={null} donus={null} onSec={onSec} onDevamOncesi={onDevamOncesi} />);
    screen.getByRole('button', { name: 'Devam → 8 Dailies' }).click();
    expect(onDevamOncesi).toHaveBeenCalledTimes(1);
    expect(onSec).toHaveBeenCalledWith('dailies'); // eşzamanlı: beklemeden
  });

  it('devam: bekleyen kayıt varsa önce kaydeder ("Kaydediliyor…", düğme kilitli), başarıda geçer', async () => {
    const onSec = vi.fn();
    let bitir: (v: boolean) => void = () => undefined;
    const kayit = vi.fn(() => new Promise<boolean>((r) => { bitir = r; }));
    render(<AdimEylemi tanim={DEVAM} geri={null} donus={null} onSec={onSec} onDevamOncesi={() => kayit} />);
    await userEvent.click(screen.getByRole('button', { name: 'Devam → 8 Dailies' }));
    expect(kayit).toHaveBeenCalledTimes(1);
    expect(screen.getByRole('button', { name: 'Kaydediliyor…' })).toBeDisabled();
    expect(onSec).not.toHaveBeenCalled();
    bitir(true);
    await waitFor(() => expect(onSec).toHaveBeenCalledWith('dailies'));
    expect(screen.getByRole('button', { name: 'Devam → 8 Dailies' })).toBeEnabled();
  });

  it('devam: kayıt başarısızsa geçilmez, düğme yeniden etkin', async () => {
    const onSec = vi.fn();
    render(<AdimEylemi tanim={DEVAM} geri={null} donus={null} onSec={onSec} onDevamOncesi={() => async () => false} />);
    await userEvent.click(screen.getByRole('button', { name: 'Devam → 8 Dailies' }));
    await waitFor(() => expect(screen.getByRole('button', { name: 'Devam → 8 Dailies' })).toBeEnabled());
    expect(onSec).not.toHaveBeenCalled();
  });

  it('devre dışı: düğme disabled ve neden yanında yazar', () => {
    render(<AdimEylemi tanim={{ ...DEVAM, devreDisi: true, neden: 'Henüz take yok' }} geri={null} donus={null} onSec={vi.fn()} />);
    expect(screen.getByRole('button', { name: 'Devam → 8 Dailies' })).toBeDisabled();
    expect(screen.getByText('Henüz take yok')).toBeVisible();
  });

  it('onay: tıklama onOnayOdak çağırır, onSec çağırmaz', async () => {
    const onSec = vi.fn();
    const onOnayOdak = vi.fn();
    render(<AdimEylemi tanim={{ ...DEVAM, tur: 'onay', metin: 'Onaya git → 3 Look' }} geri={null} donus={null} onSec={onSec} onOnayOdak={onOnayOdak} />);
    await userEvent.click(screen.getByRole('button', { name: 'Onaya git → 3 Look' }));
    expect(onOnayOdak).toHaveBeenCalledTimes(1);
    expect(onSec).not.toHaveBeenCalled();
  });

  it('geri ve dönüş düğmeleri', async () => {
    const onSec = vi.fn();
    render(<AdimEylemi tanim={DEVAM} geri={{ id: 'animatik', ad: '6 Animatik' }} donus={{ id: 'temel', ad: 'Temel bilgiler' }} onSec={onSec} />);
    await userEvent.click(screen.getByRole('button', { name: '← Geri: 6 Animatik' }));
    expect(onSec).toHaveBeenCalledWith('animatik');
    await userEvent.click(screen.getByRole('button', { name: 'Şimdiki adıma dön: Temel bilgiler' }));
    expect(onSec).toHaveBeenCalledWith('temel');
  });

  it('hedefId null (son adım): düğme yok, durum metni', () => {
    render(<AdimEylemi tanim={{ ...DEVAM, hedefId: null, metin: 'Lisans raporu yok' }} geri={null} donus={null} onSec={vi.fn()} />);
    expect(screen.queryByRole('button', { name: 'Lisans raporu yok' })).toBeNull();
    expect(screen.getByRole('status')).toHaveTextContent('Lisans raporu yok');
  });

  it('dönüş hedefi sıradaki üretim adımıysa "Sıradaki adıma dön"', () => {
    render(<AdimEylemi tanim={DEVAM} geri={null} donus={{ id: 'ses', ad: '11 Ses & miks', sirada: true }} onSec={vi.fn()} />);
    expect(screen.getByRole('button', { name: 'Sıradaki adıma dön: 11 Ses & miks' })).toBeInTheDocument();
  });

  it('engel olmayan not da düğmenin yanında yazar', () => {
    render(<AdimEylemi tanim={{ ...DEVAM, neden: 'Take sayısı okunamadı' }} geri={null} donus={null} onSec={vi.fn()} />);
    expect(screen.getByRole('button', { name: 'Devam → 8 Dailies' })).toBeEnabled();
    expect(screen.getByText('Take sayısı okunamadı')).toBeVisible();
  });

  it('ana eylem (rehber bitince sunucunun önerdiği ekran): ikincil düğme, tıklanınca hedefi seçer; tek birincil düğme Devam\'dır', async () => {
    const onSec = vi.fn();
    const { container } = render(<AdimEylemi tanim={DEVAM} geri={null} donus={null} onSec={onSec} ana={{ id: 'storyboard', etiket: 'Niyet ve storyboard' }} />);
    const ana = screen.getByRole('button', { name: 'Niyet ve storyboard →' });
    expect(ana).not.toHaveClass('akis-dugme-ana');
    const birincil = container.querySelectorAll('.akis-dugme-ana');
    expect(birincil).toHaveLength(1);
    expect(birincil[0]).toHaveTextContent('Devam → 8 Dailies');
    await userEvent.click(ana);
    expect(onSec).toHaveBeenCalledWith('storyboard');
    expect(screen.getByRole('button', { name: 'Devam → 8 Dailies' })).toBeEnabled();
  });
});
