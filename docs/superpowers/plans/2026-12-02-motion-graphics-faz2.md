# FilmFactory Motion Graphics Faz 2 (`3.6 → 4.5`) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:subagent-driven-development` (recommended) or `superpowers:executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** FilmFactory "Kod ile üret" hattını sabit 6 şablonlu temel Canvas yapısından çıkarıp dinamik manifest tabanlı, yerel `GSAP`/spring deterministik zamanlamalı, çok-türlü JSON veri grafikli ve GUI içinde canlı `<iframe>` kare-sürgülü (scrub) önizlemeli ajans seviyesi (`4.5 / 5`) bir motion graphics motoruna yükseltmek.

**Architecture:** Mevcut `sinema.py kod` → `capture.mjs` (`window.READY` + `captureFrame(i)`) hattı ve Faz 1 kazanımları (`beats.json`, GPU kilidi, FCPXML `lane="1"`) korunur. Faz 2 beş bağımsız katman ekler: (1) tek kaynaklı şablon manifest kayıt defteri (`_kod_manifest.py` + `GET /api/kod/sablonlar`), (2) yerel `node_modules/gsap/dist/gsap.min.js` offline enjeksiyonu + deterministik `beatPulse(t, beats)` / spring çekirdeği, (3) `veri` şablonunda 4 grafik alt türü (`bar`, `cizgi`, `kpi`, `zaman`), (4) backend HTML önizleme ucu + GUI'de `sandbox="allow-scripts"` canlı `<iframe>` ve `postMessage` kare sürgüsü (`KodCanliOnizleme.tsx`), (5) 2D şablonlarda GUI `seviye` (`1080p/1440p/4k`) ve `fps` (`24/30/60`) kontrolü.

**Tech Stack:** Python 3.12 (`vendor/videoturko/.venv/bin/python`), FastAPI, pytest, React 18 + TypeScript + Vitest, yerel `gsap@3.15.1` (`node_modules/gsap/dist/gsap.min.js`), HTML5 Canvas 2D + `postMessage` iframe köprüsü.

**Spec:** [2026-12-02-motion-graphics-5-5.md](file:///Users/hazarvolgaekiz/dev/shared/FilmFactory/docs/superpowers/plans/2026-12-02-motion-graphics-5-5.md) (Faz 2 alt plan sınırları), `AGENTS.md`, `filmfactory-master` v2 (`references/motion-graphics.md`).

## Global Constraints

- Tüm üretim komutları `skills/sinema-studyo/scripts/sinema.py` altından yürür (`AGENTS.md` §1).
- Sıfır CDN: `gsap.min.js` yalnızca yerel `node_modules/gsap/dist/gsap.min.js` üzerinden offline gömülür (yoksa saf JS spring/cubic-bezier yedeğine düşer).
- Determinizm kuralı: `captureFrame(i)` duvar saatine (`Date.now()`, `performance.now()`, `requestAnimationFrame`) bağlı olamaz; `gsap.timeline({ paused: true }).time(i / fps)` ile saf kare fonksiyonu kalır.
- Güvenlik: Canlı önizleme `<iframe>` mutlaka `sandbox="allow-scripts"` (no `allow-same-origin`) kullanır; yalnızca `postMessage` ile `{ type: 'seek', frame }` alır.
- Aktif `Filmler/` projelerine test yazılmaz; tüm testler `tmp_path` üzerinde izole çalışır.

## Review Focus

1. **Canlı önizleme `<iframe>` XSS / origin izolasyonu:** `GET /kod-onizleme` ham HTML döndürdüğü için `sandbox="allow-scripts"` olmadan host origin'e erişebilir; `allow-same-origin` kesinlikle verilmemeli → **Task 4 testiyle sabitlendi.**
2. **`node_modules/gsap/dist/gsap.min.js` olmayan minimal kurulumda çökme:** Minimal ortamda `gsap_script_oku()` boş dönmeli ve HTML şablonu yerleşik saf JS `spring()`/`easeOutCubic` yedeğiyle hatasız çizmeye devam etmeli → **Task 2 testiyle sabitlendi.**
3. **Bozuk proje özel `manifest.json` dosyasının yerleşik 6 şablonu kırması:** `03_previz/kod/templates/<ad>/manifest.json` bozuk JSON veya eksik alan içeriyorsa sessizce atlanmalı, 6 yerleşik şablon her zaman dönmeli → **Task 1 testiyle sabitlendi.**
4. **`veri` şablonunda `veri_tur` geçersiz veya `veri` boş geldiğinde bölme-sıfır (`NaN`) hatası:** 0 veya 1 veri noktasında `cizgi` / `zaman` çiziminde `rows.length - 1 === 0` koruması olmalı → **Task 3 testiyle sabitlendi.**
5. **2D şablonda `fps` dışı değer (`<12` veya `>60`) gönderilmesi:** GUI yalnızca `24 | 30 | 60` sunar, backend `12..60` dışında `422` döner → **Task 5 testiyle sabitlendi.**

---

## File Structure (Faz 2)

| Dosya | İşlem | Tek Sorumluluk |
|---|---|---|
| `skills/sinema-studyo/scripts/_kod_manifest.py` | Oluştur | Yerleşik 6 şablon + `03_previz/kod/templates/*/manifest.json` tarayıcısı ve şema doğrulayıcısı |
| `skills/sinema-studyo/tests/test_kod_manifest.py` | Oluştur | Yerleşik şablonlar, özel manifest keşfi ve bozuk manifest toleransı testleri |
| `gui/backend/kod_sablon.py` & `gui/backend/routes/shoot.py` | Değiştir | `GET /api/kod/sablonlar` ucu ve `GET /api/projects/{slug}/shots/{shot_id}/kod-onizleme` HTML ucu |
| `skills/sinema-studyo/scripts/kod.py` | Değiştir | Offline `gsap.min.js` enjeksiyonu + `beatPulse`/`spring` yardımcıları + `veri_tur` (`bar|cizgi|kpi|zaman`) + `postMessage` seek dinleyicisi |
| `skills/sinema-studyo/tests/test_kod.py` | Değiştir | GSAP offline/fallback, `veri_tur` 4 alt tür + 1 nokta koruması, `postMessage` seek testleri |
| `gui/frontend/src/components/actions/KodCanliOnizleme.tsx` | Oluştur | `sandbox="allow-scripts"` canlı `<iframe>` + kare sürgüsü (`0..frames-1`) + oynat/duraklat |
| `gui/frontend/src/components/actions/KodCanliOnizleme.test.tsx` | Oluştur | Sandbox özniteliği, sürgü değişiminde `postMessage({ type: 'seek', frame })` doğrulaması |
| `gui/frontend/src/components/ShotDetail.tsx` & `ShotEngineControls.tsx` | Değiştir | `engine === 'kod'` için `KodCanliOnizleme` yerleşimi + 2D şablonlarda `seviye` (`1080p/1440p/4k`) ve `fps` (`24/30/60`) seçicisi |

---

### Task 1: Dinamik Şablon Manifest Kayıt Defteri (`_kod_manifest.py` + `GET /api/kod/sablonlar`)

**Files:**
- Create: `skills/sinema-studyo/scripts/_kod_manifest.py`
- Modify: `gui/backend/kod_sablon.py`, `gui/backend/routes/shoot.py`
- Test: `skills/sinema-studyo/tests/test_kod_manifest.py`

**Interfaces:**
- Produces: `sablonlari_listele(film_dir: Path | None = None) -> list[dict]` (`id`, `ad`, `kategori` [`2d|3d`], `gpu` [`bool`], `kaynak` [`yerlesik|proje`], `aciklama`) ve `GET /api/kod/sablonlar?slug=...`

- [ ] **Step 1: Write failing tests** in `skills/sinema-studyo/tests/test_kod_manifest.py`:
  - `test_yerlesik_sablonlar_eksiksiz_ve_gpu_bayrakli`: 6 yerleşik şablon döner; `mimari` ve `sahne3d` `gpu=True`, diğer 4'ü `gpu=False`.
  - `test_proje_ozel_manifest_kesfi_ve_bozuk_manifest_atlama`: `03_previz/kod/templates/harita/manifest.json` geçerliyse listeye `kaynak="proje"` olarak eklenir; `bozuk/manifest.json` hata fırlatmadan atlanır.
- [ ] **Step 2: Run test** (`pytest skills/sinema-studyo/tests/test_kod_manifest.py -v`) → FAIL.
- [ ] **Step 3: Implement** `_kod_manifest.py`, `kod_sablon.py::sablon_katalogu(film_dir)` ve `GET /api/kod/sablonlar` route'u.
- [ ] **Step 4: Run tests + ruff** → PASS.
- [ ] **Step 5: Commit** (`feat(kod): dinamik sablon manifest kayit defteri ve /api/kod/sablonlar ucu`).

---

### Task 2: Offline `GSAP` + Deterministik Spring & `beatPulse` Çekirdeği (`kod.py`)

**Files:**
- Modify: `skills/sinema-studyo/scripts/kod.py`
- Test: `skills/sinema-studyo/tests/test_kod.py`

**Interfaces:**
- Produces: `gsap_kaynak_oku() -> str` (yerel `node_modules/gsap/dist/gsap.min.js`, yoksa `""`), HTML içinde `springProgress(p, stiffness, damping)` ve `beatPulse(t, beats)` yardımcıları, `window.addEventListener('message', ...)` deterministik `seek` köprüsü.

- [ ] **Step 1: Write failing tests** in `skills/sinema-studyo/tests/test_kod.py`:
  - `test_html_uret_embeds_local_gsap_and_falls_back_cleanly`: yerel `gsap.min.js` varken HTML içine gömülür; `monkeypatch` ile yok sayıldığında hata vermeden `springProgress` ve `beatPulse` ile HTML üretir.
  - `test_html_uret_contains_postmessage_seek_listener`: üretilen HTML `e.data.type === 'seek'` ile `drawFrame(i)` çağırır.
- [ ] **Step 2: Run test** → FAIL.
- [ ] **Step 3: Implement** `gsap_kaynak_oku()`, `/*__SINEMA_GSAP__*/` enjeksiyonu, `springProgress`, `beatPulse` ve `postMessage` seek dinleyicisi.
- [ ] **Step 4: Run tests + ruff** → PASS.
- [ ] **Step 5: Commit** (`feat(kod): offline GSAP, spring/beatPulse cekirdegi ve postMessage seek`).

---

### Task 3: `veri` Şablonu 4 Grafik Alt Türü (`bar`, `cizgi`, `kpi`, `zaman`)

**Files:**
- Modify: `skills/sinema-studyo/scripts/kod.py`, `gui/backend/editors/shots.py`
- Test: `skills/sinema-studyo/tests/test_kod.py`

**Interfaces:**
- Consumes: `shot["veri"]`, `shot["veri_tur"]` (`"bar" | "cizgi" | "kpi" | "zaman"`, varsayılan `"bar"`)
- Produces: `CFG["veri_tur"]` ve Canvas 2D içinde 4 deterministik çizim fonksiyonu (0 veya 1 veri noktasında `NaN`/bölme-sıfır korumalı).

- [ ] **Step 1: Write failing tests** in `skills/sinema-studyo/tests/test_kod.py`:
  - `test_veri_tur_variants_and_invalid_fallback`: `bar/cizgi/kpi/zaman` değerleri `CFG.veri_tur`'a geçer; geçersiz değer `"bar"`a düşer; 1 noktalı `cizgi` şablonu geçerli HTML üretir.
- [ ] **Step 2: Run test** → FAIL.
- [ ] **Step 3: Implement** `_veri_tur_coz(shot)` ve `drawVeriCizgi`, `drawVeriKpi`, `drawVeriZaman` çizim dalları + `editors/shots.py`'de `veri` / `veri_tur` saklama.
- [ ] **Step 4: Run tests + ruff** → PASS.
- [ ] **Step 5: Commit** (`feat(kod): veri sablonuna cizgi, kpi ve zaman cizelgesi alt turleri ekle`).

---

### Task 4: GUI Canlı Etkileşimli `<iframe>` + Kare Sürgüsü (`KodCanliOnizleme`)

**Files:**
- Modify: `gui/backend/routes/shoot.py` (`GET /api/projects/{slug}/shots/{shot_id}/kod-onizleme`)
- Create: `gui/frontend/src/components/actions/KodCanliOnizleme.tsx`
- Create: `gui/frontend/src/components/actions/KodCanliOnizleme.test.tsx`
- Modify: `gui/frontend/src/components/ShotDetail.tsx`
- Test: `gui/backend/tests/test_kod_gpu_lock.py` (veya `test_kod_onizleme.py`), `KodCanliOnizleme.test.tsx`

**Interfaces:**
- Produces: `GET /api/projects/{slug}/shots/{shot_id}/kod-onizleme` (`text/html; charset=utf-8`, `kod.html_uret` çıktısı), `<KodCanliOnizleme slug shotId durationS fps />` (`iframe sandbox="allow-scripts"`, kare sürgüsü `0..frames-1`, `Oynat/Duraklat`).

- [ ] **Step 1: Write failing tests**:
  - Backend: `GET /api/projects/{slug}/shots/{shot_id}/kod-onizleme` geçerli planda `200 text/html`, bilinmeyen planda `404` döner.
  - Frontend (`KodCanliOnizleme.test.tsx`): `iframe` `sandbox="allow-scripts"` taşır (`allow-same-origin` içermez); sürgü `12`'ye çekildiğinde `iframe.contentWindow.postMessage({ type: 'seek', frame: 12 }, '*')` çağrılır.
- [ ] **Step 2: Run tests** → FAIL.
- [ ] **Step 3: Implement** backend preview route + `KodCanliOnizleme.tsx` + `ShotDetail.tsx` bağlantısı (`shot.engine === 'kod'` iken açılır canlı önizleme).
- [ ] **Step 4: Run pytest + vitest + tsc + ruff** → PASS.
- [ ] **Step 5: Commit** (`feat(gui): Kod ile uret icin canli iframe onizleme ve kare surgusu`).

---

### Task 5: 2D Şablonlarda GUI `4K` / `FPS` Kontrolü + Ekosistem Karar Notu

**Files:**
- Modify: `gui/frontend/src/components/actions/ShotEngineControls.tsx`
- Test: `gui/frontend/src/components/actions/ShotEngineControls.test.tsx` (veya mevcut ilgili test)

**Interfaces:**
- Consumes: `POST /api/projects/{slug}/kod/render` (`seviye: '1080p' | '1440p' | '4k'`, `fps: 24 | 30 | 60`)
- Produces: 2D şablonlarda da görünür çözünürlük ve FPS seçicisi.

- [ ] **Step 1: Write failing test**: `kodSablon="veri"` seçiliyken `seviye` (`1080p/1440p/4k`) ve `fps` (`24/30/60`) seçicileri render edilir ve `POST /kod/render` gövdesine iletilir.
- [ ] **Step 2: Run test** → FAIL.
- [ ] **Step 3: Implement** `ShotEngineControls.tsx` içinde 2D + 3D ortak kalite/FPS seçicisi.
- [ ] **Step 4: Run vitest + tsc + `npm run build`** → PASS.
- [ ] **Step 5: Commit** (`feat(gui): 2D kod sablonlarina 1080p/1440p/4K ve FPS secicisi ekle`).
