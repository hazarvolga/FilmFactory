import { createContext } from 'react';

/**
 * Akış sayfasının yan sütunu (Look: "Yönetmen kararı") için portal hedefi. Gömülü araç bir bölümünü (Brief'ten öneri)
 * oraya taşıyabilir; hedef yoksa (null) bölüm kendi yerinde çizilir.
 */
export const YanPanelHedefi = createContext<HTMLElement | null>(null);
