# Kabul Tablosu: Tasarım Dili, Tüm Uygulama

Plan: `docs/superpowers/plans/2026-12-01-tasarim-dili-tum-uygulama.md` (Görev 7)
Tur: 01.12.2026, denetleyici (Claude), önizleme `http://localhost:5173`, ayrı arka plan sekmesi, salt okunur. Tema: Yeni (`tema-yeni` sınıfı `.app-shell` üzerinde doğrulandı).

| Sayfa | Genişlik | Yatay taşma | Konsol hatası | Tema sınıfı | Sonuç |
|---|---|---|---|---|---|
| Pano (`#/`) | masaüstü | yok | yok | var | Geçti |
| Pano | 640 px | yok | yok | var | Geçti |
| Projeler (`#/projeler`) | masaüstü | yok | yok | var | Geçti |
| Projeler | 640 px | yok | yok | var | Geçti |
| Kurulum (`#/kurulum`) | masaüstü | yok | yok | var | Geçti |
| Kurulum | 640 px | yok | yok | var | Geçti |
| Tek sayfa akış (`#/film/amat/akis2`) | masaüstü | 30 px gizli kayma | yok | var | Bulgu (üretim kabul tablosu B1) |

## Köşe denetimi

Yeni temada yuvarlak köşeli kalan görünür öğeler arandı (`data-yuvarlak` ile işaretlenenler hariç).

| Öğe | Yarıçap | Değerlendirme |
|---|---|---|
| Durum noktaları (`.dot`, `.tab-dot`) | %50 | Bilinçli: nokta |
| RAM göstergesi (`.ram-meter`, `.ram-meter-fill`) | 999 px | Küçük, ertelendi |
| Pilot ilerleme çubuğu (`.oto-progress-track`, `.oto-progress-fill`) | 999 px | Küçük, ertelendi |

Başka yuvarlak köşeli öğe bulunmadı.

## Sınanmayanlar

- Eski tema (`tema=eski`) bu turda yeniden gezilmedi; önceki görev incelemelerinde eski DOM ve `styles.css` değişmediği doğrulanmıştı.
- Canlı 8742 sunucusu: hâlâ eski `dist`'i sunuyor.
