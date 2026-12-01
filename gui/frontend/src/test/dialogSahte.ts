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

/** Tarayıcı sırası: önce `keydown` (Escape), sonra (closedby desteklenmiyorsa) iptal edilebilir `cancel`. */
export function esc(d: HTMLElement) {
  fireEvent.keyDown(d, { key: 'Escape' });
  if (!d.isConnected) return;
  const ev = new Event('cancel', { cancelable: true });
  fireEvent(d, ev);
  if (!ev.defaultPrevented) (d as HTMLDialogElement).close();
}

/** Chrome'un kullanıcı etkinliği olmadan gelen ikinci Esc'i: iptal edilemez `cancel`, ardından kapanış. */
export function iptalEdilemezEsc(d: HTMLElement) {
  fireEvent(d, new Event('cancel', { cancelable: false }));
  (d as HTMLDialogElement).close();
}
