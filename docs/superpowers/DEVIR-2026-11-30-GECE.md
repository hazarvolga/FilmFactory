# Devir notu: 30.11.2026 gece (Claude + Codex ekip oturumu)

> Bu belge, yerelde tutulan ve `.gitignore` ile dışlanan `HANDOFF.md` içindeki **0000aj** bölümünün izlenen kopyasıdır
> (HANDOFF.md'nin tüm geçmişi depoya alınmadı). Ekip iletişimi için bkz. `CODEX-HAT.md`, planlar için `EKIP-PLANI.md`
> ve `DEMO-10SN-PLANI.md`. Üretim verisi (`Filmler/`) depoda izlenmez; onay kayıtları orada, projede durur.
> Güvenlik taraması yapıldı: anahtar, parola, token ya da kişisel e-posta içermez.

## 0000aj. 30.11.2026 GECE (Claude + Codex EKİP OTURUMU): YÖNLENDİRİCİ AKIŞ, PİLOT-BLENDER, ONAY KORUMASI, `demo-10sn` (SABAH DEVAM)

**Yeni oturum için ilk cümle (bu bölüm için):** "HANDOFF.md 0000aj'yi, docs/superpowers/EKIP-PLANI.md ve DEMO-10SN-PLANI.md'yi oku; demo-10sn'de onayların GERÇEK kayıt durumunu doğrula, sonra sabah sırasına geç."

### 1. Commit / push durumu
- Dal `main`, HEAD `bb426f5`. **`origin/main`'in 26 commit önündeyiz, PUSH YAPILMADI** (push kullanıcıdadır; ekip kuralı: commit serbest, push yok).
- Çalışma ağacı temiz; yalnız izlenmeyen 5 önizleme PNG'si var (`docs/superpowers/faz_a_onizlemeler.png`, `faz_a2_onizlemeler.png`, `kf_eski_yeni.png`, `kisi_ab.png`, `olcek_ab.png`): bilerek commitlenmedi, kullanıcı kararı bekliyor (ekle/sil).
- Bu oturumun önemli commit'leri: `02e48a9` akış omurgası · `8a7acf3` rehber şeridi/pilot · `5398531` Brief sadeleşmesi + Ton ve stil sekmesi · `bff7d4a` + `5795a60` D1 (Ton ve stil sinopsisten sonra, kirli durumda onay engeli) · `efff440` Blender plan motoru (resmi seçenek) · `d8f54fb` + `dfdff71` pilot Blender planı (onay özetine bağlı, take doğrulaması) · `cb686eb` onay tuzağı koruması + rehber kararı. Gerisi `docs:` (Codex hattı, plan, demo).
- 8742 sunucusu en son `cb686eb` koduyla yeniden başlatıldı ve açık (boşta, iş yok). Yeni commit'ten sonra yeniden başlatma gerekir (uvicorn `--reload` yok).

### 2. Ekip çalışma düzeni (Claude uygulayıcı, Codex bağımsız inceleyici)
- Dosyalar: `docs/superpowers/EKIP-PLANI.md` (rol, döngü, sınırlar, pano D1..D11), `CODEX-PROJE-BAGLAMI.md` (amaç + tam spektrum), `CODEX-DEVIR-NOTU.md` (ilk açık sorunlar), **`CODEX-HAT.md` (iletişim hattı; mesaj 1..13, yalnız sona eklenir; Codex/kullanıcıya aittir, bu oturumda HANDOFF güncellenirken ona dokunulmadı)**, `DEMO-10SN-PLANI.md` (10 sn demo, kabul ölçütleri, GUI kullanılabilirlik listesi).
- Codex `codex exec -s read-only` ile salt okunur inceleme yaptı; bulgular HAT'ta. Codex D1'i "şartlı kabul" etti (canlı yeniden yükleme ve ayrı giriş yolları kendi tarafında doğrulanacak), `dfdff71` ve `cb686eb` için bağımsız doğrulama bekleniyor.
- Pano: D1 bitti (düzeltmeli) · D2 onay politikası (kullanıcı kararı) · D3 pilot-rehber sırası ve tek sayaç (kısmen: `rehber_karar` ile pilot rehberin kararında durur; sayaç birleşmedi) · D4 RouteTarget · D5 "Senaryodan öner" iki aşamalı + canlı deneme · D6 kaydet adlandırması · D7 Brief alanlarını üretime bağla (yasak, müzik, ses) · D8 kadro davranışı/değer değişimi/sekans kartı arayüzü · D10 demo · D11 GUI kabul raporu.

### 3. `demo-10sn` ve ONAYLARIN GERÇEK KAYIT DURUMU (`Filmler/demo-10sn`; Hazar açtı, yeniden oluşturulmaz)
- **Sinopsis: ONAYLI.** `hikaye.json` `sinopsis.onay = {not: "Evet, sinopsisi onaylıyorum.", kaynak: yonetmen, zaman: 2026-11-30T23:11:03}`. Hazar'ın açık sözüyle `sinema.py hikaye onayla` kaydedildi.
- **Senaryo: KAYITLI DEĞİL.** Son doğrulamada `hikaye.json` `senaryo.durum = taslak`, `onay = null`. Hazar sohbette "onaylandı" dedi ama projeye işlenmiş bir kayıt görmedim. **Sabah ilk iş gerçek kaydı doğrula; kayıt yoksa Hazar'ın sözüyle (`--not "<söz>"`) kaydedilir. Ajan onay uydurmaz.**
- **Ton ve stil: KAYITLI DEĞİL.** `onaylar.json` `onaylar: {}`. Rehber "Kurallar belirlendi, onayınızı bekliyor". Onay yalnız GUI'deki rehber düğmesiyle ("Ton ve stili onayla") yazılır; kaydedilmemiş değişiklik varken düğme engelli.
- Taslak içerik (onaysız): senaryo 2 sahne, 5 + 5 sn (s02 Yaklaşan Kamera, s03 Derinlik Vurgusu; mekân `studio_space`, saat `controlled_lighting`, nesne `geometric_object`). Ton: capture_lock "Slow push-in on the object, followed by a side tracking shot.", grade_lock "Neutral, high-key studio grade.", dönem "Modern studio setting, technical demonstration.", kaçınılacaklar "Hareket bulanıklığı, dikkat dağıtıcı unsurlar"; `audio_default` müziğe izin verecek şekilde düzeltildi; `anatomi` kuralı çıkarıldı (karakter yok). **Açık soru (Hazar):** `bakis_yonu` İngilizce kuralı hâlâ karakter odaklı; onaydan sonra değiştirilirse onay bayatlar.
- Brief: amaç/süre 10 sn/YouTube 16:9/bölge TR/GPU 1 saat/tahmini plan sayısı 2 (GUI formundan, teknik parametre).
- Plan durumu: `shotlist.json` yalnız `film_baslat`'ın şablon planı (`sc01_sh01`, `engine: h3`) içeriyor. **Gerçek planlar senaryo onayından sonra** `hikaye plan-taslagi --yaz` (`_onayli_senaryo` şartı) ile oluşur; üretilen planların `engine` değeri varsayılan h3 olur, **GUI'de "Blender ile üret" ile `blender`a çevrilmeli**; H3 lisansı KABUL EDİLMEZ (`h3_lisans_kabul` kullanıcı kararıdır). Süreler 5 + 5 olmalı.
- Hiç render, çekim, müzik, SFX ya da kurgu çalıştırılmadı. Gerçek Blender kanıtı yalnız geçici filmde (`scratchpad/engine_deneme`): `sahne-kur --plan` 0.6 sn, `cekim --onay` 1 sn plan = 24 kare 5 sn, ffprobe 1280x720/24 fps/24 kare/1.0 sn, kamera `matrix_world` konumu 4.2 birim hareket (dolly in). Pilotun ürettiği argümanlarla.

### 4. Yeni davranışlar (kısa teknik not)
- **Akış:** `skills/sinema-studyo/workflow.json` + `scripts/_akis.py`. Sıra: temel, anlatım, **Ton ve stil**, sahneler, kadro ve mekânlar, senaryo, önizleme/kilit, kapılar. Ham fikirde (anlatim_tur=fikir) sinopsis yazılana kadar "sahneler" Ton ve stil'den önce gelir (`_sinopsis_bekler`/`_sirala`). Açık onay: `00_brief/akis_onay.json`.
- **Blender motoru:** plan `engine` seçenekleri artık `h3 | kod | blender` (`gui/backend/editors/shots.py`, `routes/storyboard.py`, MCP `plan_ayarla`, GUI "Blender ile üret"). Kapılar `!= h3` mantığıyla H3 lisansı istemiyor. Eksik `engine` H3 sayılır (varsayılan).
- **Pilot + Blender (`oto.py`):** `engine=blender` planları için Durak 2'de `sahne-kur --plan` + `cekim ... --motor eevee 1280x720 --onay`. Ağır iş onayı **açık `blender_onay`** (GUI Durak 2 penceresi / `--blender-onay`) ile ve tüm Blender planlarının özetine bağlı yazılır (plan/ayar değişirse bayatlar, başarıyla bitince tüketilir); ikinci düz başlatma onay SAYILMAZ. Take geçerliliği: katman `blender`, kapı RED değil, `hata_sinifi` boş, `04_cekim/takes/<take>.mp4` diskte ve boş değil. Hata → pilot `hata`, `son_hata` GUI'de.
- **Onay tuzağı koruması:** `oto.adim(onayla=True)` tek başına sinopsis/senaryo ONAYLAMAZ; yalnız yönetmen sözü (`not_`, kaynak yonetmen) ya da açık `otomatik_onay` / CLI `--otomatik-onay`. Route `onayla` varsayılanı False; GUI "Otomatik ilerle" `onayla:false` yollar, taslak hazırsa "Taslağı incele" olur. `GET /oto` `rehber_karar` döner; rehber yönetmen kararı beklerken pilot "Önce karar: ..." olup ilerlemez.

### 5. Testler (son bilinen durum, `cb686eb` sonrası)
- pytest (`skills/sinema-studyo/tests gui/backend/tests mcp/tests`): tamamı yeşil. Yeni: `test_oto_blender_plan.py` (18), `test_oto_adim_onay_korumasi.py` (6), `test_oto_blender_route.py` (8), D1 için `test_akis.py` ek testleri. (Toplam sayıyı bu oturumda kaydetmedim; yalnız backend `gui/backend/tests` tek koşuda 457 geçti.)
- vitest: 49 dosya / **252 test** yeşil; `tsc --noEmit` temiz; `vite build` tamam. ruff: değiştirilen dosyalarda temiz (depoda 3 eski, bu oturumdan bağımsız ruff hatası var: `test_audit_pipeline_fixes.py`, `test_iki_gecis_senaryo.py`, `test_uretim_kapilari.py`).
- **Canlı GUI'de doğrulananlar:** Ton ve stil sırası (fikirde sinopsisi bekler), `rehber_karar` API çıktısı. **Canlıda DOĞRULANMAYANLAR:** "Senaryodan öner" (yerel model), pilotun Blender yolunun GUI'den uçtan uca koşusu, onay penceresi, hata/bitiş yansıması, klavye ve dar-geniş ekran kontrolü.

### 6. Riskler ve açık kararlar
1. **`oto baslat --durak 1` ("AI ile Üret (Durak 1)") sinopsis/senaryoyu hâlâ `kaynak=otomatik` onaylıyor** (CLAUDE.md istisnası; AGENTS.md "onay yönetmenindir" ile çelişir). Düğmeye uyarı konuldu. Demoda basılmaz. D2: kapatılacak mı? (kullanıcı kararı)
2. `cekim` adımının `len(takes) > 0` koşulu Blender dışı katmanlar için satır sayısına bakmaya devam ediyor.
3. `blender` plan motoru yalnız "h3 değil" gibi tanınıyor; storyboard/kurgu/oto'nun diğer kapılarının bu değeri nasıl ele aldığı **gerçek demo koşusunda gözle doğrulanmadı**.
4. Pilot ve rehber sırası tam birleşmedi (D3): sayaçlar (Akış 3/8, pilot X/13, üst çubuk 10) hâlâ ayrı; Durak 1 adımları workflow adımlarına bağlı değil.
5. Brief satırlarından `ses/müzik/yasak/referans` üretimde bağlı değil (etiketlendi, D7); `yasak` Görsel dünya `kacinilacaklar`ına eşlenmedi.
6. Bellek: MLX-Serve RSS 7+ GB (limit 4), boş RAM ~23-24 GB; ACE-Step + Stable Audio + Blender aynı anda açılmamalı, çekim öncesi model boşaltılmalı (H3 yok; hafif kural).
7. Brief sayfası, planı yalnız şablon (h3) olan filmde "H3 lisansını onaylayın" diyor; gerçek planlar oluşup Blender'a çevrilince kalkması beklenir, doğrulanmadı.
8. Ton taslağında İngilizce kimlik adları (`studio_space` vb.) ve GUI kullanılabilirlik notları (kaydet düğmeleri, "Dramaturji paketi: film-3-perde" 10 sn filmde) D11 raporuna girecek.
9. Tarayıcı aracı kuralı: her çağrıda `tabId` ver (bir kez kullanıcının açık sekmesine gitti, eylem uygulanmadı).

### 7. SABAH SIRASI
1. Onayları doğrula (yalnız oku): `Filmler/demo-10sn/02_senaryo/hikaye.json` (`senaryo.onay`), `onaylar.json`, `GET /api/projects/demo-10sn/akis`. Senaryo kaydı yoksa Hazar'ın sözüyle `sinema.py hikaye onayla ... senaryo --not "<söz>"`; Ton ve stil onayını Hazar GUI düğmesiyle verir (kaydedilmemiş değişiklik olmamalı). Onay uydurulmaz.
2. Gerekirse 8742'yi yeniden başlat; `kapilar` ve rehber durumunu oku.
3. Plan taslağı: GUI/`hikaye plan-taslagi --yaz` → iki plan (5 + 5 sn); her plan için GUI'de "Blender ile üret"; `h3_gerekli` false olduğunu `kapilar rapor` ile doğrula; H3 lisansı kabul edilmez.
4. Sahne ayrıntısı/kimlikler ve ses taslağı (`ses_taslagi`), müzik cue'su (10 sn, tek cue), SFX (ortam + 2 efekt): hazırlık adımları, GPU yok/hafif.
5. Durak 2 penceresinden (GUI) dry-run: Blender kalemi + süre tahmini görünür; Hazar "Onayla ve Başlat" ile Blender çekim onayını verir (`blender_onay`). Modelleri boşalt (RAM). Pilot koşusu: müzik, SFX, Blender çekimi, kurgu, miks.
6. Doğrulama: `.blend` kamera matrisi ilk/son, render ilk/orta/son kare, `ffprobe` (10 sn ±0.5, ses akışı), `mix.py measure` (-14 LUFS ±1), iki plan arası kesme; çıktılar Finder'da.
7. GUI kullanılabilirlik raporu (D11) AYRI yazılır: adım anlaşılırlığı, net sıradaki eylem, hata/iş durumu, klavye, dar (375-768) ve geniş (1440+) ekran.
8. Codex'e `dfdff71`, `cb686eb` ve demo sonucu için bağımsız inceleme (HAT mesajı); bulguları uygula. Sonra D3 (tek sayaç), D2 kararı, D5, D7.
9. Hiçbir adımda push yok; PNG'ler için karar iste.
