# Sinema Stüdyo v3 Mimari Yol Haritası (Production Audit + Tam Kütüphane Entegrasyonu)

**Tarih:** 2026-11-30  
**Kapsam:** `/Users/hazarvolgaekiz/dev/shared/FilmFactory` (`skills/sinema-studyo/`, `gui/backend/`, `gui/frontend/`, `mcp/`)  
**Referans Temel:** `HEAD = 4e2f9f6`, Kayıpsız `skills/sinema-studyo/references/kutuphane/` (16 dosya, 3.919 satır)  
**Denetim Tabanı:** `@prod-auditor` Production Audit Raporu (**54/100, Riskli**)

---

## 0. Production Audit Özeti (Acımasız Gerçeklik Tablosu)

**Genel Skor:** **54/100 (Riskli / Risky)**

Lokal güvenlik sınırları (`app.py` loopback Host/Origin filtresi, `guards.py` path sandbox ve tek-GPU `gpu.lock` + 48 GB RAM kapısı, `editors/_io.py` `flock` + atomik yazım) ve birim test tabanı (Backend `pytest` **318/318**, Frontend `vitest` **42/42**, Skill + MCP `pytest` **~1.111/1.111**) sağlamdır. Buna karşın sistem, aşağıdaki 5 üretim engelleyicisi (Blocker) ve 8 yüksek değerli yapısal eksiklik çözülmeden otonom ve sinema standardında film üretimine hazır değildir.

### 0.1. Blockers (Üretim Öncesi Mutlaka Çözülecek 5 Engel)

| # | Blocker | Kod Kanıtı | Üretim Etkisi | Hedef Faz |
|---|---|---|---|---|
| **B1** | **Süreklilik-Önce-Senaryo Yumurta/Tavuk Hatası** | `oto.py:54`, `_senaryo.py:65`, `_sureklilik.py` | Süreklilik senaryodan önce koşuyor; `_senaryo.py` `mekan` alanını `continuity.json` kimliklerinin katı `enum` listesine kilitliyor. Senaryoda doğan yeni mekânlar (örn. açık deniz) mevcut tek mekâna (örn. Haliç limanı) zorla sıkıştırılıyor. | **Faz 2** |
| **B2** | **Ölü Look DNA & Look Bible** | `film_baslat.py:50,53`; `cekim_kuyrugu.py`, `blender_kopru.py`, `gorsel.py`, `mlx_medya.py`, `oto.py` | `02-film-dna.md` ve `05-look-bible.md` proje açılışında üretiliyor ancak hiçbir çekim, görsel veya Blender scripti tarafından okunmuyor (0 runtime okuma). Yönetmenin renk/ışık/lens anayasası promptlara hiç akmıyor. | **Faz 1** |
| **B3** | **Sığ 1 Cümlelik Sahne Üretimi & Bağlanmamış Kütüphane** | `_senaryo.py:19`, `references/kutuphane/` (16 dosya) | Sahne listesi hâlâ "tek cümlelik özet" ile üretiliyor. Kütüphanedeki 13 alan kitabı (kamera, ışık, kurgu, ACES, mizansen, yönetmen stilleri) çalışma zamanında 0 kez okunuyor (yalnızca `_gramer.py:16` yorumunda anılıyor). | **Faz 1 & Faz 2** |
| **B4** | **Yanıltıcı Sağlık Kontrolü (`GET /api/health`)** | `gui/backend/routes/system.py:234-252` | `doctor --json` çıkış kodunu kontrol etmeden koşulsuz `"status": "ok"` dönüyor; FFmpeg hatasında sahte `"9.0.2"` sürümü basıyor. MCP (`filmfactory_saglik`) ve GUI bozuk ortamı sağlıklı sanıyor. | **Faz 1 (P0)** |
| **B5** | **CI & Lint Kapısı Yokluğu** | `.github/workflows/` yok, `which ruff` yok | 1.470+ test yalnızca yerel manuel koşuma bağlı; şema kırılmaları ve lint regresyonları merge anında yakalanmıyor. | **Faz 1 (P0)** |

### 0.2. High-Value Fixes (Skoru 75+ Bandına Taşıyacak 8 Katman)

1. **Asset State Yaşam Döngüsü:** `cekim_kuyrugu.py:361-368` pasif okumadan çıkarılıp sahne sırasına göre hasar/kıyafet/hava durumu üreten state-machine'e çevrilecek (**Faz 2**).
2. **GEO SPATIAL LAYOUT:** `_senaryo.py` ve `blender_kopru.py` içine koordinat, 180° aksı ve nesne/kamera yerleşim haritası (`spatial_layout`) eklenecek (**Faz 2 & Faz 3**).
3. **Script Lining & Coverage Map:** `_gramer.py:66` temel 2+ karakter uyarısının ötesine geçip beat/diyalog satırlarını planlara eşleyen matris kurulacak (**Faz 2**).
4. **Observable Lighting Translator:** Ham `shot.lighting` metni yerine yön, kontrast, renk sıcaklığı ve gölge sertliğini gözlemlenebilir İngilizce prompt diline çeviren modül eklenecek (**Faz 1**).
5. **3-Try Minimal-Diff + 6 Recovery Shot:** `cekim_kuyrugu.py` ve `oto.py` içinde başarısız çekimde tek parametre değiştiren 3 denemeli kurtarma döngüsü kurulacak (**Faz 4**).
6. **Rough-Cut -> Pickup Geri Besleme Döngüsü:** Kaba kurgu sonrası eksik/zayıf planları işaretleyip hedefli ek çekime döndüren kapalı döngü eklenecek (**Faz 4**).
7. **Streaming Upload & Lokal Bearer Token:** `shoot.py:486` ve `take_split.py:96` içindeki 250 MB `await request.body()` RAM patlaması diske chunked streaming ile çözülecek; loopback API'ye oturum bazlı bearer token eklenecek (**Faz 4**).
8. **Depo Hijyeni & Rollback Belgesi:** İzlenmeyen `docs/superpowers/*.png` ve kökteki 7.1 MB `amat-kalyon.blend` / `minimax-h3-prompt-builder.zip` temizlenecek; şema değişiklikleri için geri alma (rollback) prosedürü standartlaştırılacak (**Faz 1 & Faz 2**).

### 0.3. Doğrulanmış vs Eksik Kanıtlar
- **Doğrulananlar:** Git durumu (`main...origin/main`, `4e2f9f6`), backend pytest (`318/318`), frontend vitest (`42/42`), skill+MCP pytest (`~1.111/1.111`, exit 0), runtime güvenlik/route/pipeline kod incelemesi.
- **Eksik Kanıtlar (v3 Kapanış Koşulu):** Canlı GPU (MiniMax H3 / FLUX / Blender Eevee-Cycles) + canlı `MLX-Serve` üzerinde uçtan uca tek-film regresyon koşusu; `gui/frontend` `npm run build` + Playwright E2E; bulut sağlayıcıları (`bulut_motor.py`) canlı hata/kota testleri.

---

## Faz 1: Look DNA Kilidi, Observable Lighting Translator ve P0 Sistem Sağlığı

**Amaç:** Yönetmenin görsel anayasasını (film DNA, yönetmen dili, DP/lens, kurgu ritmi, ışık dili) ölü Markdown dosyalarından çıkarıp her çekim/görsel/Blender motoruna deterministik olarak enjekte etmek; aynı anda B4 ve B5 P0 engellerini kapatmak.  
**Kütüphane Dayanağı:** `kutuphane/09-aydinlatma-isik-tasarimi.md` (§4 Gözlemlenebilir Işık Çevirisi), `kutuphane/11-yonetmen-stilleri-ve-gorsel-diller.md` (§3 Yönetmen Karşılaştırma Matrisi, isim yerine nitelik kuralı), `kutuphane/12-capp-ve-film-sablonlari.md` (§6 Film DNA).

### 1.1. Hedef Dosyalar
- **Yeni:** `skills/sinema-studyo/scripts/_look_dna.py` (Look DNA okuma, doğrulama, yönetmen/DP/kurgu/ışık kilidi, prompt bloğu derleyici)
- **Yeni:** `skills/sinema-studyo/scripts/_isik_cevirici.py` (Observable Lighting Translator: oran/Kelvin/ekipman adı yasaklı gözlemlenebilir İngilizce çevirici)
- **Yeni:** `.github/workflows/ci.yml` (Python pytest + `ruff` + Node `vitest` + `tsc -b` + `vite build`)
- **Güncellenecek:**
  - `skills/sinema-studyo/scripts/film_baslat.py` (`01_bible/look_dna.json` oluşturma + `02-film-dna.md` / `05-look-bible.md` senkronu)
  - `skills/sinema-studyo/scripts/cekim_kuyrugu.py` (Look DNA + Observable Lighting bloklarının H3 promptuna enjeksiyonu)
  - `skills/sinema-studyo/scripts/gorsel.py` ve `skills/sinema-studyo/scripts/mlx_medya.py` (FLUX keyframe ve referans üretimine Look DNA + ışık kilidi enjeksiyonu)
  - `skills/sinema-studyo/scripts/blender_kopru.py` (Look DNA lens/FOV/ışık yönü aktarımı, `LOOK=0` temiz render kuralı korunarak)
  - `skills/sinema-studyo/scripts/oto.py` (Look DNA doğrulama kapısı)
  - `gui/backend/routes/system.py` (`GET /api/health` gerçek `doctor --json` çıkış kodu + gerçek FFmpeg kontrolü; sahte `"9.0.2"` ve koşulsuz `"ok"` kaldırılır)
  - `gui/backend/routes/brief.py` ve `gui/frontend/src/views/BriefView.tsx` (Look DNA kartı ve yönetmen/DP/ışık kilit editörü)

### 1.2. Veri Şeması Değişiklikleri (`01_bible/look_dna.json`)
```json
{
  "schema_version": "1.0",
  "kilitli": true,
  "yonetmen_dili": {
    "referans_etiket": "gozlenebilir_nitelik_bazli",
    "isim_yasagi_dogrulandi": true,
    "kamera_mizaci": "controlled slow dolly and locked architectural frames, no whip pan",
    "kurgu_ritmi": "deliberate holds with sharp impact cuts",
    "alan_derinligi": "deep focus foreground-to-background clarity"
  },
  "dp_lens_kilidi": {
    "odak_araligi_mm": [28, 35, 50, 85],
    "en_boy_orani": "2.39:1",
    "kamera_hareket_siniri": "single axis move per shot",
    "renk_notrlugu": "neutral filmic tones, no baked LUT (LOOK=0)"
  },
  "isik_profili": {
    "ana_yon": "side_45",
    "kontrast_duzeyi": "yuksek_dramatik",
    "sicaklik_tanim": "soguk_ay_isigi_ve_sicak_fener",
    "golge_sertligi": "keskin_belirgin",
    "pratik_kaynaklar": ["oil lanterns", "hearth fire"]
  },
  "yasakli_terimler": ["arri", "kessler", "aputure", "8:1", "5600k", "neon glow"]
}
```
- **Observable Lighting Translator Kuralları (`_isik_cevirici.py`):**
  - Girdi: `isik_profili` + `shot.lighting` + `time_of_day`.
  - Yasak filtresi: `1:1..16:1` sayısal kontrast oranları, Kelvin sayıları (`3200K`, `5600K`) ve set ekipmanı adları (`HMI`, `ARRI`, `softbox`, `diffuser`, `bounce board`) tespit edilip gözlemlenebilir fiziksel ışık tarifine çevrilir (örn. `8:1` -> `"deep shadowed unlit side with crisp key falloff across the face"`, `3200K` -> `"warm amber practical lantern glow"`).
  - Yönetmen adı filtresi (`kutuphane/11` §3): promptta yönetmen özel adı geçiyorsa uyarı verir ve `yonetmen_dili` gözlenebilir niteliklerini kullanır.

### 1.3. GUI / CLI Dokunma Noktaları
- **CLI:** `sinema.py dna goster <film> [--json]`, `sinema.py dna kilitle <film> --not "..."`, `sinema.py dna isik-test <film> --shot <id>`.
- **GUI:** `BriefView` içinde "Look DNA & Işık Kilidi" açılır paneli (Yönetmen Dili, DP/Lens, Işık Profili, canlı İngilizce gözlemlenebilir prompt önizlemesi). `TopBar` sağlık rozeti gerçek `/api/health` (`ok | degraded | error`) durumunu gösterir.

### 1.4. TDD Doğrulama Testleri
- `skills/sinema-studyo/tests/test_look_dna.py`: şema doğrulama, `02-film-dna.md` <-> `look_dna.json` senkronu, yönetmen adı yasağı testi, `cekim_kuyrugu.py` / `gorsel.py` prompt enjeksiyonu deterministik hash testi.
- `skills/sinema-studyo/tests/test_isik_cevirici.py`: oran (`4:1`, `8:1`), Kelvin (`3200K`, `5600K`) ve ekipman adı (`HMI`, `softbox`) temizleme ve gözlemlenebilir İngilizce çıktı doğrulaması.
- `gui/backend/tests/test_health_real.py`: `doctor --json` rc!=0 veya FFmpeg yokken `/api/health` kesinlikle `"ok"` veya sahte `"9.0.2"` dönmemeli (`degraded`/`error` + HTTP 503/200 şeması).

---

## Faz 2: İki Geçişli Senaryo -> Süreklilik Omurga Düzeltmesi, Asset State, GEO SPATIAL LAYOUT ve Script Lining

**Amaç:** Projenin en kritik mimari hatasını (B1 yumurta/tavuk kilidi) kalıcı olarak çözmek; senaryo üretimini 1 cümlelik özetten çıkarıp mizansen, değer değişimi, blocking ve Chion ses katmanlarıyla donatmak; ardından dinamik süreklilik envanteri, Asset State, GEO SPATIAL LAYOUT ve Script Lining / Coverage Map ile birbirine bağlamak.  
**Kütüphane Dayanağı:** `kutuphane/06-senaryo-storyboard-mizansen.md` (§5 Floor Plan, §10 Script Lining ve Coverage Map), `kutuphane/04-film-ses-tasarimi.md` (Michel Chion kavramları), `kutuphane/07-ai-video-uretimi-prompt-sistemi.md` (§11 Asset State & `GEO SPATIAL LAYOUT`).

### 2.1. İki Geçişli (Two-Pass) Omurga Akışı
```
[00_brief/anlatim.md + 02_senaryo/sinopsis.md + 01_bible/look_dna.json]
        |
        v
[GECIS 1: _senaryo.py (Serbest Yapisal Senaryo)]
  - Katı mekan/nesne/karakter enum kilidi YOK
  - Her sahnede: deger_degisimi, mizansen, blocking, chion_ses, serbest_varlik_beyani
        |
        v
[ARA KAPI: _sureklilik.py (Dinamik Envanter + Diff + Tek Tik Terfi)]
  - Serbest beyanlar mevcut continuity.json ile karsilastirilir
  - Yeni mekan/karakter/nesne/saat -> `yeni_oneriler` diff listesi
  - Yonetmen tek tikla onaylar (promote) -> continuity.json guncellenir
  - Asset State (sahne bazli durum gecisleri) + GEO SPATIAL LAYOUT uretilir
        |
        v
[GECIS 2: _senaryo.py (Kimlik Kilitleme) + _lining.py (Script Lining & Coverage Map)]
  - Tum sahneler kesin continuity.json kimliklerine kilitlenir (`hikaye baglanti` 0 eksik)
  - Her beat ve diyalog satiri planlara eslenir (Coverage Map)
```

### 2.2. Hedef Dosyalar
- **Yeni:** `skills/sinema-studyo/scripts/_lining.py` (Script Lining & Coverage Map üreticisi ve doğrulayıcısı)
- **Yeni:** `skills/sinema-studyo/scripts/_asset_state.py` (Sahne sırasına göre karakter/nesne/mekan durum geçiş motoru)
- **Güncellenecek:**
  - `skills/sinema-studyo/scripts/_senaryo.py` (Geçiş 1 serbest şema + Geçiş 2 kimlik kilitleme; `deger_degisimi`, `mizansen`, `blocking`, `chion_ses`, `serbest_mekan`, `dramaturji_ek` alanları; "tek cümlelik özet" yerine yapısal sahne kartı)
  - `skills/sinema-studyo/scripts/_sureklilik.py` (Senaryo-sonrası envanter çıkarıcı, tek tık `yeni_oneriler` terfi fonksiyonu `onerileri_terfi_et()`, `spatial_layout` ve `asset_states` şemaları)
  - `skills/sinema-studyo/scripts/hikaye.py` (`oneri-terfi`, `lining`, `senaryo --gecis 1|2` alt komutları)
  - `skills/sinema-studyo/scripts/oto.py` (`_baglanti_yurut` ve adım sırası: `sinopsis -> senaryo(gecis=1) -> sureklilik(diff/terfi) -> senaryo(gecis=2) -> lining`)
  - `skills/sinema-studyo/scripts/cekim_kuyrugu.py`, `gorsel.py`, `blender_kopru.py` (`_asset_state.py` aktif durum çözümü + `spatial_layout` enjeksiyonu)
  - `gui/backend/routes/story.py` (`POST .../story/promote-suggestions`, `GET .../story/coverage-map`)
  - `gui/frontend/src/views/StoryView.tsx` ve `ContinuityView.tsx` (Tek tık `Yeni Önerileri Sürekliliğe Aktar` paneli, Asset State zaman çizelgesi, Coverage Map tablosu)

### 2.3. Veri Şeması Değişiklikleri
- **`02_senaryo/senaryo.json` (`schema_version: "2.0"`):**
  - Her sahne nesnesine eklenen alanlar (eski sahnelerle geriye dönük uyumlu, varsayılan boş):
    - `deger_degisimi`: `{"giris": "guvenli_liman", "cikis": "kacinilmaz_tehdit", "kutuplasma": "+ -> -"}`
    - `mizansen`: `{"alan_derinligi": "...", "isik_kontrasti": "...", "kompozisyon_notu": "..."}`
    - `blocking`: `{"ozne_hareketi": "...", "kamera_iliskisi": "...", "eksen_180": "sol_dan_saga"}`
    - `chion_ses`: `{"diegetik": "...", "non_diegetik": "...", "akuzmatik": "...", "synchresis_ani": "...", "eklenen_deger": "..."}`
    - `serbest_beyan`: `{"mekan": "...", "saat": "...", "karakterler": [], "nesneler": []}` (Geçiş 1 çıktısı; Geçiş 2 sonrası `kimlik_kilitli: true` olur)
    - `dramaturji_ek`: `{}` (Faz 5 derin senaryo araştırması için ayrılmış sürümlü yuva)
- **`continuity.json` (`schema_version: "2.0"`):**
  - `asset_states`: `{"<asset_id>": [{"sahne_no": 1, "durum": "temiz_kuru", "tarif_en": "..."}, {"sahne_no": 8, "durum": "yanik_islak", "tarif_en": "..."}]}`
  - `spatial_layouts`: `{"<location_id>": {"en_m": 20.0, "boy_m": 40.0, "eksen_180_deg": 0, "ogeler": [{"id": "pruva", "x": 0, "y": 15, "z": 0, "yon_deg": 180}], "kamera_noktalari": [{"id": "cam_A", "x": -6, "y": 8, "z": 1.6, "hedef": "pruva"}]}}`
- **`03_previz/coverage_map.json`:**
  - `{"sahneler": [{"sahne_id": "sc01", "beatler": [{"beat_id": "b1", "tur": "aksiyon|diyalog", "planlar": ["sc01_sh01", "sc01_sh02"], "ortulu": true}], "eksik_beat_sayisi": 0}]}`
- **Şema Geri Alma (Rollback) Sözleşmesi:** Her şema yazımı öncesinde `*.v1.bak` yedeği alınır; `sinema.py hikaye geri-al <film> --hedef senaryo|continuity` komutu son yedeği atomik `flock` ile geri yükler.

### 2.4. GUI / CLI Dokunma Noktaları
- **CLI:**
  - `sinema.py hikaye senaryo <film> --gecis 1` (serbest yapısal çıkarım)
  - `sinema.py hikaye oneri-terfi <film> [--tumu | --id <ad>] [--yaz]` (tek tık `yeni_oneriler` -> `continuity.json`)
  - `sinema.py hikaye senaryo <film> --gecis 2` (kimlik kilidi)
  - `sinema.py hikaye lining <film> [--yaz] [--json]` (Script Lining & Coverage Map)
- **GUI:** `StoryView` içinde "Geçiş 1 (Serbest)" / "Önerileri Onayla & Kilitle (Geçiş 2)" adım çubuğu; her sahne kartında Değer Değişimi + Chion Ses + Blocking rozetleri; `Coverage Map` ısı haritası (örtüsüz beat'ler kırmızı vurgulu).

### 2.5. TDD Doğrulama Testleri
- `skills/sinema-studyo/tests/test_iki_gecis_senaryo.py`: Boş veya tek mekânlı `continuity.json` ile Geçiş 1 çalıştırıldığında yeni mekânın eski mekâna zorla sıkıştırılmadığını, `serbest_beyan` olarak çıktığını, terfi sonrası Geçiş 2'de 0 eksikle kilitlendiğini doğrular.
- `skills/sinema-studyo/tests/test_asset_state.py`: Sahne 1 -> Sahne 8 arası durum mirası ve `cekim_kuyrugu.py` / `gorsel.py` promptuna doğru durumun enjekte edildiğini doğrular.
- `skills/sinema-studyo/tests/test_script_lining.py`: Örtüsüz diyalog/beat satırlarını yakalayan ve `coverage_map.json` üreten testler.
- `gui/backend/tests/test_story_promote.py`: `POST .../story/promote-suggestions` uçtan uca API + `flock` atomik yazım testi.

---

## Faz 3: Storyboard 8 Kademeli Shot Scale & Kamera Motivasyonu Lint + Blender 3D Floor Plan Üreticisi

**Amaç:** Storyboard aşamasını statik kare diziliminden çıkarıp sinema grameriyle denetlenen (8 kademeli ölçek, kamera motivasyonu, Z-ekseni derinliği, 180°/30°/Eyeline) ve Blender 3B kuş bakışı Floor Plan ile geometrik olarak doğrulanan bir ön-prodüksiyon hattına dönüştürmek.  
**Kütüphane Dayanağı:** `kutuphane/02-goruntu-yonetimi-ve-kamera.md` (§1 8 kademeli shot ölçeği, §8.3 Z-ekseni bloklama), `kutuphane/06-senaryo-storyboard-mizansen.md` (§5 Floor Plan & 180°/30°/Eyeline/Screen Direction).

### 3.1. Hedef Dosyalar
- **Yeni:** `skills/sinema-studyo/scripts/_blender_floorplan.py` (Headless Blender içinde `spatial_layout` -> 3B floor plan sahnesi + kamera frustumları + 180° aks çizgisi + üstten 2B PNG/SVG plan ihracı)
- **Yeni:** `skills/sinema-studyo/scripts/_polyhaven.py` (Ücretsiz, anahtarsız `https://api.polyhaven.com` istemcisi: CC0 HDRI `.exr`, PBR malzeme dokuları ve yan prop `.gltf`/`.glb` arama, yerel önbelleğe indirme ve otomatik `rights.json` CC0 lisans kaydı)
- **Güncellenecek:**
  - `skills/sinema-studyo/scripts/_gramer.py` (`motivasyon_uyarilari()`, `eksen_180_uyarilari()`, `z_ekseni_uyarilari()`, `olcek_uyarilari()` 8 kademe raporu zenginleştirme)
  - `skills/sinema-studyo/scripts/blender_kopru.py` (`floorplan` alt komutu: `sinema.py blender floorplan <film> --sahne <sc01>` ve `kaynak` alt komutu: `sinema.py blender kaynak polyhaven <film> --tur hdri|texture|model --ara "<sorgu>" [--indir <id>]`)
  - `gui/backend/routes/blender.py` (`POST /api/projects/{slug}/scenes/{scene_id}/floorplan`, `GET /api/polyhaven/search`, `POST /api/projects/{slug}/polyhaven/import`)
  - `gui/frontend/src/views/StoryboardView.tsx` ve `ShotDetail.tsx` (Kamera motivasyonu alanı, 8 kademeli ölçek grafiği, sahne başı 2B/3B Floor Plan önizleme kartı ve CC0 HDRI/Prop seçici)

### 3.2. Veri Şeması Değişiklikleri (`03_previz/shotlist.json`)
- Her `shot` kaydına eklenen opsiyonel gramer ve uzamsal alanlar:
  - `camera_motivation`: `""` (Örn. `"karakterin tehdidi fark etmesiyle yaklaşan gerilim"`, statik olmayan her kamera hareketinde zorunlu lint kontrolü)
  - `screen_direction`: `"L2R" | "R2L" | "toward_cam" | "away_cam" | "neutral"`
  - `eyeline_dir`: `"left" | "right" | "center" | "offscreen_left" | "offscreen_right"`
  - `z_layers`: `{"foreground": "...", "midground": "...", "background": "..."}` (`kutuphane/02` §8.3 derin mekân / Z-ekseni kontrolü)
  - `floorplan_cam_id`: `"cam_A"` (`continuity.json` `spatial_layouts` ile eşleşir)

### 3.3. Lint Kuralları (`_gramer.py`)
1. **8 Kademeli Shot Scale (`olcek_uyarilari`):** Mevcut `ECU(1)..EWS(8)` merdivenine ek olarak sahne ölçek dağılımı özeti (monotonluk uyarısı: arka arkaya 3+ plan aynı ölçek grubundaysa uyarı).
2. **Kamera Motivasyonu (`motivasyon_uyarilari`):** `move` alanı `static/locked` değilse ve `camera_motivation` boşsa uyarı verir ("motivasyonsuz kamera hareketi, gerekçe yaz veya sabit tut").
3. **180° Aksı & Eyeline (`eksen_180_uyarilari`):** Aynı sahnede ardışık diyalog/aksiyon planlarında `screen_direction` veya karşılıklı `eyeline_dir` açıklaması olmadan tersine dönerse (örn. iki karakter de `right` bakıyorsa) uyarı verir (`eksen_kabul` ile susturulabilir).
4. **Z-Eksen Derinliği (`z_ekseni_uyarilari`):** `WS/FS/MLS` geniş planlarda `z_layers` boşsa düz duvar (flat staging) uyarısı verir.

### 3.4. GUI / CLI Dokunma Noktaları
- **CLI:** `sinema.py blender floorplan <film> --sahne sc01 [--svg] [--blend]` -> `03_previz/floorplans/sc01_floorplan.png` + `sc01_floorplan.blend`.
- **GUI:** `StoryboardView` sahne başlığında `Floor Plan (3B -> 2B)` butonu ve açılır kuş bakışı plan kartı; `ApprovalPanel` içinde yeni `Motivasyon`, `180° Aks` ve `Z-Ekseni` kategorize rozetleri.

### 3.5. TDD Doğrulama Testleri
- `skills/sinema-studyo/tests/test_gramer_v3.py`: motivasyonsuz dolly/pan yakalama, 180°/eyeline kırılım yakalama, 8 kademe monotonluk ve `eksen_kabul` susturma testleri.
- `skills/sinema-studyo/tests/test_blender_floorplan.py`: `spatial_layout` -> Blender job JSON üretimi, kamera frustum hesaplama ve mock Blender çalıştırma ile `sc01_floorplan.png` çıktısı doğrulaması.
- `skills/sinema-studyo/tests/test_polyhaven.py`: mock Poly Haven API arama/filtreleme, yerel önbellek indirme ve `rights.json` içine CC0 kaynak kaydı doğrulaması.

---

## Faz 4: AI Çekim 3-Deneme Minimal-Diff + 6 Recovery Shot, Oynatılmış İnsan Kabulü, Rough-Cut -> Pickup Döngüsü, Renk Mirası ve 4 Production Gate

**Amaç:** Çekim ve kurgu aşamasını "tek seferde şansını dene" yapısından çıkarıp profesyonel kurtarma protokolleri, gerçek izleme tabanlı insan kabulü, kaba kurgudan ek çekime (pickup) dönen kapalı döngü, 3 katmanlı renk mirası ve 4 sert üretim kapısıyla tam üretim hattına yükseltmek.  
**Kütüphane Dayanağı:** `kutuphane/07-ai-video-uretimi-prompt-sistemi.md` (§6 6 Recovery Shot, §8 3-Deneme + Minimal Diff, §11 Oynatılmış İnsan Kabulü), `kutuphane/08-kurgu-ve-post-produksiyon.md` (§10 Rough-Cut -> Pickup), `kutuphane/12-capp-ve-film-sablonlari.md` (§6 4 Production Gate), `kutuphane/13-nofilmschool-nyfa-kaynaklar.md` (§10 Renk Mirası).

### 4.1. Hedef Dosyalar
- **Yeni:** `skills/sinema-studyo/scripts/_kurtarma.py` (3-deneme minimal-diff motoru + 6 Recovery Shot şablonları)
- **Yeni:** `skills/sinema-studyo/scripts/_renk_mirasi.py` (`Project Look -> Scene Look -> Shot Override` çözücü + DaVinci Resolve ACES 2.0 / `LOOK=0` metadata ihracı)
- **Yeni:** `skills/sinema-studyo/scripts/_uretim_kapilari.py` (4 Production Gate denetçisi)
- **Güncellenecek:**
  - `skills/sinema-studyo/scripts/cekim_kuyrugu.py` (RED/başarısız take sonrası en fazla 3 minimal-diff denemesi; her denemede yalnızca 1 değişken değişir ve diff `take-log.csv`'ye yazılır)
  - `skills/sinema-studyo/scripts/kurgu.py` ve `skills/sinema-studyo/scripts/oto.py` (`rough-cut` analiz -> `05_kurgu/pickup_kuyrugu.json` -> hedefli pickup çekim döngüsü)
  - `skills/sinema-studyo/scripts/_kapi.py` (4 Production Gate + `izlendi=evet` oynatılmış kabul zorunluluğu)
  - `gui/backend/routes/shoot.py` ve `gui/backend/routes/take_split.py` (250 MB tek parça `await request.body()` yerine chunked streaming disk yazımı; oynatma doğrulama ucu `POST .../takes/{take}/watched`)
  - `gui/backend/app.py` ve `gui/backend/guards.py` (Loopback oturum bazlı yerel bearer token desteği)
  - `gui/frontend/src/components/ShotViewer.tsx` (Video en az %80 izlenmeden veya son kare görülmeden `SECILDI` butonu kilitli/uyarılı; oynatma tamamlanınca otomatik `watched` bildirimi)
  - `gui/frontend/src/views/CekimKuyrukView.tsx` ve `KurguView.tsx` (6 Recovery Shot seçici, Pickup Kuyruğu paneli, 4 Production Gate durum şeridi)

### 4.2. Çekirdek Protokoller ve Şema Değişiklikleri
1. **3-Deneme Minimal-Diff (`_kurtarma.py`):**
   - `Deneme 1 -> 2`: Yalnızca `seed` ve/veya `adim` değişir (prompt sabit).
   - `Deneme 2 -> 3`: Yalnızca `move` sadeleştirilir (tek eksenli yavaş hareket veya sabit kamera; karakter/mekan/ışık kilidi sabit).
   - `Deneme 3 Başarısız -> Recovery Shot Önerisi`: Aşağıdaki 6 kurtarma planından bağlama uygun olanı önerilir:
     1. `cutaway_insert` (nesne/el/detay kesmesi)
     2. `reaction_reverse` (karakter tepki/karşı açı)
     3. `static_lockoff` (tam sabit kamera, hareket yalnızca özne içinde)
     4. `silhouette_backlit` (yüz/anatomi riskini sıfırlayan ters ışık siluet)
     5. `environmental_bridge` (mekân/hava geçiş planı)
     6. `ots_occlusion` (omuz üstü / ön plan örtmesiyle dudak/el gizleme)
2. **Oynatılmış İnsan Kabulü (`07` §11):**
   - `take-log.csv` `izlendi` sütunu artık yalnız metin değil; `izlenme_orani` (`0.0..1.0`) ve `izlenme_zamani` ile desteklenir. Pafta (contact sheet) bakarak `SECILDI` yapmak Gate 3'ten geçmez.
3. **Rough-Cut -> Pickup Döngüsü (`05_kurgu/pickup_kuyrugu.json`):**
   - `{"pickuplar": [{"shot_id": "sc02_sh04", "neden": "sure_eksik|ritim_kirik|sureklilik_kopuk", "onerilen_kurtarma": "reaction_reverse", "durum": "bekliyor|cekildi|kurguda"}]}`
4. **Renk Mirası (`01_bible/renk_mirasi.json`):**
   - `project_look` (varsayılan `ACES 2.0 / LOOK=0 temiz master`) -> `scene_overrides[scene_id]` -> `shot_overrides[shot_id]`. DaVinci Resolve için temiz `LOOK=0` video çıkışı bozulmadan yan dosya (`.cdl` / JSON metadata) olarak aktarılır.
5. **4 Production Gate (`_uretim_kapilari.py`):**
   - **Gate 1 (Story & DNA):** Sinopsis onaylı + Look DNA kilitli + Senaryo Geçiş 2 (`0` eksik kayıt).
   - **Gate 2 (Previz & Coverage):** `coverage_map.json` 0 örtüsüz kritik beat + onaylı keyframe'ler + kritik sahnelerde Floor Plan.
   - **Gate 3 (Dailies & Acceptance):** Tüm aktif planlarda `SECILDI` ve `izlendi=evet` (oynatılmış kabul) + lisans/bölge kilidi.
   - **Gate 4 (Rough-Cut, Pickup & Master):** Pickup kuyruğu boş + `-14 LUFS` final miks + `LOOK=0` 10-bit HEVC master.

### 4.3. GUI / CLI Dokunma Noktaları
- **CLI:**
  - `sinema.py cekim <film> --kurtarma-oto` (3-deneme minimal-diff)
  - `sinema.py cekim kurtarma-oner <film> --shot <id>` (6 Recovery Shot önerisi)
  - `sinema.py kurgu pickup-tara <film> [--yaz]`
  - `sinema.py kapi durum <film> [--gate 1|2|3|4] [--json]`
- **GUI:** `ShotViewer` oynatma izleyici, `CekimKuyrukView` tek tık Recovery Shot üretimi, `KurguView` "Kaba Kurgu -> Pickup Gönder" butonu, `TopBar` 4 Gate ilerleme rozetleri.

### 4.4. TDD Doğrulama Testleri
- `skills/sinema-studyo/tests/test_kurtarma_minimal_diff.py`: Her denemede tam olarak 1 parametrenin değiştiğini, 3 deneme sınırının aşılmadığını ve 6 Recovery Shot şablonunun geçerli `shot` sözlüğü ürettiğini doğrular.
- `skills/sinema-studyo/tests/test_uretim_kapilari.py`: Gate 1..4 geçiş ve engelleme senaryoları (izlenmemiş `SECILDI` -> Gate 3 RED, açık pickup -> Gate 4 RED).
- `skills/sinema-studyo/tests/test_renk_mirasi.py`: `Project -> Scene -> Shot` miras önceliği ve `LOOK=0` zorunluluğu.
- `gui/backend/tests/test_streaming_upload.py`: 250 MB sınırında chunked streaming yazımı (bellek tavanı testi) + yerel bearer token doğrulaması.

---

## Faz 5: Yaklaşan Derin Senaryo Araştırması İçin Tak-Çalıştır Entegrasyon Yuvası (Plugin Slot)

**Amaç:** Kullanıcının yakında getireceği derin senaryo/dramaturji araştırmasının (yapı, karakter yayı, diyalog alt metni, sahne gerilimi, tür kalıpları) Faz 2 omurgasını tek satır refactor etmeden doğrudan takılabilmesi için açık, sürümlü ve testli bir plug-in kontratı oluşturmak.

### 5.1. Tak-Çalıştır Mimari Kontratı
1. **Bilgi Rafı Yuvası:**
   - Dizin: `skills/sinema-studyo/references/kutuphane/senaryo_paketleri/<paket_adi>.md`
   - Kayıt: `kutuphane/INDEX.md` Aşama `1-3` satırı bu dizini otomatik tarar.
2. **Veri Şeması Yuvası (`02_senaryo/senaryo.json`):**
   - Her sahnedeki `dramaturji_ek` nesnesi sürümlü paket anahtarlarıyla genişler:
     ```json
     "dramaturji_ek": {
       "paket_surum": "1.0",
       "alt_metin": "",
       "karakter_hedef_engel": {},
       "gerilim_egrisi": 0,
       "ozel_alanlar": {}
     }
     ```
   - Çekirdek `_senaryo.py` bu alanı şema doğrulamasında korur (silmez, ezmez) ve Pass 1/Pass 2 geçişlerinde taşır.
3. **Çalışma Zamanı Kancaları (Hooks):**
   - **Prompt Enjeksiyon Kancası (`_dramaturji_yuvasi.py`):** `paket_prompt_ekleri(film, asama)` fonksiyonu, `senaryo_paketleri/` altındaki aktif `.md` / `.json` kural dosyalarını okuyup `_senaryo.py` sistem promptuna modüler olarak ekler.
   - **Gramer/Lint Kancası (`_gramer.py`):** `ek_dramaturji_uyarilari(senaryo_veri)` fonksiyonu, kayıtlı `SenaryoKuralPaketi` eklentilerini çağırıp standart uyarı listesi (`list[str]`) döndürür.

### 5.2. Hedef Dosyalar
- **Yeni:** `skills/sinema-studyo/scripts/_dramaturji_yuvasi.py` (`SenaryoKuralPaketi` protokolü, otomatik keşif ve prompt/lint kancası)
- **Yeni:** `skills/sinema-studyo/references/kutuphane/senaryo_paketleri/README.md` (Yeni senaryo araştırma kitabı ekleme şablonu)
- **Güncellenecek:** `skills/sinema-studyo/scripts/_senaryo.py`, `_gramer.py`, `skills/sinema-studyo/references/kutuphane/INDEX.md`

### 5.3. GUI / CLI Dokunma Noktaları
- **CLI:** `sinema.py hikaye paketler [--json]` (yüklü senaryo/dramaturji paketlerini listeler), `sinema.py hikaye denetle <film> --paket <ad>`.
- **GUI:** `StoryView` sağ kenarında "Aktif Dramaturji Paketleri" rozeti ve paket bulguları sekmesi.

### 5.4. TDD Doğrulama Testleri
- `skills/sinema-studyo/tests/test_dramaturji_yuvasi.py`: Sahte bir test paketi eklendiğinde `_senaryo.py` ve `_gramer.py` dosyalarına dokunulmadan prompt enjeksiyonunun ve ek lint bulgusunun çalıştığını, paket yokken 0 yan etki verdiğini doğrular.

---

## Uygulama Sırası, Öncelikler ve Kapanış Kriterleri

| Sıra | Faz | P0/P1 | Tahmini Skor Artışı | Kapanış Kriteri |
|---|---|---|---|---|
| **1** | **Faz 1 (Look DNA + Lighting + `/api/health` + CI)** | **P0** | `54 -> 66` | `look_dna.json` tüm motorlara akar; `/api/health` gerçek durum döner; CI + `ruff` yeşil. |
| **2** | **Faz 2 (Two-Pass Senaryo->Süreklilik + Asset State + Spatial + Lining)** | **P0** | `66 -> 80` | Yumurta/tavuk kilidi yok; tek tık `yeni_oneriler` terfisi; `coverage_map.json` yeşil; rollback testli. |
| **3** | **Faz 5 (Dramaturji Plug-in Yuvası)** | **P1 (Faz 2 ile paralel)** | `80 -> 82` | Yeni senaryo araştırması sıfır refactor ile takılabilir. |
| **4** | **Faz 3 (8-Kademe/Motivasyon Lint + Blender Floor Plan)** | **P1** | `82 -> 89` | `_gramer.py` v3 testleri yeşil; Blender 3B->2B floor plan üretimi çalışır. |
| **5** | **Faz 4 (3-Try Minimal-Diff + 6 Recovery + Oynatılmış Kabul + Pickup + 4 Gate + Streaming/Token)** | **P1** | `89 -> 95+` | Tüm 4 Production Gate aktif; canlı GPU + E2E regresyon filmi yeşil. |

### Depo Hijyeni ve Güvenli Çalışma Kuralı
- `docs/superpowers/*.png` ve kökteki büyük geçici dosyalar (`amat-kalyon.blend`, `minimax-h3-prompt-builder.zip`) repoya asla eklenmez; yerel çalışma klasörüne veya `.gitignore` kapsamına alınır.
- Her faz sonunda `skills-sync.sh`, `pytest`, `vitest`, `tsc -b`, `vite build` ve `ruff` koşulmadan sonraki faza geçilmez.
