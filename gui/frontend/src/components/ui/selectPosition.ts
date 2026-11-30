/** Select acilir listesinin konum hesabi (saf fonksiyon; DOM'a dokunmaz). */

export const SELECT_GAP = 4;
export const SELECT_MARGIN = 8;
export const SELECT_FLIP_THRESHOLD = 160;

export type SelectPlacement = 'bottom' | 'top';

export interface SelectRect {
  top: number;
  bottom: number;
  left: number;
  width: number;
}

export interface SelectLayout {
  placement: SelectPlacement;
  /** Yalnizca bottom yerlesiminde dolu: fixed top. */
  top?: number;
  /** Yalnizca top yerlesiminde dolu: fixed bottom. */
  bottom?: number;
  left: number;
  minWidth: number;
  maxHeight: number;
}

export interface SelectLayoutInput {
  rect: SelectRect;
  viewportWidth: number;
  viewportHeight: number;
  /** Listenin dogal (kaydirilmamis) icerik yuksekligi. */
  contentHeight: number;
  /** Listenin olculen genisligi (yatay tasma icin). */
  popupWidth: number;
}

/**
 * Varsayilan YONU ASAGI. Yalnizca alttaki bosluk min(icerik, 160px)'ten kucukse
 * VE ustteki bosluk daha buyukse yukari acilir. max-height secilen taraftaki bosluktur.
 */
export function computeSelectLayout(input: SelectLayoutInput): SelectLayout {
  const { rect, viewportWidth, viewportHeight, contentHeight, popupWidth } = input;
  const spaceBelow = Math.max(0, viewportHeight - rect.bottom - SELECT_GAP - SELECT_MARGIN);
  const spaceAbove = Math.max(0, rect.top - SELECT_GAP - SELECT_MARGIN);
  const need = Math.min(contentHeight, SELECT_FLIP_THRESHOLD);
  const flip = spaceBelow < need && spaceAbove > spaceBelow;

  const maxLeft = Math.max(SELECT_MARGIN, viewportWidth - popupWidth - SELECT_MARGIN);
  const left = Math.min(Math.max(SELECT_MARGIN, rect.left), maxLeft);
  const base = { left, minWidth: rect.width };

  if (flip) {
    return {
      ...base,
      placement: 'top',
      bottom: viewportHeight - rect.top + SELECT_GAP,
      maxHeight: spaceAbove,
    };
  }
  return {
    ...base,
    placement: 'bottom',
    top: rect.bottom + SELECT_GAP,
    maxHeight: spaceBelow,
  };
}
