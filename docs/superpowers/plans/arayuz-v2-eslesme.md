# Arayüz v2: uç nokta ↔ ekran eşlemesi (2026-11-26)

Durum sütunu: **tarayıcı** = deneme kökünde (8743) tıklanarak denendi · **test** = `gui/backend/tests` ·
**kuru** = yalnız kuru çalıştırma/onay penceresi denendi, GPU işi başlatılmadı · **okuma** = yalnız kod okundu.

| Uç nokta | Ekran / düğme | Durum |
|---|---|---|
| GET /health, /system/telemetry(+stream) | Üst çubuk, Kurulum, Pano | tarayıcı |
| GET /system/doctor | Kurulum › Taramayı başlat | tarayıcı |
| POST /system/reveal | Film raylı paneli, Storyboard, Master › Finder'da göster | okuma |
| GET/POST /projects | Pano, Projeler › Yeni film | tarayıcı (liste), okuma (oluşturma; testte var) |
| GET /projects/{s}/state, POST durum/refresh | Film adım rayı › Yenile | tarayıcı |
| GET/PUT brief, continuity | Brief sekmesi | tarayıcı (okuma) |
| GET storyboard, PATCH shots/{id}/gate | Niyet & Storyboard › kart, 3 kapı rozeti, aday seçimi | tarayıcı, test |
| **POST keyframes/generate** | Storyboard kartı › Keyframe üret (yeni) | kuru |
| POST keyframes/regional-edit | Storyboard kartı › Bölgesel düzelt | okuma |
| POST storyboard/board, animatic | Storyboard › Pafta oluştur, Animatik derle | okuma |
| GET approvals, POST approvals/storyboard, tema | Onay panelleri | tarayıcı, test |
| **GET intent** | Storyboard kart etiketi, plan ayrıntı paneli (yeni) | tarayıcı, test |
| **POST shots/{id}/intent** | Plan paneli › Kartı yaz (Gemma) | tarayıcı (gerçek model), test (ret yolları) |
| **POST …/intent/correct** | Plan paneli › alan düzeltme, soru yanıtı | tarayıcı (alan), test |
| **POST …/intent/moment** | Plan paneli › Bu kare asıl an | tarayıcı, test |
| **POST/DELETE approvals/niyet** | Plan paneli › Niyeti onayla / Onayı geri al | tarayıcı, test |
| **POST …/end-keyframe/generate, PATCH …/end-keyframe** | Plan paneli › Bitiş karesi | kuru, test |
| GET music, waveform; POST generate, qc, select, merge | Müzik sekmesi | okuma |
| **POST cues/{id}/tempo, maket** | Müzik › Cue araçları (yeni) | tarayıcı |
| **POST cues/{id}/repaint** | Müzik › Cue araçları › Repaint (onay penceresi) (yeni) | okuma (fsq yok: 409) |
| GET audio; POST tts, measure, mix/render, mix/master | Ses & Miks sekmesi | okuma |
| **POST audio/treat** | Ses & Miks › Seslendirmeyi işle (yeni) | okuma (deneme filminde VO yok) |
| **PUT audio/mix-plan** | Ses & Miks › Miks planı kaydet (yeni) | tarayıcı |
| POST shoot/dry-run, start, stop | Çekim sekmesi | okuma |
| GET dailies, PATCH vote | Dailies sekmesi, an işaretleyici | tarayıcı (okuma) |
| GET queue; POST items, DELETE items/{id}, stop | Çekim › kuyruk | okuma |
| **POST queue/start** | Çekim › Kuyruğu başlat (kuru + onay) (yeni) | kuru |
| **POST queue/clean** | Çekim › Bitenleri temizle (yeni) | tarayıcı |
| GET edit; POST edit/rough, kinetic | Kurgu sekmesi | okuma |
| GET master; POST upscale, qc; license/report | 4K Master, Lisans sekmeleri | okuma |
| **POST master/conform, export** | 4K Master › Conform ve teslim (onay penceresi) (yeni) | okuma |
| GET /jobs, /jobs/{id}/stream | Üst çubuk › işler penceresi, her iş günlüğü | tarayıcı |

Kalın satırlar bu çalışmada bağlandı (önceden düğmesi yoktu ya da rota yoktu).
