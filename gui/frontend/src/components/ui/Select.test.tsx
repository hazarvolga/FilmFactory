import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { secimYap } from '../../test-utils/select';
import { Select, type SelectOption } from './Select';

const OPTS: SelectOption[] = [
  { value: 'a', label: 'Alfa' },
  { value: 'b', label: 'Bravo' },
  { value: 'c', label: 'Charlie', disabled: true },
  { value: 'g', label: 'Golf' },
  { value: 'gr', label: 'Granit' },
];

function Harness({ options = OPTS, initial = 'a', onChange, ...rest }: {
  options?: SelectOption[]; initial?: string; onChange?: (v: string) => void; [k: string]: unknown;
}) {
  const [v, setV] = useState(initial);
  return <Select aria-label="Harf" value={v} options={options} onChange={(n) => { setV(n); onChange?.(n); }} {...rest} />;
}

let contentHeight = 200;
let rect = { top: 100, bottom: 130, left: 20, width: 200 };

beforeEach(() => {
  contentHeight = 200;
  rect = { top: 100, bottom: 130, left: 20, width: 200 };
  vi.spyOn(HTMLButtonElement.prototype, 'getBoundingClientRect').mockImplementation(
    () => ({ ...rect, right: rect.left + rect.width, height: rect.bottom - rect.top, x: rect.left, y: rect.top, toJSON: () => ({}) }) as DOMRect,
  );
  Object.defineProperty(HTMLElement.prototype, 'scrollHeight', { configurable: true, get: () => contentHeight });
  Object.defineProperty(window, 'innerHeight', { configurable: true, value: 800 });
  Object.defineProperty(window, 'innerWidth', { configurable: true, value: 1200 });
});

afterEach(() => {
  vi.restoreAllMocks();
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  delete (HTMLElement.prototype as any).scrollHeight;
});

const popup = () => screen.getByRole('listbox');

describe('Select', () => {
  it('ARIA: combobox, kapalıyken listbox yok, seçili etiketi gösterir', () => {
    render(<Harness />);
    const t = screen.getByRole('combobox', { name: 'Harf' });
    expect(t).toHaveAttribute('aria-haspopup', 'listbox');
    expect(t).toHaveAttribute('aria-expanded', 'false');
    expect(t).toHaveTextContent('Alfa');
    expect(screen.queryByRole('listbox')).toBeNull();
  });

  it('varsayılan olarak AŞAĞI açılır, genişlik ve max-height ayarlanır', async () => {
    render(<Harness />);
    await userEvent.click(screen.getByRole('combobox'));
    const p = popup();
    expect(p).toHaveAttribute('data-placement', 'bottom');
    expect(p.style.top).toBe('134px');
    expect(p.style.minWidth).toBe('200px');
    expect(p.style.maxHeight).toBe('658px'); // 800 - 130 - 4 - 8
    expect(screen.getByRole('combobox')).toHaveAttribute('aria-expanded', 'true');
    expect(screen.getByRole('combobox')).toHaveAttribute('aria-controls', p.id);
  });

  it('yalnızca altta yer yoksa ve üstte daha çok yer varsa YUKARI döner', async () => {
    rect = { top: 600, bottom: 630, left: 20, width: 200 };
    Object.defineProperty(window, 'innerHeight', { configurable: true, value: 700 });
    contentHeight = 300;
    render(<Harness />);
    await userEvent.click(screen.getByRole('combobox'));
    const p = popup();
    expect(p).toHaveAttribute('data-placement', 'top');
    expect(p.style.bottom).toBe('104px');
    expect(p.style.maxHeight).toBe('588px');
  });

  it('içerik kısaysa (alttaki boşluğa sığıyorsa) yukarı dönmez', async () => {
    rect = { top: 600, bottom: 630, left: 20, width: 200 };
    Object.defineProperty(window, 'innerHeight', { configurable: true, value: 700 });
    contentHeight = 40;
    render(<Harness />);
    await userEvent.click(screen.getByRole('combobox'));
    expect(popup()).toHaveAttribute('data-placement', 'bottom');
    expect(popup().style.maxHeight).toBe('58px');
  });

  it('üstte de yer azsa aşağıda kalır', async () => {
    rect = { top: 20, bottom: 50, left: 20, width: 200 };
    Object.defineProperty(window, 'innerHeight', { configurable: true, value: 100 });
    contentHeight = 300;
    render(<Harness />);
    await userEvent.click(screen.getByRole('combobox'));
    expect(popup()).toHaveAttribute('data-placement', 'bottom');
  });

  it('uzun listede max-height ayarlıdır ve tüm seçenekler listelenir', async () => {
    const many = Array.from({ length: 80 }, (_, i) => ({ value: `v${i}`, label: `Öğe ${i}` }));
    contentHeight = 80 * 32;
    render(<Harness options={many} initial="v0" />);
    await userEvent.click(screen.getByRole('combobox'));
    expect(within(popup()).getAllByRole('option')).toHaveLength(80);
    expect(popup().style.maxHeight).toBe('658px');
  });

  it('klavye: ok tuşları açar, hareket eder, devre dışı atlanır, Enter seçer ve odak tetikleyicide kalır', async () => {
    const onChange = vi.fn();
    render(<Harness onChange={onChange} />);
    const t = screen.getByRole('combobox');
    t.focus();
    await userEvent.keyboard('{ArrowDown}');
    expect(t).toHaveAttribute('aria-expanded', 'true');
    const opts = within(popup()).getAllByRole('option');
    expect(t).toHaveAttribute('aria-activedescendant', opts[0].id);
    await userEvent.keyboard('{ArrowDown}{ArrowDown}');
    expect(t).toHaveAttribute('aria-activedescendant', opts[3].id); // Charlie (devre dışı) atlandı
    await userEvent.keyboard('{Home}');
    expect(t).toHaveAttribute('aria-activedescendant', opts[0].id);
    await userEvent.keyboard('{End}');
    expect(t).toHaveAttribute('aria-activedescendant', opts[4].id);
    await userEvent.keyboard('{PageUp}');
    expect(t).toHaveAttribute('aria-activedescendant', opts[0].id);
    await userEvent.keyboard('{PageDown}{ArrowUp}{Enter}');
    expect(onChange).toHaveBeenCalledWith('g');
    expect(screen.queryByRole('listbox')).toBeNull();
    expect(t).toHaveFocus();
    expect(t).toHaveTextContent('Golf');
  });

  it('Enter ve Space ile açılır', async () => {
    render(<Harness />);
    const t = screen.getByRole('combobox');
    t.focus();
    await userEvent.keyboard('{Enter}');
    expect(t).toHaveAttribute('aria-expanded', 'true');
    await userEvent.keyboard('{Escape}');
    await userEvent.keyboard(' ');
    expect(t).toHaveAttribute('aria-expanded', 'true');
  });

  it('type-ahead: önek eşleşir, 500 ms sonra tampon sıfırlanır', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      render(<Harness />);
      const t = screen.getByRole('combobox');
      t.focus();
      await userEvent.keyboard('{ArrowDown}');
      const opts = within(popup()).getAllByRole('option');
      await userEvent.keyboard('g');
      expect(t).toHaveAttribute('aria-activedescendant', opts[3].id);
      await userEvent.keyboard('r');
      expect(t).toHaveAttribute('aria-activedescendant', opts[4].id);
      await vi.advanceTimersByTimeAsync(600);
      await userEvent.keyboard('b');
      expect(t).toHaveAttribute('aria-activedescendant', opts[1].id);
    } finally {
      vi.useRealTimers();
    }
  });

  it('Escape kapatır ve odağı tetikleyiciye döndürür', async () => {
    render(<Harness />);
    const t = screen.getByRole('combobox');
    await userEvent.click(t);
    await userEvent.keyboard('{Escape}');
    expect(screen.queryByRole('listbox')).toBeNull();
    expect(t).toHaveFocus();
  });

  it('dışarı tıklama ve Tab kapatır', async () => {
    render(<><Harness /><button type="button">dış</button></>);
    const t = screen.getByRole('combobox');
    await userEvent.click(t);
    await userEvent.click(screen.getByRole('button', { name: 'dış' }));
    expect(screen.queryByRole('listbox')).toBeNull();
    await userEvent.click(t);
    await userEvent.keyboard('{Tab}');
    expect(screen.queryByRole('listbox')).toBeNull();
  });

  it('tetikleyiciyi taşıyan sayfa kaydırılınca kapanır, liste içi kaydırma kapatmaz', async () => {
    render(<Harness />);
    await userEvent.click(screen.getByRole('combobox'));
    popup().dispatchEvent(new Event('scroll'));
    expect(screen.queryByRole('listbox')).not.toBeNull();
    document.dispatchEvent(new Event('scroll'));
    await vi.waitFor(() => expect(screen.queryByRole('listbox')).toBeNull());
  });

  it('devre dışı seçenek seçilemez; seçili öğe aria-selected olur', async () => {
    const onChange = vi.fn();
    render(<Harness onChange={onChange} />);
    await userEvent.click(screen.getByRole('combobox'));
    const charlie = screen.getByRole('option', { name: 'Charlie' });
    expect(charlie).toHaveAttribute('aria-disabled', 'true');
    await userEvent.click(charlie);
    expect(onChange).not.toHaveBeenCalled();
    expect(screen.getByRole('listbox')).toBeInTheDocument();
    expect(screen.getByRole('option', { name: 'Alfa' })).toHaveAttribute('aria-selected', 'true');
  });

  it('aynı değer seçilince onChange çağrılmaz', async () => {
    const onChange = vi.fn();
    render(<Harness onChange={onChange} />);
    await secimYap(userEvent, 'Harf', 'Alfa');
    expect(onChange).not.toHaveBeenCalled();
  });

  it('devre dışı tetikleyici açılmaz', async () => {
    render(<Harness disabled />);
    await userEvent.click(screen.getByRole('combobox'));
    expect(screen.queryByRole('listbox')).toBeNull();
  });

  it('grup başlıkları gösterilir; <option>/<optgroup> çocukları okunur', async () => {
    render(
      <Select aria-label="Motor" value="x" onChange={vi.fn()}>
        <optgroup label="Yerel"><option value="x">Ex</option><option value="y" disabled>Why</option></optgroup>
        <optgroup label="Bulut"><option value="z">Zed</option></optgroup>
      </Select>,
    );
    await userEvent.click(screen.getByRole('combobox'));
    expect(within(popup()).getByText('Yerel')).toBeInTheDocument();
    expect(within(popup()).getByText('Bulut')).toBeInTheDocument();
    expect(within(popup()).getAllByRole('option')).toHaveLength(3);
    expect(screen.getByRole('option', { name: 'Why' })).toHaveAttribute('aria-disabled', 'true');
  });

  it('secimYap yardımcısı değer ile de seçer', async () => {
    const onChange = vi.fn();
    render(<Harness onChange={onChange} />);
    await secimYap(userEvent, 'Harf', 'gr');
    expect(onChange).toHaveBeenCalledWith('gr');
  });

  it('prefers-reduced-motion: animasyonsuz sınıf', async () => {
    vi.stubGlobal('matchMedia', (q: string) => ({ matches: q.includes('reduce'), media: q, addEventListener: vi.fn(), removeEventListener: vi.fn() }));
    render(<Harness />);
    await userEvent.click(screen.getByRole('combobox'));
    expect(popup()).toHaveClass('is-reduced-motion');
  });

  it('hareket serbestse animasyonsuz sınıf yoktur', async () => {
    render(<Harness />);
    await userEvent.click(screen.getByRole('combobox'));
    expect(popup()).not.toHaveClass('is-reduced-motion');
  });

  it('diyalog içindeyse liste o diyaloğa, değilse body’ye taşınır', async () => {
    const { unmount } = render(<Harness />);
    await userEvent.click(screen.getByRole('combobox'));
    expect(popup().parentElement).toBe(document.body);
    unmount();
    render(<dialog open data-testid="dlg"><Harness /></dialog>);
    await userEvent.click(screen.getByRole('combobox'));
    expect(popup().parentElement).toBe(screen.getByTestId('dlg'));
  });

  it('name verilirse gizli input yazılır', () => {
    const { container } = render(<Harness name="harf" />);
    expect(container.querySelector('input[type="hidden"][name="harf"]')).toHaveValue('a');
  });
});
