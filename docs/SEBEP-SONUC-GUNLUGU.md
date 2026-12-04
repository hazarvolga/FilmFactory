# FilmFactory Mimari Değişiklikler ve Sebep-Sonuç Günlüğü

Bu belge, FilmFactory uygulamasının kendi kaynak kodunda (`skills/sinema-studyo/`, `gui/backend/`, `gui/frontend/`, `mcp/`) yapılan her büyük iyileştirme dalgasını **Sebep -> Kök Neden -> Uygulanan Çözüm -> Doğrulanmış Sonuç** zinciriyle belgeler.
Yeni oturumlarda (Claude, Antigravity, Codex) bir değişikliğin *neden* yapıldığını ve *hangi kuralı/kapıyı* koruduğunu anlamak için birincil teknik referanstır. Her yeni dalgada güncellenir.

---

## Dalga 0: BriefView H3 Lisans Uyarısı Düzeltmesi (`98d92e6`, 29.11.2026)

* **Sebep (Görülen Sorun):** `meridian-tower-bim` gibi içinde hiç MiniMax H3 planı bulunmayan (`100% engine=kod`) filmlerde bile GUI Brief ekranı *"H3 lisansı"* eksik uyarısı ve **Yayın & Lisans** sekmesinde *"Onay gerekli"* rozeti gösteriyordu.
* **Kök Neden:** Backend kapıları (`film_uses_h3(shotlist)`) temiz olmasına rağmen `read_brief()` yanıtı `h3_gerekli` bayrağını dönmüyor, `BriefView.tsx` ise `!h3Accepted` koşulunu koşulsuz olarak uyarıya çeviriyordu.
* **Uygulanan Çözüm:**
  * `gui/backend/readers/brief.py` (`read_brief`): yanıt sözlüğüne `"h3_gerekli": film_uses_h3(shotlist)` eklendi.
  * `gui/frontend/src/components/BriefView.tsx`: `h3_gerekli === false` iken uyarı rozeti gizlendi, sekme rozeti **Açık** yapıldı ve *"Bu filmde H3 planı yok; lisans onayı gerekmez."* bilgi notu eklendi.
* **Doğrulanmış Sonuç:** `test_brief_h3_gerekli.py` (3/3), `BriefView.test.tsx` (3/3) ve canlı Headless Chrome CDP (`meridian-tower-bim`) doğrulandı (`0` konsol hatası).

---

## Dalga 1: Brutal GAP/BUG & 12-Layer Agent Architecture Audit Düzeltmeleri (`3d9efd9`, 29.11.2026)

Salt-okunur 3 eksenli denetimde (Ajan/Pilot 12 katman, Çekirdek Medya Boru Hattı, GUI/API/MCP) tespit edilen **42 kanıtlı bulgunun** (`11 Critical`, `17 High`, `14 Medium`) kod-öncelikli çözümü.

### 1A. Depolama Bütünlüğü, Güvenlik ve Süreç Yaşam Döngüsü (`gui/backend/`, `mcp/`)

| Sorun (Sebep) | Kök Neden | Uygulanan Çözüm | Doğrulanmış Sonuç |
| :--- | :--- | :--- | :--- |
| Eşzamanlı JSON/CSV kayıtlarında dosya bozulması/çökme | `atomic_write_text` aynı Uvicorn PID'li `.tmp.<pid>` kullanıyordu, `fcntl.flock` yoktu; `save_edit` ve `log_external_take` atomik değildi | `gui/backend/editors/_io.py`: dosya bazlı `fcntl.flock` (`<file>.lock`) + `NamedTemporaryFile` + `fsync` + `os.replace`; `save_edit` ve `log_external_take` buna bağlandı | Eşzamanlı yazım testleri ve 339 backend/MCP testi yeşil |
| Süreklilik formu kaydedilince `.glb` 3B modelleri siliniyordu | `_sunucu_alanlarini_koru` listesinde `"glb"` unutulmuştu; bayat React formu diski eziyordu | `"glb"` alanı `ORTAK_SUNUCU_ALANLARI`'na eklendi; `upload-glb` atomik yazıcıya bağlandı | `.glb` bağları form kayıtlarında korunuyor |
| Gece GPU kuyruğunda keyfi CLI argüman/yol enjeksiyonu | `POST /api/queue/items` yalnız `komut[0]` kontrol edip kalan argümanları `sinema.py kuyruk ekle`'ye ham iletiyordu | `routes/queue.py`: izinli alt komut (`cekim`, `bitir`, `kod`, `besteci`), flag allowlist, `slug` ve proje içi yol doğrulaması; yıkıcı flagler `400` ile reddediliyor | Güvenlik testleri (`test_audit_storage_security.py`) yeşil |
| Rotalarda path traversal ve flag enjeksiyonu | `save_edit`, `music`, `shoot`, `storyboard` kullanıcı girdilerini doğrulamadan CLI/glob'a geçiriyordu | `resolve_project_path`, `CUE_ID_RE`, `SHOT_ID_RE`, `PLAN_LIST_RE`, `SEED_LIST_RE` doğrulamaları eklendi | Geçersiz yol/flag girişleri `400`/`422` ile reddediliyor |
| Sunucu yeniden başlatmada yetim GPU/FFmpeg süreçleri ve TOCTOU GPU yarışı | `runner.py` child `proc` saklamıyor, shutdown hook yoktu; `GPUJobCoordinator.acquire` kilit almadan `await` yapıyordu | `start_new_session=True` + `SinemaRunner.shutdown()` + FastAPI `lifespan`; `guards.py` atomik kilit + `asyncio.to_thread(pgrep)`; `_jobs` bellek temizliği | Temiz kapanma ve TOCTOU koruması doğrulandı |
| Tarayıcı 6-bağlantı SSE kilitlenmesi | Her sekme ayrı telemetri SSE açıyor (her biri 2 sn'de 7 subprocess) ve `subscribeJobLogs` kapatılmıyordu | Backend'de paylaşımlı `_TelemetryHub`; frontend'de `useJobSubscription()` ile unmount/yeni stream temizliği | Tek telemetri döngüsü + `useJob.test.tsx` yeşil |
| MCP `hikaye_uret` dry-run takılması ve 17/22 araç kayması | `hikaye_uret` `yaz=True` göndermiyor, `sahneler` eksik, timeout `240s` (backend `1200s`); `/api/system/mcp` 17 araç listeliyordu | `filmfactory_mcp.py`: `sahneler`, `yaz=True`, `cue_uygula`, `1200s` timeout; `system.py` 22 araca ve dinamik `HOST:PORT`'a eşitlendi | `GET /api/system/mcp` canlıda 22 araç döndü |

### 1B. Ajan ve Otonom Pilot 12-Katman Kapı Düzeltmeleri (`skills/sinema-studyo/scripts/`)

| Sorun (Sebep) | Kök Neden | Uygulanan Çözüm | Doğrulanmış Sonuç |
| :--- | :--- | :--- | :--- |
| Pilot `baglanti` kapısı %100 ölü (fail-open) ve durum takibi bozuktu | `oto.py` 5 farklı noktada var olmayan JSON anahtarları (`sorunlar`, `kapilar`, `clips`/`file`, eski `en` şeması) okuyordu | `oto.py`: gerçek `_senaryo.baglanti()`, `onaylar.json`, `edit["klipler"]` ve `_tarif.varsayilan_niyet_karti` şemalarına eşitlendi | `test_audit_agent_fixes.py` (18/18) yeşil |
| 30B LLM, FLUX üretimine geçerken bellekten hiç boşaltılmıyordu | `oto.py` başında `runner_fn = calistir or _sinema_calistir` atandığı için sonraki `if runner_fn is None:` hep `False` kalıyordu | `runner_fn is None or runner_fn is _sinema_calistir` kontrolü; `gorsel.py` VLM çağrılarına `finally: _vlm_bosalt()` eklendi | Ölü bellek boşaltma kodu aktif edildi |
| Pilot kendi `RED` take, keyframe ve lisans kapılarını deliyordu | `cekim rc==5` yutuluyor, `RED` take'e sahte notla `SECILDI` veriliyor, denetlenmemiş keyframe'e `--bakis/anatomi/fizik=ok` basılıyor, `lisans rc==2` uyarıya düşüyordu | `rc==5` yutulması ve `RED` oto-seçimi kaldırıldı; sahte 3-eksen keyframe onayı kaldırıldı; `lisans rc==2` sert hata (`durum="hata"`, exit `2`) yapıldı; `BELLEK` kapısına `--kapi-atla` kapatıldı | Tüm kapılar fail-closed doğrulandı |
| `hikaye plan-taslagi` pilot dışında otomatik onay yazıyor; `niyet yaz` LLM kapalıyken sessizce sahte kart üretiyordu | `k_plan_taslagi` koşulsuz `_otomatik_niyet_onayla` çağırıyordu; `niyet.py` `YorumHatasi` yakalayıp `durum="tamam"` dönüyordu | `k_plan_taslagi` otomatik onayı kaldırıldı; `niyet yaz` varsayılan fail-closed (exit `3`), yedek kart yalnız `--yedek-taslak` ile `durum="taslak"`; `niyet duzelt --alan` `en_bayat: True` işaretler ve `en` onay özetine dahil | Kapı ihlali ve sessiz mutasyon kapatıldı |
| `"Yaratık yok"` metninden yaratık, `"polis"` kelimesinden otoyol üretiliyordu | `_sureklilik.py` olumsuzlama penceresi olmadan regex eşleştiriyor ve `_kapsa` ile zorla yaratık enjekte ediyordu | `eksik_yaratiklar` olumsuzlama penceresi eklendi, `_kapsa` zorunlu enjeksiyonu kaldırıldı; `aksiyon_mekan_uyumu_duzelt` araç+kovalamaca birlikte gerektiriyor; `TUR_KURAL["insan"]` dönem kıyafetiyle hizalandı | Yankı-7 tipi yanlış varlık/mekan bozulmaları testlerle kapatıldı |

### 1C. Çekirdek Medya, Renk, Zaman Çizelgesi ve Köprüler (`skills/sinema-studyo/scripts/`)

| Sorun (Sebep) | Kök Neden | Uygulanan Çözüm | Doğrulanmış Sonuç |
| :--- | :--- | :--- | :--- |
| Dissolve/fade geçişlerinden sonra ses/EDL/FCPXML kayıyordu | `rough_cmd()` `xfade` süresi kadar kısaltırken `_ortak.kesmeler()`, EDL ve FCPXML geçişleri yok sayıyordu | `_ortak.kesmeler()` geçiş bindirmesini (`gecis_sn`) hesaba katacak şekilde güncellendi; `--surum master` kare kısalmasında `--clamp-onayla` olmadan exit `2` ile duruyor | `test_audit_pipeline_fixes.py` (17/17) yeşil |
| Blender/Unity/Cloud ilk take'i `take-log.csv`'yi 8 sütuna kırpıyordu ve oto-`SECILDI` yazıyordu | Her köprü kendi 8 sütunlu başlığını yazıyordu | `_ortak.take_log_yaz()` 18 sütunlu atomik tek yazıcıya birleştirildi; varsayılan `karar=""`, `izlendi=""` | Tüm motorlar tek 18 sütunlu şemada birleşti |
| Blender 16-bit PNG ve `finish.py` 10-bit master'ları 8-bit'e düşüyor, BT.601->BT.709 renk kayıyordu | `_kareleri_paketle` ve `finish.py` `scale=...:out_color_matrix=bt709` olmadan 8-bit `libx264` basıyordu | Tüm Rec.709 yollarına `out_color_matrix=bt709` ve `--codec h264|hevc10|prores` eklendi; Blender `frames/` render öncesi temizleniyor ve `BLENDER_EEVEE_NEXT`/`BLENDER_EEVEE` dinamik tespit ediliyor | Renk matrisi ve 10-bit zincir korundu |
| Diyalog/VO sırasında müzik kısılmıyordu | `_ses_seviye.seviyele` yalnız `rol == "effects"` için ducking yapıyordu | `rol in ("effects", "dialogue")` (`DIYALOG_KISMA_DB=8.0`) eklendi | Diyalog ducking test edildi |
| `end_keyframe` çözünürlük kapısı ölüydü; `bulut_motor` H3 bölge kapısını ve ağ hatalarını atlıyordu | `kilit_keyframe_kontrol` `end_keyframe` türünü erken return ile atlıyordu; `bulut_motor` `h3_bolge_sorunu` çağırmıyordu | `end_keyframe` kapısı açıldı; `bulut_motor` H3 bölge kapısı, `fal_ai` T2V endpoint, 2xx bağlantı testi ve plan bazlı ağ hatası yakalama eklendi | `1388/1388` pytest, `132/132` smoke, `0` ruff |

---

## Dalga 2 (Backend 5. İyileştirme Sırası): Modülerlik, Ruff Hijyeni, Async Job ve Blender Ucu (29.11.2026)

* **Sebep (Görülen Sorun):**
  1. `readers.py` (`1.218` satır) ve `editors.py` (`1.009` satır) backend kodunun %25'inden fazlasını 2 monolitik dosyada topluyordu.
  2. `gui/backend` genelinde `80` adet `ruff` uyarısı (`8` adet sessiz `try-except-pass`, `6` adet `check=` belirtilmemiş `subprocess.run`) birikmişti.
  3. `POST /story/senaryo` (`1200s`) ve `cast/preview|revise` yalnız senkron HTTP isteğiyle çalışıyor, kopma/zaman aşımı riski taşıyordu.
  4. CLI'daki `sinema.py blender cekim` için GUI backend'de henüz API ucu yoktu.
* **Uygulanan Çözüm:**
  * **Modüler Paketler:** `gui/backend/readers/` (`_core.py`, `brief.py`, `storyboard.py`, `production.py`, `__init__.py`) ve `gui/backend/editors/` (`_io.py`, `brief.py`, `shots.py`, `dailies.py`, `__init__.py`) oluşturuldu; eski monolit dosyalar silindi, tüm eski import yolları `__init__.py` üzerinden `%100` geriye dönük korundu.
  * **Ruff Hijyeni (`80 -> 0`):** Tüm `S110`/`S112` sessiz yakalamalar dar istisna + `logger.debug` ile değiştirildi; tüm `subprocess.run` çağrılarına `check=False` eklendi.
  * **Geriye Dönük Uyumlu Async Job:** `story.py` (`sinopsis`, `sahneler`, `senaryo`) ve `cast.py` (`preview`, `revise`) uçlarına `async_job: bool = False` eklendi (`True` iken `runner.start_job(..., is_gpu=True)` + `stream_url`).
  * **Blender Çekim Ucu:** `gui/backend/routes/blender.py` (`GET .../blender/status`, `POST .../shoot/blender/dry-run`, `POST .../shoot/blender/start`) yazılıp `app.py`'ye bağlandı.
* **Doğrulanmış Sonuç:** `ruff check gui/backend` **0 hata**, `pytest gui/backend/tests mcp/tests` **339 / 339 geçti**, canlı `8742` üzerinde `/api/projects` (`200`) ve `/api/projects/meridian-tower-bim/blender/status` (`200`) doğrulandı.

---

## Dalga 3 (Tamamlandı & Doğrulandı): MLX-Serve 503 `out_of_memory` Kalıcı 3 Katmanlı Çözüm (29.11.2026)

* **Sebep (Canlı Olay - 29.11.2026 22:04):** `amat-v2` projesinde `deli_marangoz`, `captain_cabin`, `halic_su_gecesi` önizlemeleri 4 saniyede `HTTP 503 out_of_memory` ile düştü; oysa 48 GB M5 Max'te `37.44 GB` boş alan vardı.
* **Kök Neden (`~/.mlx-serve/logs/mlx-serve-11234.log`):** `MLX-Serve` `--max-resident-models 1` ile çalışıyordu. `POST /continuity/draft` (`gemma-4`, ~25 sn in-flight) `gpu_coordinator` kilidi almadan çalışırken, `POST /oto/step` (`FLUX.2-klein-4B`) aynı anda geldi. `gemma-4` meşgul olduğu için boşaltılamadı; `mlx_medya.py` ise `503` üzerinde sıfır bekleme/retry yapıp anında `sys.exit(1)` ile çıktı.
* **Uygulanan Kalıcı Çözüm (3 Katman):**
  1. **Katman 1 - CLI/Skill İstemci Dayanıklılığı (`skills/sinema-studyo/scripts/_mlx_istemci.py`):**
     * Süreçler arası `fcntl.flock` kilidi (`~/.filmfactory/mlx.lock`), `hata_siniflandir` (`gecici_mesgul` vs `oom_aday` vs `kalici`), `baska_modelleri_bosalt` ve `post_json`/`post_multipart` kademeli backoff + boşta model boşaltma eklendi.
     * `mlx_medya.py`, `_yorumcu.py`, `_sureklilik.py`, `oto.py` ve `gorsel.py` bu tek çekirdeğe bağlandı (sabit `BASE` ve dağınık unload döngüleri kaldırıldı).
     * `doctor.py` içine `mlx_yerlesik_kontrol` eklendi: `>= 47 GB` Mac'lerde `--max-resident-models 1` tespit edilirse `ONERILEN` uyarısı veriyor (`exit 0`).
  2. **Katman 2 - Backend Birleşik MLX/GPU Koordinasyonu (`gui/backend/guards.py`, `runner.py`, `routes/*.py`):**
     * `GPUJobCoordinator` içine `active_kind` (`"mlx"|"gpu"`), `waiters`, `asyncio.Condition` ve `lease(..., wait_timeout_s=...)` eklendi. Kısa `mlx` işi bitene kadar gelen istekler sıraya girip sorunsuz devam ediyor; uzun `gpu` işinde veya zaman aşımında net Türkçe `HTTP 409 Conflict` dönüyor.
     * `runner.run_capture` (`gpu_label`/`gpu_kind`/`wait_timeout_s`) ve `runner.start_job` (`pre_start` kilit içinde) birleştirildi; `14` korumasız MLX ucu (`brief/draft`, `continuity/draft`, `story/*`, `cast/translate`, `continuity/suggest`, `cast_realism/*`, `intent/*`, `subtitles`, `audio` TTS, `oto/start`, `oto/step`, `system/mlx/unload`) korumaya alındı; `_image_job_running()` yaması kaldırıldı.
  3. **Katman 3 - Frontend Canlı Meşgul & 409 UX (`gui/frontend/src/`):**
     * `TopBar.tsx` `gpu?.busy` iken her zaman görünür `AI meşgul` / `GPU meşgul` (+ `N sırada`) rozeti eklendi.
     * `AutopilotBar.tsx`, `ContinuitySuggest.tsx`, `useJob.ts` ve `api.ts`: `HTTP 409` yanıtları kırmızı çökme yerine kapatılabilir amber meşgul bildirimi (`banner-warn`) olarak gösteriliyor.
* **Doğrulanmış Sonuç:**
  * `pytest skills/sinema-studyo/tests`: **1072 / 1072 geçti** (`test_mlx_istemci.py` 11/11 dahil), `ruff` **0 hata**.
  * `pytest gui/backend/tests mcp/tests`: **345 / 345 geçti** (`test_mlx_coordination.py` 6/6 dahil), `ruff` **0 hata**.
  * `gui/frontend` (`vitest`, `tsc -b`, `vite build`): **42 / 42 geçti**, temiz üretim derlemesi.
  * **Restore Point (yerel git tag):** `restore/2026-11-29-audit-backend-mlx-kalici`.

---

## Dalga 4 (Tamamlandı & Ölçüldü): Blender Blockout -> AI Video Karşılaştırma Deneyi ve `ref_video`/`ref_image` Desteği (30.11.2026)

* **Sebep:** Blender'da üretilen düşük kaliteli (kutu/blockout) sahne ve kamera hareketlerini yerel MiniMax H3 ile fotogerçekçi videoya çevirme akışının gerçek performansını ve sınırlarını ölçmek.
* **Uygulanan Kod Değişikliği:** `skills/sinema-studyo/scripts/cekim_kuyrugu.py` içine `ref_video` (mp4 veya 24 fps PNG klasörü) ve `ref_image` plan alanları + 9 birim testi (`test_cekim_ref_girdi.py`) eklendi (referanssız planların hash'i değişmez).
* **Ölçülen 4'lü Deney (`Filmler/blockout-test`, 640×384, 56 kare, seed 42, M5 Max 48 GB):**
  1. **Blender Blockout (`eevee`):** `5 sn`.
  2. **`bt01_a` (H3 T2V, yalnız metin):** `64 sn`. Gerçekçi ama kamera açısı kontrolsüz.
  3. **`bt01_b` (Blender ilk+son kare -> `gorsel duzelt --bolge 0,0,640,384 --sert` FLUX boyama -> H3 FLF2V `--init-img` + `--end-img`):** **`128 sn (~2 dk)` — KESİN KAZANAN.** Sıfır kutu dokusu, tutarlı siyah kalyon, dolunay, fenerler, pürüzsüz kamera dönüşü. Kalıcı çalışma biçimi olarak `ogrenilenler.md §42`'ye işlendi.
  4. **`bt01_c` (H3 Ref2VA `--ref-video` + `-r`):** `1207 sn (~20 dk)`. H3 Ref2VA ControlNet/Depth değil görünüm kopyalama referansı olduğu için kahverengi kutuyu gerçek obje sanıp korudu; 56 kare 3B VAE encode ~16 dk sürdü.
* **Sonraki Adım:** Bölge kısıtsız (`Apache-2.0`) yerel video + gerçek derinlik/hareket takibi için **Wan 2.2 A14B (`Q4_K_M` + LightX2V 4-adım LoRA)** ve **Wan 2.2 VACE (`--control-video`)** indirilip M5 Max'te ölçülecek.

---

## Dalga 5 (Tamamlandı): Blender İlk+Son Kare Otomasyonu, Flat Storyboard Master-Detail UX ve Tek Plan Taslak Video Önizleme (30.11.2026)

* **Sebep:**
  1. Dalga 4'te kazanan Blender ilk+son kare -> FLUX boyama -> FLF2V akışının tek tıkla GUI ve CLI'dan çalışması gerekiyordu.
  2. `5 Çekim & Kuyruk` ve `3 Storyboard` ekranları dar 5 sütunlu uzun chip yığınları, yanda ekranı kapatan drawer ve 21 satırlık engellemeyen gramer uyarısı yüzünden kullanım sürtünmesi üretiyordu.
  3. İlk planı (`sc01_sh01`) 4 adımlık hızlı taslak video ile önizlemek isteyen yönetmen, tüm 15 planın keyframe ve pafta onayını beklemek zorunda kalıyordu.
* **Yapılanlar:**
  1. **Blender İlk+Son Kare Köprüsü:** `skills/sinema-studyo/scripts/blender_kopru.py` (`kareler` alt komutu) + `test_blender_kareler.py`, `gui/backend/routes/blender.py` (`POST /projects/{slug}/shots/{shot_id}/blender-keyframes`), `BlenderKeyframesButton.tsx`.
  2. **Tek Plan Taslak Video Önizleme (`onizleme: true`):** `gui/backend/routes/shoot.py` içinde yalnız `katman='taslak'` + tek plan (`sadece`) için `--kapi-atla "Yonetmen tek plan taslak onizleme"` izni (final `kilit`, `orta` ve toplu çekim kapıları aynen korunur).
  3. **Storyboard Flat Master-Detail & 3'lü Triptik Monitör:**
     * `ShotViewer.tsx`: 3 sütunlu monitör (`1 · İlk Kare | 2 · Video Ön İzleme | 3 · Son Kare (FLF2V)`) + `Taslak Video Önizle (4 adım)` butonu.
     * `StoryboardView.tsx` + `ShotDetail.tsx` + `ShotContinuityChips.tsx` + `styles.css`: 3'lü flat (`2px`) genel bakış gridi; plan seçilince sol tek sütun kaydırılabilir kart listesi + sağda sticky `Plan Ayrıntıları` Master-Detail çalışma alanı; kompakt bağlı süreklilik etiketleri (`+ Bağla` / `Düzenle ▾`).
     * `ApprovalPanel.tsx`: 21 satırlık engellemeyen uyarı duvarı kaldırılıp varsayılan kapalı kategorize flat özet rozetlerine (`Ses: 15 ▾`, `Stres Testi: 6 ▾`) ve tek şerit kompakt onay barına dönüştürüldü.
     * `CekimKuyrukView.tsx`: 4 KPI şeridi, `Yerel Çekim (MiniMax H3)` başlığı, canlı video/keyframe önizleme paneli ve açılır gelişmiş ayarlar.
* **Doğrulanmış Sonuç:** `ruff` 0 hata, `pytest` (33/33 hedef test), `vitest` (42/42), `tsc -b`, `vite build` temiz; `8742` canlı `dry-run` `onizleme: true` ile `gates_ok: true` doğrulandı.

---

## Dalga 6 (Tamamlandı): Blender Süreklilik `--ref` Koruması (§43), Fizik Kilidi (§44), `amat-v2` 15-Sekans Revizyonu ve Wan 2.2 Test 1 (30.11.2026)

* **Sebep:**
  1. `Blender İlk + Son Kare` onaylı karakter/nesne referanslarını FLUX'a göndermiyordu; tam sahne keyframe referansı verildiğinde ise FLUX 2. görselin arka planını kopyalıyordu (`sc01_sh03` -> `sc01_sh02` kopyası).
  2. `ShotCameraControls` `<datalist>` yüzünden seçenekleri gizliyordu; `BlenderKeyframesButton` sabit `seed=42` ile tekrar tıklamada aynı görseli/tarayıcı önbelleğini veriyordu; `ShotViewer` eski videoyu atlayıp 1 sn'de duruyordu.
  3. FLF2V ilk/son kare arasında arka plandaki sabit kuleleri yukarı yükseltiyordu.
  4. Yerel bölge kısıtsız (`Apache-2.0`) Wan 2.2 A14B + Wan 2.1 VACE indirilip M5 Max'te ilk ölçüm alındı.
* **Yapılanlar (`9fa1d95` → `9ae6229`):**
  1. **Blender `.blend` Otomatik Keşif & Süreklilik Koruması (§43):** `03_previz/blender/<shot_id>.blend` otomatik tanınır, `.blend` kamerası korunur; `gorsel.py duzelt --ref` ile yalnız `01_bible/referans/` karakter/nesne kartları gönderilir (`03_previz/keyframes/` ve `locations` plakaları otomatik dışlanır).
  2. **Gerçek Dünya Fiziği Kilidi (§44) & Fantastik Profili:** `cekim_kuyrugu.py` (`GERCEK_DUNYA_FIZIK_KILIDI`) + `blender_kopru.py` son kare mimari kilidi; `continuity.fizik_profili="fantastik"` veya `shot.fizik_kilidi=false` ile esnek kapatma.
  3. **GUI İyileştirmeleri:** `ShotCameraControls` 3 sütunlu flat `<select>`, `CastCard` 2 adımlı `Sil`, `ShotViewer` canlı yükleme şeridi + `zorla: true` + `?v=` önbellek kırıcı, `BlenderKeyframesButton` otomatik taze seed (`100..9999`) + yükleme şeridi.
  4. **Wan 2.2 Test 1 (`wan22_i2v_sh01.mp4`, 640×384, 49 kare, 4 adım):** Difüzyon yalnız **`125.6 sn (~2 dk)`** sürdü; untiled VAE `685 sn` yedi; `<high_noise_lora:...>` uygulanmadığı için `HighNoise` LoRA'sız 2 adımda çalışıp son karelerde gemiyi dağıttı.
* **Sıradaki Adım:** `--conv-direct on --flash-attn on --vae-tiling` ile **Test 2 (Wan 2.1 VACE `--control-video` derinlik pası)** ve/veya düzeltilmiş Wan 2.2 FLF2V ölçümü.




---

## Dalga 7 (Tamamlandı): `amat-v2` Look Bible & Blender Yeniden İnşaları, Kayıpsız `kutuphane/`, Lisans Değişikliği (`4e2f9f6`), Production Audit (`54/100`) ve v3 Yol Haritası (30.11.2026)

* **Sebep:**
  1. `amat-v2` için tutarlı görsel anayasa, H3-güçlü kamera haritası ve sorunlu Blender sahnelerinin (`sh03/sh04/sh05/sh13`) sağlamlaştırılması gerekiyordu.
  2. `cinema-make` bilgi kütüphanesinin kırpılmadan `sinema-studyo` içine alınması, depo lisansının ticari olmayan değerlendirme/test lisansına çekilmesi ve tüm sistemin acımasız bir üretim denetiminden geçirilmesi gerekiyordu.
* **Kök Neden (Audit Bulguları):**
  * Süreklilik-önce-senaryo (`oto.py:54` + `_senaryo.py:65`) yumurta/tavuk kilidi yeni mekânları mevcut tek mekâna sıkıştırıyordu; `02-film-dna.md` / `05-look-bible.md` ve `kutuphane/` çalışma zamanında 0 kez okunuyordu; `/api/health` koşulsuz `"ok"` ve sahte FFmpeg `"9.0.2"` dönüyordu; CI/`ruff` kapısı yoktu.
* **Yapılanlar:**
  1. **`amat-v2` & Blender:** DNA/Look Bible kilitlendi, 15-plan H3-güçlü kamera haritası çıkarıldı, Blender `sh03`, `sh04`, `sh05`, `sh13` sahneleri yeniden inşa edildi.
  2. **Kayıpsız Kütüphane & Lisans (`4e2f9f6`):** `skills/sinema-studyo/references/kutuphane/` (16 dosya, 3.919 satır) + `ogrenilenler.md §46` + `skills-sync.sh` tamamlandı; depo Non-Commercial Evaluation & Testing License (All Rights Reserved) lisansına geçirildi ve `origin/main`'e push edildi.
  3. **Production Audit & v3 Yol Haritası:** Sistem **54/100 (Riskli)** puanlandı (5 blocker, 8 high-value fix); 5 fazlı mimari yol haritası `docs/superpowers/plans/2026-11-30-sinema-studyo-v3-yol-haritasi.md` dosyasına yazıldı ve `HANDOFF.md` (`0000af`) güncellendi.
* **Doğrulanmış Sonuç:** Backend `318/318`, Frontend `42/42`, Skill + MCP `~1.111/1.111` test yeşil; yol haritası ve devir dokümanları güncel.
* **Sonraki Adım:** v3 yol haritasında **Faz 1 (P0)** (Look DNA `look_dna.json` + Observable Lighting Translator + `/api/health` gerçek kontrolü + CI/`ruff`) uygulaması, ardından **Faz 2** Two-Pass Senaryo -> Süreklilik omurgası.

---

## Faz A Renk Paketi, Bölüm 1 (Tamamlandı): Renk Katmanı Skill ve Arka Uç (04.12.2026)

* **Sebep:** Politika (AGENTS.md §3) "kaynak temiz, renk ayrı katmanda, varsayılan iç renkli master, DaVinci seçmeli" diyordu ama kodda grade.json yazıcısı, master bağlantısı ve teslim seçimi yoktu; belgeler hâlâ "renk yalnız DaVinci'de" diyordu.
* **Kök Neden:** `color.py grade` önizlemesi kurgu/master hattına bağlanmamıştı; `extra` ham ffmpeg metniydi; LUT yolu denetlenmiyordu.
* **Yapılanlar:** `_renk.py` (doğrulama, katman çözümü, güç gömülü LUT, Look DNA başlangıcı); `color.py baslangic|ayarla|teslim|davinci-paket`, `match --film/--plan/--yaz`, `scopes --film`; `kurgu_cikar.py --renk` (klip başına LUT, `_RENK`); pilot Durak 3 renk adımları; `/api/projects/{slug}/renk*` rotaları ve `master/conform` `renk` seçimi.
* **Doğrulanmış Sonuç:** Skill ve arka uç testleri yeşil (bilinen tek hata `test_onyuz_sozlesmesi`); gerçek GPU işi koşturulmadı, ffmpeg yalnız sentetik kliplerle.
* **Sonraki Adım:** Faz A bölüm 2: SPA Renk ekranı (`components/color-grade.tsx`, `color-scopes.tsx`), proxy kuralları ve conform penceresinde renk seçimi.

---

## Faz B Blender Paketi, Python Tarafı (04.12.2026)

* **Sebep:** Blender tarafında sahne QA, gün saati/atmosfer, hava efektleri ve kadro turntable'ı yoktu; EL4CTEO/blender-skills bunları sağlıyor ama `scene_mood` LOOK=0 ile çatışıyor (AgX, look, exposure, ENV_Grade) ve `--save` kaynağı ezebiliyor.
* **Kök Neden:** Upstream betikler kendi CLI sözleşmesiyle (`-- --arg`, `--save`) çalışır; FilmFactory'nin job.json + temiz kaynak + renk ayrı katman kurallarını bilmez.
* **Yapılanlar:** 8 betik + `_bpyx.py` birebir vendor (sha256, yasaklı desen ve import izin listesi testleri); `_blender_paket_kurallar.py` (izinli anahtar, LOOK=0 kilidi ve denetimi, zaman → renk önerisi); `_blender_paket.py` + `_blender_paket_hedef.py` (plan, yol sınırı, job.json sürüm 1, `.bak`, sürüm kapısı 5.2+, `@@JSON@@`); `_blender_paket_ic.py` (Blender içi dağıtıcı); `_blender_atmosfer_renk.py` (grade.json `scenes` önerisi yalnız boş otomatik katmanda); `sinema.py blender qa|atmosfer|hava|turntable`; `gui/backend/routes/blender_paket.py` (dört uç, turntable belirteçli).
* **Doğrulanmış Sonuç:** Skill ve arka uç testleri yeşil (bilinen iki `test_onyuz_sozlesmesi` maddesi dışında); gerçek Blender koşturulmadı, `test_blender_paket_gercek.py` yalnız `FF_BLENDER_TESTS=1` ile çalışır.
* **Sonraki Adım:** B8 SPA eylemleri (codex-gui-spa: `ShotBlenderTools`, `TurntableAction`, proxy kuralları), gerçek Blender duman testi, `skills-sync.sh`.

---

## Faz D Göz Denetimi, Python Tarafı (04.12.2026)

* **Sebep:** Pilot FLUX karesinde göz denetiminin sert kapısında duruyordu ve panelde hata gibi görünüyordu; kişi sayacı insansız iskele karesinde "beklenen 0, bulunan 1" dedi.
* **Kök Neden:** Görü modeli tek tamsayı döndürüyordu (kutu, güven, dışlama yok; istem olumlu sayıma itiyordu, `temperature: 0` hatayı her seed'de tekrarladı). Kapı metni (CLI ipucu ve `--kapi-atla` dahil) uyarılar listesine iki kez yazılıyordu; kart nedeni plan bazında bilmiyordu.
* **Yapılanlar:** `_referans.kisi_tespit` (yapılandırılmış liste, kesin/belirsiz); `gorsel denetle --json` `belirsiz` ve `kisiler`; `oto.kisi_durumu` ve `_kapili_kare` belirsiz durumu (tek seed), `keyframe_kisi` plan izi; `_kapi.KARE_DENETIM_IZLERI`; `_pilot_kare.py` (plan nedenleri, özet, kabul doğrulaması); `karar_verisi(keyframes)` `ozet` ve `planlar`; `_keyframe_uygula` `kabul`; `pilot._kare_karari_bekle` uyarı yazmıyor; GUI kare seçimi üç izi siliyor.
* **Kararlar:** Yeni karar türü ve yeni rota yok; sert kapı kalıyor (belirsiz kare de kontrol gerekli). Kabul yalnız yönetmen düğmesiyle; pilot ve ajan kabul yazmaz. Prompt kayması (iskele köşk çizildi) kapsam dışı, ders §52'de.
* **Doğrulanmış Sonuç:** Skill ve arka uç testleri yeşil (bilinen tek `test_onyuz_sozlesmesi` maddesi dışında); gerçek görü modeli ve GPU koşturulmadı.
* **Sonraki Adım:** D5 SPA karar kartı (codex-gui-spa), bağımsız inceleme, iki depoda main, `skills-sync.sh`.
