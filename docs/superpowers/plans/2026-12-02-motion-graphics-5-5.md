# FilmFactory Motion Graphics & Three.js (5/5) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:subagent-driven-development` (recommended) or `superpowers:executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** FilmFactory'nin "Kod ile üret" (Canvas 2D + Three.js WebGL2) ve kurgu/DaVinci hattını `2.6 / 5` seviyesinden `5.0 / 5` yayın standardına taşımak; bu belgede **Faz 1 (`2.6 → 3.6`)** uçtan uca TDD görevlerine bölünmüş, **Faz 2 (`3.6 → 4.5`)** ve **Faz 3 (`4.5 → 5.0`)** bağımsız alt plan sınırlarıyla tanımlanmıştır.

**Architecture:** Mevcut deterministik `sinema.py kod` → `capture.mjs` (`window.READY` + `captureFrame(i)`) → FFmpeg hattı korunur. Faz 1, mevcut mimarideki 6 kritik açığı kapatır: (1) `shoot.py` GPU kilit doğruluğu (`sahne3d` + `mimari` + toplu/otomatik mod), (2) `GlbViewerModal` ve `_iskelet_glb.html`'de Draco/Meshopt + `RoomEnvironment` IBL eşitlemesi, (3) `kod.py`'de `capture.mjs --workers`/`--verify` ve `beats.json` → `CFG.beats` köprüsü, (4) `veri` ve `_kod_sahne3d.html` sabit proje artıklarının veri-sürümlü hâle getirilmesi, (5) `kurgu_cikar.py:fcpxml_yaz` içine üst video kanalı (`lane="1"`) overlay aktarımı.

**Tech Stack:** Python 3.12 (`vendor/videoturko/.venv/bin/python`), FastAPI, pytest, React 18 + TypeScript + Vitest, `three@0.187.0` (`WebGLRenderer`, `DRACOLoader`, `MeshoptDecoder`, `RoomEnvironment`, `PMREMGenerator`), Node.js + Headless Chrome (`capture.mjs`), FFmpeg `/opt/homebrew/bin/ffmpeg`.

**Spec:** Bu plan, `b270b4c` revizyonunda yapılan 3 ajanlık salt okunur swarm denetimi (`kod-gui-analiz`, `threejs-uyum`, `motion-hatti`), `AGENTS.md` ve `filmfactory-master` v2 (`references/threejs-3d-engineering.md`) kurallarına dayanır.

## Scope Check (3 Fazlı Ayrım)

2.6/5 → 5.0/5 dönüşümü üç bağımsız alt sisteme ayrılır; her faz tek başına çalışan, test edilebilir çıktı üretir:
- **Faz 1 (`2.6 → 3.6`) — Bu Plan (6 TDD Görevi):** Güvenli GPU kilidi, 3 yüzeyde Three.js Draco/IBL eşitlemesi, `beats.json` → `kod.py` ritim köprüsü, paralel `--workers`/`--verify`, proje-bağımsız `veri`/prop sözleşmesi ve DaVinci FCPXML overlay katmanı.
- **Faz 2 (`3.6 → 4.5`) — Sonraki Alt Plan:** Dinamik şablon manifest kayıt defteri (`templates/<ad>/manifest.json`), kurulu `GSAP` ile deterministik spring/timeline çekirdeği (`tl.seek(t)`), JSON/CSV veri grafik ailesi ve GUI'de canlı `<iframe>` + kare sürgüsü önizlemesi.
- **Faz 3 (`4.5 → 5.0`) — Sonraki Alt Plan:** Base64 GLB yerine yerel loopback HTTP asset akışı, ProRes 4444 / 10-bit alfa çıkışı, Three.js tight-frustum/texel-snapping gölge + Rayleigh/Mie atmosfer + prosedürel mimari/prop kiti ve `threejs-visual-validation` 0.3 px hareket titreşim kapısı.

## Global Constraints

- Tüm üretim komutları yalnızca `skills/sinema-studyo/scripts/sinema.py` altından yürür; paralel tek seferlik script yazılmaz (`AGENTS.md` §1).
- Python test ve komutları `vendor/videoturko/.venv/bin/python` ile çalışır; FFmpeg `/opt/homebrew/bin/ffmpeg` kullanılır (`AGENTS.md` §2).
- Aktif `Filmler/` projelerine test yazılmaz; tüm pytest testleri `tmp_path` üzerinde izole çalışır.
- Tüm 4K/master çıktılar DaVinci Resolve için temiz (`LOOK=0`, renk tonu/LUT/yapay grain basılmaz) üretilir (`AGENTS.md` §3).
- Üçüncü parti CDN yasaktır; tüm Three.js modülleri, Draco/Meshopt çözücüleri ve fontlar yerel/offline çalışır.
- Hiçbir dosyada sabit proje metni (`"66 YOZGAT KARANTİNA"`, sabit BIM pozları vb.) bırakılmaz.

## Review Focus

1. **Toplu / otomatik `kod/render` çağrısında `body.sablon=None` iken GPU kilidi atlanması:** Bir projede `engine="kod"` planı otomatik olarak `sahne3d` veya `mimari` seçtiğinde `is_gpu=True` olmazsa H3 ile VRAM çakışması yaşanır → **Task 1 testiyle sabitlendi.**
2. **Draco/Meshopt sıkıştırılmış `.glb`'nin `GlbViewerModal` veya `_glb_kamera.py`'de açılmaması:** `_kod_sahne3d.html`'de çalışan bir `.glb` Cast inceleyicide sessizce veya hatayla kırılır → **Task 2 ve Task 3 testleriyle sabitlendi.**
3. **Müziksiz (`beats.json` olmayan) veya bozuk `beats.json` bulunan filmde `kod.py` çökmesi:** `beats.json` yoksa veya bozuk JSON ise `CFG["beats"]` boş liste (`[]`) dönmeli, render durmamalı → **Task 4 testiyle sabitlendi.**
4. **WebGL2 (`sahne3d`/`mimari`) planında `--workers > 1` açıldığında Metal GPU yarış durumu:** Paralel worker varsayılanı yalnızca 2D Canvas şablonlarında (`workers=2`), 3B WebGL2 şablonlarında `workers=1` kalmalı (kullanıcı açıkça `--workers` vermedikçe) → **Task 4 testiyle sabitlendi.**
5. **Overlay PNG sekansı olan ama `start > 0` kırpılmış (trimmed) spine klibinde FCPXML overlay offset kayması:** Connected `<asset-clip lane="1">` offset'i `o["giris"]` üzerinden hesaplanmalı; overlay yoksa mevcut FCPXML çıktısı birebir aynı kalmalı → **Task 6 testiyle sabitlendi.**

---

## File Structure (Faz 1)

| Dosya | İşlem | Tek Sorumluluk |
|---|---|---|
| `gui/backend/routes/shoot.py` | Değiştir | `_kod_render_needs_gpu(slug, body)` ile `sahne3d`/`mimari` (otomatik ve toplu dâhil) için doğru GPU kilidi |
| `gui/backend/tests/test_kod_gpu_lock.py` | Oluştur | `is_gpu` karar matrisi testleri (`sahne3d`, `mimari`, `None`→otomatik, `yazi=True`, 2D `pafta`) |
| `gui/frontend/src/components/cast/GlbViewerModal.tsx` | Değiştir | `DRACOLoader` + `MeshoptDecoder` + `RoomEnvironment`/`PMREMGenerator` + `dispose()` temizliği |
| `gui/frontend/src/components/cast/GlbViewerModal.test.tsx` | Oluştur | Draco/Meshopt bağlama, PMREM ortamı ve unmount `dispose()` doğrulaması |
| `skills/sinema-studyo/scripts/_glb_kamera.py` & `_iskelet_glb.html` | Değiştir | Offline base64 `DRACOLoader` enjeksiyonu (mevcut `_kod_sahne3d.py` yardımcısını paylaşarak) |
| `skills/sinema-studyo/tests/test_glb_kamera.py` | Değiştir | `_iskelet_glb.html` çıktısında `DRACOLoader` ve decoder enjeksiyonu testi |
| `skills/sinema-studyo/scripts/kod.py` | Değiştir | `beats.json` → `CFG["beats"]` okuma, `--workers` / `--verify` `capture.mjs` aktarımı, `veri` şablonunda JSON-sürümlü metrikler |
| `skills/sinema-studyo/scripts/_kod_sahne3d.html` & `_kod_sahne3d.py` | Değiştir | Sabit `"66 YOZGAT KARANTİNA"` metnini `CFG.tabela_metin` parametresine taşıma |
| `skills/sinema-studyo/tests/test_kod.py` | Değiştir | `beats.json` (var/yok/bozuk), `--workers` (2D vs 3B), `--verify`, JSON `veri` metrikleri testleri |
| `skills/sinema-studyo/scripts/kurgu_cikar.py` | Değiştir | `fcpxml_yaz(..., overlays=())` ile `lane="1"` bağlı overlay klibi üretimi |
| `skills/sinema-studyo/tests/test_kurgu_cikar.py` | Değiştir/Oluştur | FCPXML `lane="1"` overlay offset, duration ve geriye dönük uyumluluk testi |

---

### Task 1: `shoot.py` Kod Render GPU Kilidi Doğrulaması (`sahne3d` + `mimari` + Otomatik/Toplu)

**Files:**
- Modify: `gui/backend/routes/shoot.py:566-626`
- Test: `gui/backend/tests/test_kod_gpu_lock.py`

**Interfaces:**
- Consumes: `gui/backend/readers/storyboard.py::read_storyboard(slug)` ve `gui/backend/kod_sablon.py::etkin_sablon(...)`
- Produces: `_kod_render_needs_gpu(slug: str, body: KodRenderRequest) -> bool`

- [ ] **Step 1: Write the failing test**

`gui/backend/tests/test_kod_gpu_lock.py` içinde şu 5 durumu test et:
```python
def test_kod_render_needs_gpu_explicit_sahne3d_and_mimari(monkeypatch):
    # body.sablon == "sahne3d" -> True
    # body.sablon == "mimari" -> True
    # body.sablon == "sahne3d", body.yazi=True -> False
    # body.sablon == "pafta" -> False

def test_kod_render_needs_gpu_auto_and_batch_reads_effective_template(monkeypatch):
    # body.sablon is None, body.plan == "sh01", storyboard sh01 etkin_sablon == "sahne3d" -> True
    # body.sablon is None, body.plan is None (toplu), en az 1 kod planı "mimari" -> True
    # body.sablon is None, body.plan is None, tüm kod planları "pafta" -> False
```

- [ ] **Step 2: Run test to verify it fails**

Run: `vendor/videoturko/.venv/bin/python -m pytest gui/backend/tests/test_kod_gpu_lock.py -v`
Expected: FAIL (`ImportError` / `_kod_render_needs_gpu` tanımlı değil)

- [ ] **Step 3: Implement `_kod_render_needs_gpu(slug: str, body: KodRenderRequest) -> bool` in `gui/backend/routes/shoot.py`**

`GPU_SABLONLAR = frozenset({"sahne3d", "mimari"})` sabitiyle: `body.yazi` veya `body.overlay` ise `False`; `body.sablon` verilmişse `body.sablon in GPU_SABLONLAR`; `body.sablon is None` ise `read_storyboard(slug)` üzerinden hedef plan(lar)ın etkin şablonunu (`kod_sablon_etkin` / `kod_sablon`) kontrol edip herhangi biri `GPU_SABLONLAR` içindeyse `True` döndür. `kod_render` içinde `is_3d = _kod_render_needs_gpu(slug, body)` kullan.

- [ ] **Step 4: Run tests to verify pass**

Run: `vendor/videoturko/.venv/bin/python -m pytest gui/backend/tests/test_kod_gpu_lock.py gui/backend/tests/test_shot_meta_and_kod.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add gui/backend/routes/shoot.py gui/backend/tests/test_kod_gpu_lock.py
git commit -m "fix(shoot): kod render GPU kilidini mimari, otomatik ve toplu 3B planlar icin uygula"
```

---

### Task 2: `GlbViewerModal` — Draco + Meshopt Loader ve `RoomEnvironment` IBL Eşitlemesi

**Files:**
- Modify: `gui/frontend/src/components/cast/GlbViewerModal.tsx:1-140, 190-230`
- Test: `gui/frontend/src/components/cast/GlbViewerModal.test.tsx`

**Interfaces:**
- Consumes: `three/examples/jsm/loaders/DRACOLoader.js`, `three/examples/jsm/libs/meshopt_decoder.module.js`, `three/examples/jsm/environments/RoomEnvironment.js`
- Produces: Offline Draco/Meshopt uyumlu, `PMREMGenerator` + `RoomEnvironment` IBL'li ve unmount'ta eksiksiz `dispose()` yapan `GlbViewerModal`

- [ ] **Step 1: Write the failing test**

`gui/frontend/src/components/cast/GlbViewerModal.test.tsx` içinde `three` ve loader mock'larıyla şu iddiaları yaz:
- `GLTFLoader.setDRACOLoader` çağrılıyor ve yerel decoder yolu (CDN değil) veriliyor.
- `GLTFLoader.setMeshoptDecoder` çağrılıyor.
- `PMREMGenerator.fromScene(new RoomEnvironment())` ile `scene.environment` atanıyor.
- Bileşen unmount olduğunda `dracoLoader.dispose()`, `pmremGenerator.dispose()` ve `envRT.dispose()` çağrılıyor.

- [ ] **Step 2: Run test to verify it fails**

Run: `cd gui/frontend && npx vitest run src/components/cast/GlbViewerModal.test.tsx`
Expected: FAIL

- [ ] **Step 3: Implement Draco, Meshopt and `RoomEnvironment` IBL in `gui/frontend/src/components/cast/GlbViewerModal.tsx`**

Vite public/asset üzerinden yerel Draco WASM yolunu (`new URL('three/examples/jsm/libs/draco/gltf/', import.meta.url)` veya Vite static asset) bağla (sıfır CDN); `MeshoptDecoder` ekle; `PMREMGenerator` + `RoomEnvironment` ile `scene.environment` kur; `studio` / `night` ışık geçişinde `scene.environmentIntensity` değerini ayarla; cleanup fonksiyonunda `dracoLoader`, `pmremGenerator` ve `envRT` kaynaklarını `dispose()` et.

- [ ] **Step 4: Run test to verify pass**

Run: `cd gui/frontend && npx vitest run src/components/cast/GlbViewerModal.test.tsx`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add gui/frontend/src/components/cast/GlbViewerModal.tsx gui/frontend/src/components/cast/GlbViewerModal.test.tsx
git commit -m "feat(gui): GlbViewerModal'a offline Draco, Meshopt ve RoomEnvironment IBL ekle"
```

---

### Task 3: `_glb_kamera.py` & `_iskelet_glb.html` — Offline Draco Decoder Eşitlemesi

**Files:**
- Modify: `skills/sinema-studyo/scripts/_glb_kamera.py`
- Modify: `skills/sinema-studyo/scripts/_iskelet_glb.html:10-55`
- Test: `skills/sinema-studyo/tests/test_glb_kamera.py`

**Interfaces:**
- Consumes: `skills/sinema-studyo/scripts/_kod_sahne3d.py` içindeki offline base64 Draco decoder yardımcısı (tek kaynak — DRY)
- Produces: Draco sıkıştırılmış `.glb` modellerini internetsiz render edebilen `_glb_kamera.py` + `_iskelet_glb.html`

- [ ] **Step 1: Write the failing test**

`skills/sinema-studyo/tests/test_glb_kamera.py` içine üretilen HTML'de `DRACOLoader` import'u, `setDRACOLoader` çağrısı ve offline base64/blob decoder enjeksiyonunun varlığını doğrulayan `test_iskelet_glb_html_includes_offline_draco_loader` testini ekle.

- [ ] **Step 2: Run test to verify it fails**

Run: `vendor/videoturko/.venv/bin/python -m pytest skills/sinema-studyo/tests/test_glb_kamera.py -k draco -v`
Expected: FAIL

- [ ] **Step 3: Implement offline `DRACOLoader` in `_glb_kamera.py` and `_iskelet_glb.html`**

`_kod_sahne3d.py`'deki Draco base64 yardımcısını ortak kullan (veya içe aktar), `CFG` içine `draco_js_b64` / `draco_wasm_b64` geçir; `_iskelet_glb.html` içinde `DRACOLoader` tanımlayıp `loader.setDRACOLoader(draco)` bağla.

- [ ] **Step 4: Run test to verify pass**

Run: `vendor/videoturko/.venv/bin/python -m pytest skills/sinema-studyo/tests/test_glb_kamera.py skills/sinema-studyo/tests/test_kod_sahne3d.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add skills/sinema-studyo/scripts/_glb_kamera.py skills/sinema-studyo/scripts/_iskelet_glb.html skills/sinema-studyo/tests/test_glb_kamera.py
git commit -m "feat(3d): _glb_kamera ve _iskelet_glb icin offline Draco destegi ekle"
```

---

### Task 4: `kod.py` — `beats.json` Ritim Köprüsü + `--workers` / `--verify` Paralel Yakalama

**Files:**
- Modify: `skills/sinema-studyo/scripts/kod.py:766-940`
- Test: `skills/sinema-studyo/tests/test_kod.py`

**Interfaces:**
- Consumes: `02_muzik/beats.json` (varsa `beats.py` çıktısı: `{"bpm": float, "beats": [float, ...], "downbeats": [...]}`)
- Produces: `beats_yukle(film: Path) -> dict` (dosya yoksa/bozuksa `{"bpm": None, "beats": []}`), `CFG["beats"]` enjeksiyonu, `kod.py` CLI `--workers` (varsayılan: 2D için `2`, `sahne3d`/`mimari` için `1`) ve `--verify` bayrakları.

- [ ] **Step 1: Write the failing test**

`skills/sinema-studyo/tests/test_kod.py` içine şu 4 testi ekle:
1. `test_beats_yukle_valid_missing_and_corrupt`: geçerli `02_muzik/beats.json` → bpm + beat listesi; dosya yok → `{"bpm": None, "beats": []}`; bozuk JSON → hata fırlatmadan boş dict.
2. `test_html_uret_injects_beats_into_cfg`: üretilen HTML içinde `beats` dizisi yer alır.
3. `test_kod_cmd_workers_2d_vs_3d_default`: `--dry-run --json` çıktısında 2D `pafta` komutu `["--workers", "2"]`, 3B `sahne3d`/`mimari` komutu `["--workers", "1"]` içerir; açık `--workers 4` her ikisini ezer.
4. `test_kod_cmd_verify_flag_passed_to_capture`: `--verify` verildiğinde `capture.mjs` komutuna `"--verify"` eklenir.

- [ ] **Step 2: Run test to verify it fails**

Run: `vendor/videoturko/.venv/bin/python -m pytest skills/sinema-studyo/tests/test_kod.py -k "beats or workers or verify" -v`
Expected: FAIL

- [ ] **Step 3: Implement `beats_yukle`, `--workers` and `--verify` in `skills/sinema-studyo/scripts/kod.py`**

`beats_yukle(film: Path) -> dict` ekle, `html_uret()` içinde `CFG` sözlüğüne `beats` ve `bpm` ekle; `argparse` tanımına `--workers` (`type=int, default=0`, `0` = otomatik: 3B→`1`, 2D→`2`) ve `--verify` (`action="store_true"`) ekle ve `capture.mjs` komut listesine geçir.

- [ ] **Step 4: Run test to verify pass**

Run: `vendor/videoturko/.venv/bin/python -m pytest skills/sinema-studyo/tests/test_kod.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add skills/sinema-studyo/scripts/kod.py skills/sinema-studyo/tests/test_kod.py
git commit -m "feat(kod): beats.json ritim koprusu, --workers ve --verify destegi"
```

---

### Task 5: Proje-Bağımsız `veri` Şablonu ve `_kod_sahne3d.html` Sabit Metin Temizliği

**Files:**
- Modify: `skills/sinema-studyo/scripts/kod.py:600-660`
- Modify: `skills/sinema-studyo/scripts/_kod_sahne3d.py`
- Modify: `skills/sinema-studyo/scripts/_kod_sahne3d.html:295-320`
- Test: `skills/sinema-studyo/tests/test_kod.py`, `skills/sinema-studyo/tests/test_kod_sahne3d.py`

**Interfaces:**
- Consumes: `shot["veri"]` (`list[{"etiket": str, "deger": float, "birim"?: str}]`), `shot["sahne3d"]["tabela_metin"]` (`str`, opsiyonel)
- Produces: Hardcoded BIM metrikleri ve `"66 YOZGAT KARANTİNA"` metni temizlenmiş, tamamen JSON verisiyle beslenen `veri` ve `sahne3d` HTML üretimi.

- [ ] **Step 1: Write the failing test**

- `test_kod.py::test_veri_sablon_uses_shot_data_without_hardcoded_bim`: `shot={"id":"sh01","veri":[{"etiket":"GELIR","deger":0.75,"birim":"%75"}]}` ile üretilen HTML'de `"GELIR"` bulunur, `"IFC KESIT"` / `"METRAJ POZ"` bulunmaz.
- `test_kod_sahne3d.py::test_sahne3d_no_hardcoded_yozgat_sign`: `_kod_sahne3d.html` kaynağında `"YOZGAT"` geçmez; `tabela_metin` verildiğinde `CFG` üzerinden taşınır.

- [ ] **Step 2: Run test to verify it fails**

Run: `vendor/videoturko/.venv/bin/python -m pytest skills/sinema-studyo/tests/test_kod.py skills/sinema-studyo/tests/test_kod_sahne3d.py -k "hardcoded" -v`
Expected: FAIL

- [ ] **Step 3: Refactor `veri` data contract in `kod.py` and sign text in `_kod_sahne3d.py/.html`**

`kod.py`'de `shot.get("veri")` listesini `CFG["veri"]` içine koy (boşsa nötr 3 örnek metrik `METRIK 01..03` kullan); `_kod_sahne3d.html`'de tabela metnini `CFG.tabela_metin || "UYARI"` yap.

- [ ] **Step 4: Run test to verify pass**

Run: `vendor/videoturko/.venv/bin/python -m pytest skills/sinema-studyo/tests/test_kod.py skills/sinema-studyo/tests/test_kod_sahne3d.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add skills/sinema-studyo/scripts/kod.py skills/sinema-studyo/scripts/_kod_sahne3d.py skills/sinema-studyo/scripts/_kod_sahne3d.html skills/sinema-studyo/tests/test_kod.py skills/sinema-studyo/tests/test_kod_sahne3d.py
git commit -m "refactor(kod): veri sablonunu JSON surumlu yap, sabit proje metinlerini temizle"
```

---

### Task 6: DaVinci Resolve FCPXML Overlay Katmanı (`lane="1"`)

**Files:**
- Modify: `skills/sinema-studyo/scripts/kurgu_cikar.py:192-255` (ve `fcpxml_yaz` çağrı noktası)
- Test: `skills/sinema-studyo/tests/test_kurgu_cikar_fcpxml.py`

**Interfaces:**
- Consumes: `overlay_bul(film, shot_id)` çıktısı (PNG sekansı / tek PNG / video yolu)
- Produces: `fcpxml_yaz(yol, baslik, fps, cozunurluk, olaylar, sesler=(), overlays=())` — her overlay için `resources/asset` + ilgili spine `asset-clip` altında `<asset-clip lane="1" offset=r(o["giris"]) duration=r(uzun) .../>`.

- [ ] **Step 1: Write the failing test**

`skills/sinema-studyo/tests/test_kurgu_cikar_fcpxml.py` içinde:
1. `test_fcpxml_yaz_emits_overlay_on_lane_1_with_trimmed_offset`: `giris=12, cikis=60` kırpılmış spine klibi + overlay verildiğinde XML'de `<asset-clip lane="1" offset="12/24s" duration="48/24s">` ve karşılık gelen `<asset>` öğesi oluşur.
2. `test_fcpxml_yaz_without_overlays_backwards_compatible`: `overlays=()` iken `lane="1"` oluşmaz.

- [ ] **Step 2: Run test to verify it fails**

Run: `vendor/videoturko/.venv/bin/python -m pytest skills/sinema-studyo/tests/test_kurgu_cikar_fcpxml.py -v`
Expected: FAIL (`TypeError: unexpected keyword argument 'overlays'`)

- [ ] **Step 3: Implement `overlays=()` support in `fcpxml_yaz` (`skills/sinema-studyo/scripts/kurgu_cikar.py`)**

`fcpxml_yaz` imzasına `overlays=()` ekle; her overlay kaydı `{"olay_index": int, "yol": Path, "ad": str, "kare": int}` için `res` altında `asset` tanımla ve ilgili `klipler[idx]` spine elemanına `lane="1"`, `offset=r(o["giris"])`, `duration=r(min(uzun, ov["kare"]))` bağlı klibi ekle. `kurgu_cikar` ana akışında `--katman-bindir` veya tespit edilen overlay'leri `fcpxml_yaz`'a ilet.

- [ ] **Step 4: Run test to verify pass + full regression check**

Run:
- `vendor/videoturko/.venv/bin/python -m pytest skills/sinema-studyo/tests/test_kurgu_cikar_fcpxml.py gui/backend/tests/test_kod_gpu_lock.py skills/sinema-studyo/tests/test_kod.py skills/sinema-studyo/tests/test_kod_sahne3d.py skills/sinema-studyo/tests/test_glb_kamera.py -v`
- `cd gui/frontend && npx vitest run src/components/cast/GlbViewerModal.test.tsx`
Expected: ALL PASS

- [ ] **Step 5: Commit**

```bash
git add skills/sinema-studyo/scripts/kurgu_cikar.py skills/sinema-studyo/tests/test_kurgu_cikar_fcpxml.py
git commit -m "feat(kurgu): FCPXML ciktisina lane=1 overlay katmanlarini ekle"
```

---

## Faz 2 (`3.6 → 4.5`) ve Faz 3 (`4.5 → 5.0`) Alt Plan Sınırları (Faz 1 Sonrası)

- **Faz 2 Alt Planı (`2026-12-xx-motion-graphics-faz2.md`):**
  1. Dinamik şablon kayıt defteri (`skills/sinema-studyo/templates/<ad>/manifest.json` → backend + GUI otomatik şablon & form şeması; 5 dosyadaki hardcoded liste kalkar).
  2. Kurulu `GSAP` ile deterministik `timeline.seek(frame / fps)` + spring/bezier çekirdeği; `veri` şablonunda bar/çizgi/KPI/zaman çizelgesi/lower-third alt türleri.
  3. GUI `ShotDetail` / `PlanCekmecesi` içinde `03_previz/kod/*.html` için canlı `<iframe>` + kare sürgüsü (`captureFrame(i)` anlık önizleme) + 2D için FPS/4K seçici.
  4. `vendor/hyperframes`, `p5`, `Hydra` için resmi karar: ya `--motor hyperframes` köprüsü ya da temizleme.
- **Faz 3 Alt Planı (`2026-12-xx-motion-graphics-faz3.md`):**
  1. `_kod_sahne3d.py`'de 280 MB base64 GLB gömme yerine geçici yerel loopback HTTP asset sunucusu (`127.0.0.1:<ephemeral>`).
  2. `capture.mjs` + `kod.py` için 10-bit HEVC (`LOOK=0`) ve saydam ProRes 4444 (alpha) çıkışı.
  3. Three.js 3B yükseltmeleri: `threejs-shadow-systems` (tight frustum + texel snapping), `threejs-atmosphere-aerial-perspective` (Rayleigh/Mie), `threejs-procedural-architecture`/`geometry` (modüler cephe & prop), `threejs-visual-validation` (0.3 px hareket titreşim kapısı).
  4. `hikaye.py` / `oto.py` story-to-motion otomasyonu (senaryodan otomatik `engine="kod"` + veri/şablon önerisi).
