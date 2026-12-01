/** Çekmece içi bildirim: uygulama bildirimi modal üst katmanın altında kalır, çekmece kendi satırında da gösterir. */
/** `null`: çekmecenin ileti satırını temizler (Vazgeç ya da yeni bir eylem başlarken); uygulama bildirimi gitmez. */
export type CekmeceBildir = (mesaj: string | null, tur?: 'hata') => void;
