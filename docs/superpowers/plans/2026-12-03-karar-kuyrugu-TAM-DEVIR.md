# Karar Kuyruğu ve Yeni Ön Yüz: Tam Devir Notu (03.12.2026)

**Yeni oturum için ilk cümle:** "FilmFactory-wt/karar-kuyrugu worktree'sinde `docs/superpowers/plans/2026-12-03-karar-kuyrugu-TAM-DEVIR.md` dosyasını oku; lokal önizlemede kontrol edip `main`e alma / build kararını birlikte verelim."

---

## 1. Depo, Dal ve İzolasyon Durumu

| Alan | Değer |
|---|---|
| **Worktree yolu** | `/Users/hazarvolgaekiz/dev/shared/FilmFactory-wt/karar-kuyrugu` |
| **Dal (branch)** | `claude/karar-kuyrugu-yeni-on-yuz` |
| **Taban commit** | `dd98f84` |
| **Son kod commiti** | `9e193e7` (`feat(gui): 12 uretim ekraninin tamami yeni tasarima baglandi`) — bu devir notu bir sonraki commit olarak eklendi |
| **Push durumu** | **YOK** (yalnızca lokal worktree dalında) |
| **Eski ön yüz (`index.html`, eski `src/`)** | **DOKUNULMADI** — eski Studio arayüzü %100 korunuyor. Yeni arayüz tamamen ayrı `gui/frontend/karar.html` + `gui/frontend/vite.karar.config.ts` + `gui/frontend/src/karar/` altında yaşar. |
| **Dokunulmayanlar** | Ana depo (`/Users/hazarvolgaekiz/dev/shared/FilmFactory`), `main` dalı, canlı `8742` sunucusu, `npm run build` (`dist/`), gerçek `Filmler/` klasörü. |

---

## 2. Kronolojik Yapılanlar ve Commit Listesi (`dd98f84..9e193e7`)

### Plan A — Backend & Skill Çekirdeği (Görev 1–7)
- `8b076c1` — `docs: karar kuyrugu tasarim belgesi, prototip ve uygulama planlari`
- `4be7bb3` — `feat(sinema-studyo): karar kuyrugu saf karar fonksiyonu` (`_kuyruk.py`)
- `0b3292d` — `feat(sinema-studyo): pilot.json kaydi ve olaylari` (`_pilot_kayit.py`)
- `f65ed5a` — `fix(sinema-studyo): geri_sar yalniz hedeften sonraki karar adimlarini sora ekler`
- `cd48c11` — `chore(sinema-studyo): kullanilmayan degisken silindi`
- `b0979be` — `feat(sinema-studyo): pilot uretici koprusu ve master teslim codec secimi` (`_pilot_uretici.py`, `kurgu_cikar.py`)
- `cdb2659` — `fix(sinema-studyo): ProRes teslim Rec.709 kapisinda, onizleme masteri filmin en-boyunda`
- `a349ae4` — `docs: karar kuyrugu devir notu (Plan A gorev 4'te durdu)` (eski ara devir notu; korunur)
- `667f7e1` — `feat(sinema-studyo): sinema.py pilot alt komutu (karar kuyrugu)` (`pilot.py`, `sinema.py`, `_adim_durumu.py`)
- `fd35fac` — `feat(sinema-studyo): motor_secimi, animatik ve k3 icin kaynak`
- `209fe3d` — `feat(gui): pilot durum ve olay uclari` (`gui/backend/routes/pilot.py`: `GET /pilot`, `POST /pilot/olay`)
- `b04a3bb` — `test(sinema-studyo): karar kuyrugu uctan uca` (`test_pilot_uctan_uca.py`)

### Plan B — Yeni Ön Yüz (Karar Odası, Görev 1–8)
- `66a2834` — `feat(gui): karar odasi giris noktasi ve tema` (`karar.html`, `vite.karar.config.ts`, `main.tsx`, `tema.css`)
- `4ca70c9` — `feat(gui): karar odasi api istemcisi ve usePilot` (`api.ts`, `usePilot.ts`)
- `bf34db6` — `feat(gui): ekran seridi, sakin durum, uyari cekmecesi` (`EkranSeridi.tsx`, `SakinDurum.tsx`, `UyariCekmecesi.tsx`, `ekranlar.ts`)
- `c882805` — `feat(gui): sinopsis karar ekrani` (`SinopsisKarari.tsx`)
- `34b18d1` — `feat(gui): master onizleme ve teslim formati karari` (`MasterKarari.tsx`)
- `db2479c` — `fix(gui): gercek backend adim durumlari ve ic ice master olcumu`
- `2a9e397` — `feat(gui): secim ve onay karar ekranlari` (`SecimKarari.tsx`, `SecimKartlari.tsx`, `OnayKarari.tsx`)
- `4d10b9f` — `feat(gui): karar odasi akisi, gecmis ekran ve hata ekrani` (`KararOdasi.tsx`, `GecmisEkran.tsx`, `HataEkrani.tsx`)

### Kalite, Düzeltmeler ve Tam Stüdyo İşlev Aktarımı
- `2e6ca39` — `fix(gui): pilot devam 409 hatasi ve vite karar proxy`
- `89bcc78` — `style(gui): tema.css Hallmark sloplint temizligi` (0 FAIL, 0 REFLEX, 0 WARN)
- `2d72704` — `fix(sinema-studyo): karar kuyrugu T1-T3 son duzeltmeleri` (DEVIR.md'deki T1–T3 bulguları temizlendi)
- `b6d04dd` — `feat(gui): karar odasi bos giriste mevcut projeleri listeler`
- `5a88f4d` — `feat(pilot): otomatik-yonetmen kip secimi ve sinopsis yeniden yazma` (`kip_sec` olayı ile tek tuşla Otomatik ↔ Yönetmen geçişi)
- `68e40a6` — `feat(gui): pano, projeler, kurulum ekranlari ve kip secici` (`PanoEkrani.tsx`, `ProjelerEkrani.tsx`, `ProjeTemizleDialog.tsx`, `KurulumEkrani.tsx`)
- `871eb81` — `feat(gui): proje varsayilan calisma alani ve istege bagli pilot kontrolu`:
  - Proje açıldığında (`?film=<slug>`) `pilot.durum === 'bosta'` veya `'duraklatildi'` iken pilot başlatma duvarı yerine doğrudan **`ProjeCalismaAlani.tsx`** açılır.
  - Üst çubukta isteğe bağlı **`PilotKontrolu`** (`Otomatik` / `Yönetmen` kip seçici + `Pilotu başlat` / `Duraklat` / `Devam et` / `Durdur` / `Pilotu durdur`).
  - `ProjelerEkrani` ve `PanoEkrani` kartlarında proje açma butonu **"Projeyi aç"** oldu; yeni film oluşturma pilotu kendiliğinden başlatmadan Başlangıç (Brief) çalışma alanını açar.
- `9e193e7` — `feat(gui): 12 uretim ekraninin tamami yeni tasarima baglandi`:
  - `gui/frontend/src/karar/ekranlar/` altında 11 tam işlevli üretim ekranı + 11 test dosyası (toplam 22 dosya) eklendi ve `ProjeCalismaAlani.tsx` içine bağlandı:
    1. **Başlangıç** (`BriefCalismaFormu` — `GET/PUT /brief`, `PUT /brief/anlatim`, territory, H3 lisans)
    2. **Hikâye** (`HikayeEkrani.tsx` — Anlatım, Sinopsis, Senaryo, Sekanslar)
    3. **Look** (`LookEkrani.tsx` — Look DNA renk paleti, ışık, lens, doku, kilitleme)
    4. **Kimlikler** (`KimliklerEkrani.tsx` — Continuity & Cast: Karakter/Mekân/Nesne/Işık, önizleme ve kilit)
    5. **Storyboard** (`StoryboardEkrani.tsx` — Plan listesi, kamera/lens, keyframe üretimi, Kilit 1)
    6. **Animatik** (`AnimatikEkrani.tsx` — Zaman çizelgesi, animatik üretim ve `<video>` önizleme)
    7. **Çekim** (`CekimEkrani.tsx` — Motor seçimi, kuyruk, çekim başlatma, Blender durumu)
    8. **Dailies** (`DailiesEkrani.tsx` — Plan başına take karşılaştırma, `<video>` oynatma, yıldız/seçim)
    9. **Kurgu** (`KurguEkrani.tsx` — Kaba/kinetik kurgu, pickup, Kilit 2 Picture Lock)
    10. **Skor ve ses** (`SkorSesEkrani.tsx` — Müzik adayları `<audio>`, tema onayı, SFX/VO/stem, `-14 LUFS` miks)
    11. **Master** (`MasterEkrani.tsx` — Master önizleme, 4K upscale/conform, codec/çözünürlük, QC)
    12. **Teslim** (`TeslimEkrani.tsx` — Kapılar, lisans raporu, altyazı, Sosyal Merkez hazırlık)
  - `EkranSeridi.tsx`: `serbestGezinme` prop'u eklendi; elle çalışma modunda (`bosta` / `duraklatildi`) kullanıcı 1..12 tüm ekranlara anında tıklayıp geçebilir (pilot çalışırken mevcut gelecek-ekran kilidi korunur).
  - `test_onyuz_sozlesmesi.py`: `istekJson` / `jsonIstek` yardımcıları `GET_VARSAYILAN` kümesine eklendi ve artık `CekimEkrani` tarafından çağrılan `GET /api/projects/{slug}/blender/status` `ARAYUZSUZ_ROTALAR`'dan kaldırıldı.

---

## 3. Gerçek Doğrulama Sonuçları

Tüm kontroller `9e193e7` üzerinde çalıştırıldı ve geçti:

| Kontrol | Komut | Sonuç |
|---|---|---|
| **Vitest (Yeni Ön Yüz)** | `cd gui/frontend && npx vitest run src/karar` | **22/22 dosya, 72/72 test PASS** |
| **TypeScript** | `cd gui/frontend && npx tsc -b --noEmit` | **PASS (0 hata)** |
| **Ön Yüz ↔ Arka Uç Sözleşmesi** | `.../python -m pytest gui/backend/tests/test_onyuz_sozlesmesi.py -q` | **9/9 PASS** |
| **Backend & Skill Pytest** | `.../python -m pytest gui/backend/tests/test_pilot_route.py gui/backend/tests/test_onyuz_sozlesmesi.py skills/sinema-studyo/tests/test_kuyruk.py skills/sinema-studyo/tests/test_pilot_kayit.py skills/sinema-studyo/tests/test_pilot_uretici.py skills/sinema-studyo/tests/test_pilot.py skills/sinema-studyo/tests/test_pilot_uctan_uca.py skills/sinema-studyo/tests/test_kurgu_codec.py skills/sinema-studyo/tests/test_tanimsiz_adimlar.py -q` | **150/150 PASS** |
| **Hallmark CSS Sloplint** | `node ~/.claude/skills/hallmark/scripts/sloplint.mjs gui/frontend/src/karar/tema.css --scope app` | **0 FAIL, 0 REFLEX, 0 WARN** |
| **Eski Ön Yüz Koruma** | `git diff --stat dd98f84..9e193e7` | Eski `gui/frontend/src/` (harici `karar/`) ve `index.html` dosyalarında **0 değişiklik** |

> **Canlı tarayıcı doğrulaması notu:** Lokal önizleme sunucuları (`8746` backend + `5176` Vite) üzerinden `http://127.0.0.1:5176/karar.html` adresinde Pano, Projeler, Kurulum ve proje çalışma alanı açılışı doğrulandı.

---

## 4. Lokal Önizleme Nasıl Açılır?

Worktree'de ayrı bir `node_modules` kurulumu yapılmadı; `gui/frontend/node_modules` ana deponun `/Users/hazarvolgaekiz/dev/shared/FilmFactory/gui/frontend/node_modules` klasörüne **symlink** olarak bağlıdır (git'e eklenmez). Python için ana deponun sanal ortamı kullanılır: `/Users/hazarvolgaekiz/dev/shared/FilmFactory/vendor/videoturko/.venv/bin/python`.

1. **İzole Backend (gerçek `Filmler/` klasörüne dokunmadan, örnek/geçici film köküyle port `8746` veya `8745`):**
   ```bash
   cd /Users/hazarvolgaekiz/dev/shared/FilmFactory-wt/karar-kuyrugu
   FILMFACTORY_FILMLER_DIR=/tmp/ff-karar-demo \
     /Users/hazarvolgaekiz/dev/shared/FilmFactory/vendor/videoturko/.venv/bin/python \
     -m uvicorn gui.backend.app:app --host 127.0.0.1 --port 8746
   ```
2. **Yeni Ön Yüz Vite Dev Sunucusu (port `5176`, `/api` → `8746` proxy):**
   ```bash
   cd /Users/hazarvolgaekiz/dev/shared/FilmFactory-wt/karar-kuyrugu/gui/frontend
   KARAR_API_TARGET=http://127.0.0.1:8746 \
     npx vite --config vite.karar.config.ts --host 127.0.0.1 --port 5176
   ```
3. **Tarayıcıda aç:** `http://127.0.0.1:5176/karar.html` (veya doğrudan bir film için `?film=<slug>`).

---

## 5. Bir Sonraki Oturum İçin Açık Kararlar

1. **Gerçek `Filmler/` ile canlı deneme:** Yeni arayüzün (12 ekran + isteğe bağlı Pilot + Pano/Projeler/Kurulum) gerçek bir film klasörü üzerinde salt-okunur / kontrollü denenmesi.
2. **`main` dalına birleştirme:** Dalın (`claude/karar-kuyrugu-yeni-on-yuz`) `main`e merge edilmesi ve gerekiyorsa `git push` kararı.
3. **Üretim derlemesi (`npm run build`) ve giriş noktası:** Yeni arayüzün ayrı `/karar.html` olarak mı yan yana yaşayacağı, yoksa varsayılan Studio girişi (`index.html`) olarak mı derleneceği kararı (mevcut durumda eski tasarım %100 korunuyor).
4. **Worktree temizliği:** `main`e alındıktan sonra `gui/frontend/node_modules` symlink'inin ve `/Users/hazarvolgaekiz/dev/shared/FilmFactory-wt/karar-kuyrugu` worktree'sinin kaldırılması.
