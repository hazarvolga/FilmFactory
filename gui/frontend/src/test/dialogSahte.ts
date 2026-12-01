import { fireEvent } from '@testing-library/react';
import { vi } from 'vitest';

/**
 * jsdom'da `showModal`/`close` yok: tarayıcı davranışının sınanan kısmı taklit edilir (open özniteliği,
 * `close` olayı). `esc(d)` tarayıcının Esc'ini taklit eder: iptal edilebilir `cancel`, önlenmezse kapatır.
 */
export function dialogSahtesiKur() {
  const showModal = vi.fn(function (this: HTMLDialogElement) { this.setAttribute('open', ''); });
  const close = vi.fn(function (this: HTMLDialogElement) {
    if (!this.hasAttribute('open')) return;
    this.removeAttribute('open');
    this.dispatchEvent(new Event('close'));
  });
  Object.defineProperty(HTMLDialogElement.prototype, 'showModal', { value: showModal, configurable: true, writable: true });
  Object.defineProperty(HTMLDialogElement.prototype, 'close', { value: close, configurable: true, writable: true });
  return { showModal, close };
}

export function esc(d: HTMLElement) {
  const ev = new Event('cancel', { cancelable: true });
  fireEvent(d, ev);
  if (!ev.defaultPrevented) (d as HTMLDialogElement).close();
}
