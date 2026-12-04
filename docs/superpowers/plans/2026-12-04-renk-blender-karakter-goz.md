# Renk → Blender → Karakter sayfası → Göz kartı → Toparlama: Ana Plan

> **For agentic workers:** Her faz kendi alt planını (`docs/superpowers/plans/2026-12-04-faz-<harf>-<ad>.md`) yazar, sonra TDD ile uygular. Her fazda iş bitince bağımsız bir inceleme yapılır, bulgular tek bir düzeltme dalgasında kapanır. Ardından faz main'e `--no-ff` ile birleştirilir ve sıradaki faz başlar.

**Yetki:** Hazar 2026-12-04'te bu dizinin tamamını onayladı ve ara onay istemedi. Paket içi kararları denetleyen (Claude) verir ve her kararı defter dosyasına yazar.

**Hedef:** Sırayla şunlar yapılacak:
- Renk katmanı stüdyo içinde çalışır hale gelir.
- Seçili Blender betikleri tek hatta bağlanır.
- Karakter önizlemeleri sabit bir karakter sayfası düzeniyle üretilir.
- Pilotun göz denetiminde durması bir karar kartına dönüşür.
- Paket 3 ve 4'ten ertelenen küçük işler kapanır.

## Genel Kısıtlar (her fazda geçerli)
- **Dallar:** Her faz için `feat/faz-<harf>-<ad>` dalı açılır; FilmFactory'de ve gerekiyorsa SPA'da (`codex-gui-spa`, iç içe depo), main'den. Faz bitince iki depoda da main'e `--no-ff` ile birleştirilir. Push yok.
- **Tek hat:** Üretim yalnız `skills/sinema-studyo/scripts/sinema.py` alt komutlarıyla yapılır. Arka uç rotaları `runner.start_job` ile `sinema.py` çağırır. Tek seferlik betik yazılmaz. Python ortamı `vendor/videoturko/.venv/bin/python`.
- **Ürün kuralları:**
  - Ajan film onayı yazmaz ve not uydurmaz. `--kapi-atla` kullanılmaz. `h3_lisans_kabul` ve `remotion_lisans_kabul` asla otomatik geçmez.
  - Kalıcı silme yok. Karar düğmelerine ajan basmaz.
- **Kaynak temiz:** Kaynak her zaman temiz kalır (`LOOK=0`). Temiz master her zaman üretilir ve korunur. Renk yalnız `07_renk/` katmanında durur.
- **GPU:** Gerçek GPU üretimi (H3, 4K yükseltme, FLUX, Blender render) koşturulmaz. Testler sahte (mock) ya da dry-run kullanır. Testler canlı film verisine dokunmaz (`codex-gui-spa/.runtime/filmler`, gerçek `Filmler/`).
- **Sunucular:**
  - 8742'ye dokunulmaz.
  - 8756 faz sonunda yeniden başlatılabilir; preview_start'ın açtığı 8756 sekmesi kapatılır.
  - Canlı kontrol 5182'de yalnız okuma ile yapılır: pencereler açılır, Vazgeç ile kapatılır.
- **Komutlar:**
  - SPA'da `pnpm tsc --noEmit` ve `pnpm vitest run`. `pnpm run build` ve `pnpm typecheck` yok.
  - Arka uç: `vendor/videoturko/.venv/bin/python -m pytest gui/backend/tests -q`. Bilinen tek hata `test_onyuz_sozlesmesi`; yeni rota eklenince SPA çağıranı da eklenmeli, yeni hata çıkmamalı.
  - Skill: `vendor/videoturko/.venv/bin/python -m pytest skills/sinema-studyo/tests -q`.
- **SPA proxy:** Yeni rota, onu kullanan bileşenle aynı görevde `lib/proxy-policy.ts`'ye eklenir. Gövde ya da sorgu taşıyan her yazma ucunun dar bir doğrulayıcısı olur; anahtar denetimi `Object.hasOwn` ile yapılır. Bilinmeyen anahtar 422 alır ve arka uca gitmez. Yazma eylemleri `ConfirmDialog`'dan geçer. Hata pencerede görünür ve pencere açık kalır.
- **Metin ve kod:**
  - Türkçe; "adeta", "büyüleyici" ve uzun tire yok.
  - Yeni dosya 400 satırı geçmez. `components/story.tsx` büyümez.
  - `git add` yalnız adı verilen dosyalarla yapılır. Commit sonu `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
  - `.env` ve anahtar commit'lenmez. `git reset --hard` ve `git clean -fd` yok.

---

## Faz A: Renk paketi

**Keşif:** `/private/tmp/claude-501/s/444991379489/scratchpad/sb/renk/survey.md` (mevcut kodun dosya:satır dökümü).

**Politika:** `AGENTS.md` §3 ve `CLAUDE.md` §3:
- Kaynak temiz kalır, renk ayrı katmanda durur.
- Varsayılan teslim iç renkli master'dır. DaVinci seçmelidir: temiz master ile aynı LUT'lar birlikte aktarılır.

**Kararlar (denetleyen):**
1. **Tek renk dosyası `07_renk/grade.json`.**
   - Şema: `{"kaynak": "otomatik|yonetmen", "teslim": "ic|davinci", "default": {...}, "scenes": {"<no>": {...}}, "shots": {"<shot_id>": {...}}}`.
   - Her öğe şu alanları taşır: `lut` (`07_renk/luts/` altında, film-göreli `.cube`), `strength` (0..1) ve isteğe bağlı `extra`.
   - `01_bible/renk_mirasi.json` bu pakette yazılmaz, rapor aracı olarak kalır. CDL yok; DaVinci'ye LUT gider.
2. **`extra` serbest ffmpeg metni değil.** Doğrulama tek yerde yapılır (`_renk.py`): yalnız `eq=` (contrast, brightness, saturation, gamma) ve `colorbalance=` (rs, gs, bs, rm, gm, bm, rh, gh, bh) kabul edilir, sayısal değer ve sınırlarla. Bu biçim `color.py match` çıktısını kapsar. Başka her şey reddedilir. LUT yolu `07_renk/luts/` dışına çıkamaz (`..` ve mutlak yol yok).
3. **Güç (strength) LUT'a gömülür.** `_renk.karisik_lut(film, lut, strength)`, LUT'u özdeşlikle karıştırıp `07_renk/luts/.onbellek/<ad>_s<NNN>.cube` dosyasını üretir. Böylece kurguda her klibe tek `lut3d` filtresi yeter; etiket çakışması olmaz.
4. **Look DNA'dan başlangıç LUT'u (deterministik, AI yok).**
   - `referans_etiket` → hazır ayar eşlemesi:
     - barok_chiaroscuro → overcast_drama
     - siirsel_uzun_plan → filmic_soft
     - dogal_el_kamerasi → neutral
     - simetrik_mimari → filmic_soft
     - yuksek_kinetik → music_video_punch
     - belgesel_gozlemci → neutral
   - Etiket yoksa `continuity.grade_lock` içinde "neutral/natural/nötr" geçiyorsa neutral, yoksa filmic_soft kullanılır.
   - `isik_profili.sicaklik_tanim` içinde sıcak/warm geçiyorsa temp +0.04, soğuk/cool geçiyorsa −0.04 eklenir.
   - `kontrast_duzeyi` yüksek/high ise contrast +0.08, düşük/low ise −0.08.
   - Varsayılan güç 0.8. Çıktı `07_renk/luts/baslangic.cube` ve grade.json `default`.
   - Mevcut `default` yalnız `--yeniden` ile ezilir.
5. **İç renkli master, temiz master'dan sonra ikinci kurgu geçişi olarak üretilir.**
   - `kurgu_cikar.py --surum master --renk` her klibe çözülmüş LUT'u (default < sahne < plan) ve `extra`'yı `format=` öncesine ekler.
   - Dosya adında `_LOOK0` yerine `_RENK` olur. Temiz master dokunulmadan kalır.
   - grade.json yoksa ya da hiç LUT içermiyorsa açık hata verir: "Renk katmanı boş: önce Renk ekranında LUT seçin."
6. **Pilot (tek motor kuralı).** `oto.py _durak3_plan`:
   - grade.json yoksa master'dan önce `renk baslangic --yaz` adımını ekler (`kaynak: otomatik`).
   - Temiz master'dan sonra `teslim == "ic"` ise `renk_master` adımını ekler; QC iç renkli dosyada yapılır.
   - `teslim == "davinci"` ise `renk davinci-paket` adımını ekler.
7. **CLI (`color.py`, `sinema.py renk`).** Yeni alt komutlar:
   - `baslangic <film> [--yaz] [--yeniden]` (yazmadan önizleme JSON'u basar).
   - `ayarla <film> --hedef default|sahne:N|plan:ID [--lut] [--strength] [--extra] [--sil]`.
   - `teslim <film> ic|davinci`.
   - `davinci-paket <film>`: `08_teslim/davinci/` altına LUT'lar, grade.json ve plan→LUT tablosu (`renk_haritasi.csv`) konur.
   - Ayrıca `match` komutuna `--film F --plan ID --yaz` eklenir. `scopes` komutuna `--film F`; bu durumda çıktı `07_renk/scopes/<ad>.png` olur.
8. **Arka uç `gui/backend/routes/renk.py`.**
   - `GET /projects/{slug}/renk`: grade, LUT listesi, hazır ayarlar ve başlangıç önerisi.
   - `PUT /projects/{slug}/renk`: aynı doğrulamayla tam grade yazılır, `.bak` alınır.
   - `POST /renk/baslangic {yeniden}`.
   - `POST /renk/scopes {take, at}`: PNG yolu döner.
   - `POST /renk/esle {referans_take, plan, yaz}`.
   - `POST /renk/onizleme {}`: `color.py grade` işi başlatır; CPU işidir.
   - `POST /renk/davinci-paket`.
   - `POST /master/conform` gövdesine `renk: "ic"|"temiz"` (varsayılan temiz) eklenir.
   - Hepsinin testi yazılır.
9. **SPA.**
   - Yeni aşama `renk` ("Renk"), `kurgu` ile `ses` arasına girer: `stageList`, `byStage`, `production.tsx` ve `workspace.tsx stageByNumber` güncellenir, aşama sayısı testleri düzeltilir.
   - Yeni bileşen `components/color-grade.tsx`, şunları içerir:
     - Varsayılan/sahne/plan satırları.
     - LUT seçimi ve güç kaydırıcısı.
     - Ayar alanları: kontrast, parlaklık, doygunluk. Arayüz `extra`'yı bu alanlardan kurar; ham metin girişi yok.
     - "Look DNA'dan başlat" (üzerine yazacaksa onay penceresi).
     - Kayıt.
   - İkinci bileşen `components/color-scopes.tsx`: skop görüntüsü, plan eşleştirme ve önizleme işi.
   - Teslim seçimi: Renk ekranında "İç renkli (varsayılan) / DaVinci için temiz + LUT".
   - `master-tools.tsx`: `LOOK_LINE` metni yeni politikaya göre değişir; conform penceresine renk seçimi eklenir.
10. **Belgeler.** Yeni politika şu dosyalara yazılır: `SKILL.md`, `references/kurgu-renk-teslim.md` §4, `references/renk-bilimi.md`, `ogrenilenler.md` (yeni ders) ve `docs/SEBEP-SONUC-GUNLUGU.md`. "Renk yalnız DaVinci'de" ifadesi kalkar.

**İnceleme odağı (A):**
- Bozuk ya da eksik grade.json 500 vermez, anlaşılır 4xx/hata döner.
- `lut: "../../x.cube"` ve `extra: "drawtext=..."` reddedilir.
- Geçişli (xfade) kurguda iç renkli master'da her klip kendi LUT'unu alır.
- Kayıtlı olmayan `shot_id` uyarıdır, çökme değildir.
- Temiz master'ın içeriği ve adı değişmez.

## Faz B: Blender paketi
**Kaynak:**
- https://github.com/EL4CTEO/blender-skills (MIT). Sabit bir commit klonlanır, dosyalar okunduktan sonra alınır.
- Hafıza kararı: global kurulum yok. Seçili betikler `skills/sinema-studyo/vendor/blender-skills/` altına MIT bildirimi ve kaynak commit'iyle alınır.

**Gruplar:**
1. asset-qa: qa_check, review_shots.
2. time-of-day (scene_mood) ve weather-fx.
3. environment-kits, lighting-lookdev, simulation (yalnız işe yarayan kısımlar).
4. clothing/hair/facial/rigging: yalnız Faz C'nin karakter sayfası için gerekenler.

Oyun, export, addon ve NPR alınmaz.

**Bağlantı:**
- `blender_kopru.py` ve `sinema.py blender qa|atmosfer|hava` üzerinden çağrılır.
- GPU/render işleri dry-run ve token akışıyla yürür.
- `scene_mood` grade'i render'a basılmaz; Faz A'nın grade.json katmanına (`scenes`) öneri olarak yazılır.
- Testler Blender'ı çalıştırmaz: betik içe aktarımı, argüman kurulumu ve dry-run.
- SPA'da Storyboard ya da Çekim ekranında QA, atmosfer ve hava eylemleri (dry-run önizleme + onay penceresi) eklenir.

## Faz C: Karakter sayfası
**Kural seti:** `docs/superpowers/referans/karakter-sayfasi-ornek.webp`.
- Üst sıra: 4 tam boy görünüm (önden, 3/4, profil, arkadan).
- Alt sıra: 6 detay paneli (yüz yakın, göz makro, yüz profil, eller iki taraf, taşınan prop, ayakkabı).
- Düz gri fon, aynı ışık, birebir aynı kostüm.

**Uygulama:**
- `gorsel karakter` ve kadro önizleme yolu bu düzeni üretecek promptlar ve yerleşim kurar. FLUX çağrısı testte sahte olur.
- Paneller `continuity.json` kimliğine bağlanır.
- Mevcut tek kare referans geri uyumlu kalır.
- Faz B'nin karakter betikleri (varsa) 3B yolunda kullanılır.
- SPA'da kadro kartında sayfa görünümü olur.

## Faz D: Göz denetimi → keyframe karar kartı
**Sorun (hafıza):** Pilot FLUX keyframe'e kadar gidiyor ama göz denetiminin sert kapısında duruyor. Panelde hata olarak görünüyor. Kişi sayacı yanlış pozitif veriyor (beklenen 0, bulunan 1).

**Uygulama:**
- Göz denetimi sonucu pilot karar kuyruğuna `keyframes` kararı olarak girer: yeniden üret, bölgesel düzelt, kabul et. Kabul yalnız yönetmen düğmesiyle olur.
- `pilot-decision.tsx`'te özel kart gösterilir.
- Kişi sayacının "beklenen 0" durumu incelenir. Yanlış pozitif azaltılır, ama sert kapı kaldırılmaz.

## Faz E: Toparlama
Paket 3 final-review ve Paket 4 E-1…E-6'dan ertelenenler:
- 413 eşleme.
- ftyp'nin HEIC/M4A'yı geçirmesi.
- Film değişince geri alma geçmişinin sıfırlanmaması.
- gecis_sn yuvarlama.
- hasCues sabiti.
- İki ayrı hata gösterme yolu.
- Sıra değişince onay bayatlığı uyarısının olmaması.
- Toplu terfi sayısı.
- Pilot beklerken tum_proje temizliği.
- Film değişince sonuç notunun kalması.
- Kontroller'in taslak yerine kayıtlı senaryoyu göstermesi.
- Bellek devrinin take'ler varken de boşaltması.
- Kırmızı take'in "hata" diye kaydedilmesi.

Kaynaklar: `/private/tmp/claude-501/s/444991379489/scratchpad/sb/p3/final-review.md` ve `.../sb/p4/final-review.md`.

## Kapanış
Her fazdan sonra:
- `bash scripts/skills-sync.sh` (skill değiştiyse).
- Hafıza güncellemesi (`envanter-paketleri-ilerleme`, `renk-iki-katman`, `blender-skills-paketi`, `karakter-sayfasi-kural-seti`, `hedef-tek-tus-otomatik-uretim`).

En sonda Hazar'a gerçek proje testi için özet verilir: ne eklendi, nasıl denenir, ne denenmedi.
