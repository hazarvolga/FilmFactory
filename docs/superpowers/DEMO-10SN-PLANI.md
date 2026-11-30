# 10 saniyelik demo planı (D10) ve GUI kabulü (D11)

Durum: **hazırlık**. Henüz hiçbir şey çalıştırılmadı, film klasörü açılmadı. Hazar'ın kararı: ayrı, basit 10 sn demo; yalnız `sinema-studyo` hattı; H3 yok; mevcut filmlere dokunulmaz; yönetmen onayı uydurulmaz.

## 1. Amaç
Gerçek bir Blender sahnesi (kamera hareketli), ses, müzik, miks ve kurgunun uçtan uca çalıştığını tek küçük filmde kanıtlamak. Ayrıca aynı yolu bir kullanıcı gibi GUI'den yürüyerek arayüzün anlaşılırlığını ölçmek (iki ayrı rapor).

## 2. Önerilen demo (kapsam sınırı)
- Ad/slug: `demo-10sn` (yeni klasör, `Filmler/demo-10sn`). Mevcut 13 filme dokunulmaz.
- Süre 10 sn, 24 fps, 16:9, 1280x720 (hız için; 4K yok).
- Tek mekân, tek kısa plan (ya da iki plan), bir karakter siluet (`_blender_sahne_kur.py` insan silueti), kamera: yavaş dolly/push (`sinema.py kamera` katalogundan).
- Ses: bir ortam yatağı + 2 efekt (Stable Audio), müzik: tek cue 10 sn (ACE-Step), anlatım yok (TTS gerekmez, süre kazanılır).
- Motor: Blender EEVEE (`LOOK=0`, temiz). H3, bulut motoru, video modeli kullanılmaz.

## 3. Hat (komut sırası, GUI'den de aynı adımlar)
1. `sinema.py baslat demo-10sn` (brief, tür, süre)
2. `hikaye` zinciri: anlatım (kısa) -> sinopsis/plan listesi. **Onay: yönetmen (Hazar).**
3. Süreklilik: mekân + karakter kimliği, Look DNA, ton ve stil. **Ton ve stil onayı: Hazar.**
4. `blender_kopru.py set-kur` (Master Set) ve `sahne-kur --plan <shot>` (kamera animasyonu içinde)
5. `blender_kopru.py cekim ... --motor eevee --onay` (kareler -> mp4 -> `04_cekim/takes`)
6. `besteci spot/tempo/maket/uret/qc/sec`, `medya` SFX/ortam
7. `miks` (stem, ducking, -14 LUFS), `kurgu_cikar.py` (taslak)
8. `kapilar` raporu, `lisans`, kontakt sayfası/ekran görüntüleri Finder'da

## 4. Kapılar (nerede durur, kim açar)
| Kapı | Kim | Not |
|---|---|---|
| Hikâye/sinopsis/senaryo onayı | Hazar | Ajan `--not` uydurmaz; demoda `--kaynak otomatik` kullanılmaz |
| Ton ve stil onayı (rehber düğmesi) | Hazar | Kaydedilmemiş değişiklikte engelli (D1 düzeltmesi) |
| Keyframe/plan göz denetimi, niyet kartı onayı | Hazar | |
| Blender çekim `--onay` | Hazar'ın "çalıştır" kararı | Ağır iş bayrağı; bu hazırlıkta çalıştırılmadı |
| GPU/RAM kapısı | sistem | H3 yok, kısıt gevşek; yine de MLX-Serve büyük modelleri boşaltılır (`filmfactory_ram_bosalt`) |
| `h3_lisans_kabul`, `--kapi-atla` | geçilmez | Demoda H3 olmadığı için `h3_gerekli=false` olmalı, doğrulanacak |

Sağlık (Hazar'ın ölçümü): 19 GB boş, H3 eşiği (24 GB) geçilmedi, hafif iş eşiği geçiyor, GPU boş. Blender 5.3.0, Chrome, ffmpeg (loudnorm, sidechaincompress), ACE-Step, Stable Audio, mflux `doctor`'da OK. `blender` PATH'te yok ama `/Applications/Blender.app/Contents/MacOS/Blender` bulunuyor (köprü bunu kullanır).

## 4b. Engine ve H3 kapısı (doğrulandı, Codex #6'ya cevap)
Eksik `engine` H3 sayılır: `_akis.py:110` ve `_kapi.py:176` (`config video_motoru`, varsayılan `h3`); `gui/backend/readers/_core.py:225` planı olmayan filmi de H3 sayar. **`h3_gerekli=false` varsayılmaz, her planın `engine` değeri shotlist'e açıkça yazılır.**
Geçici filmde (`scratchpad/engine_deneme`, gerçek film değil) denendi: `engine` yok -> `Eksik: H3 lisansı kabul edilmedi`, niyet kartı `yok`, `kapilar rapor` production_gate BLOK (H3 lisansı). `engine: "blender"` ve `"kod"` -> H3 kapısı OK ("H3 motoru kullanan plan yok"), niyet kartı istenmiyor. Bu yüzden demo planlarında `"engine": "blender"` yazılacak.
Dikkat: `"blender"` birinci sınıf bir motor adı değil; hiçbir doğrulayıcı bilmiyor, yalnız "h3 değil" olarak geçiyor (`cekim_kuyrugu.py:687` kısa bir `motor.py` notu basar). Demo koşusunda diğer kapıların (storyboard, kurgu, oto) bu değeri nasıl ele aldığı gözle doğrulanacak; takılırsa ayrı küçük dilimle `blender` motoru resmileştirilir.

### 4b-2. Karar (Codex #7): kapı atlatma yok, resmi motor desteği eklendi
Desteklenen yol tespiti: PATCH `/shots/{id}/meta`, MCP `plan_ayarla` ve GUI motor seçici yalnız `h3|kod` biliyordu; `allplan-2027` ve `blockout-test` filmlerindeki `engine: "blender"` elle yazılmış, resmi değildi. Dar kapsamlı destek `efff440` ile eklendi: `VALID_ENGINES`, route Literal, MCP Literal, GUI "Blender ile üret" düğmesi, storyboard etiketleri ("Blender çekimi bekleniyor"); testler: pytest `test_shot_meta_and_kod.py` (blender kabul, unity ret), vitest `ShotEngineControls.test.tsx`. Kapılar zaten `!= h3` mantığıyla çalışıyor (4b kanıtı). Demo planları motoru GUI'den ("Blender ile üret") ya da PATCH meta ile seçer, dosyaya elle yazılmaz.

### 4b-3. Pilot Blender yolu (d8f54fb) ve ön kanıt
Pilot `engine=blender` planlarını çalıştırır (sahne-kur, çekim, onay kapısı, hata/bitiş yansıması); ayrıntı CODEX-HAT mesaj 10. Tmp filmde gerçek Blender: 1 sn plan 5 sn'de render (0.2 sn/kare, tahminden hızlı), kamera matrisi hareketi doğrulandı. Demo süre tahmini bu sayıyla aşağı çekilebilir: 240 kare 1280x720 için render yaklaşık 1 ila 2 dk; toplam süre müzik ve SFX'e bağlı.

## 4c. Kamera ve çıktı kanıtı (nesnel ölçüt, Codex önerisi)
- `.blend` kamera: sahne kurulunca kameranın ilk ve son karedeki dünya matrisi (`matrix_world`) okunur; fark eşik üstü olmalı. Hareketli obje tek başına kamera kanıtı sayılmaz.
- Render: ilk, orta, son kare görüntüleri çıkarılır; kareler arası farkın kamera matrisi farkıyla tutarlı olduğu (arka plan/zemin kayması) ve oynatma (ffplay veya Finder) gözle doğrulanır.
- `ffprobe`: süre 10 sn ±0.5, video akışı 24 fps, **ses akışı var**; `mix.py measure` ile ölçülmüş entegre LUFS `-14 ±1`, true peak sınırı.
- İki plan: mümkünse iki ayrı Blender planı (ör. 5 + 5 sn) ve gerçek kesme (`edit.json` iki klip); kesme noktası kare düzeyinde doğrulanır. Süre/risk artarsa tek plan kabul, sebep raporlanır.
- Dispatcher: tüm adımlar `sinema.py <komut>` üzerinden; doğrudan `blender_kopru.py` çağrısı yok.

## 5. Tahmini süre (ölçülmedi, tahmin)
| Adım | Tahmin |
|---|---|
| Film açma, hikâye, süreklilik (yerel LLM, kısa metin) | 5 – 15 dk (çoğu onay beklemesi) |
| Master Set + plan sahnesi kurma (Blender headless) | 1 – 3 dk |
| EEVEE çekim, 240 kare 1280x720 | 3 – 10 dk |
| Müzik (ACE-Step, 10 sn, 1-3 aday) | 3 – 10 dk |
| SFX/ortam (Stable Audio) | 2 – 5 dk |
| Miks + kurgu (ffmpeg) | 1 – 3 dk |
| Toplam teknik koşu | yaklaşık 20 – 50 dk, onay beklemeleri hariç |
İlk gerçek koşuda ölçülüp bu tablo düzeltilecek.

## 6. Kabul ölçütleri
**Teknik rapor (D10):** `edit.json` -> `master`/taslak MP4 üretildi; videoda Blender kamera hareketi görünür; müzik + ses + miks `-14 LUFS ±1`; süre 10 sn ±0.5; `kapilar` raporu temiz; çıktılar Finder'da açıldı; test filmi dışındaki hiçbir film dosyası değişmedi (`git status`/dosya zamanı kontrolü); onay kayıtlarında yalnız Hazar'ın girdileri var.

**GUI kullanılabilirlik raporu (D11, ayrı):** gerçek kullanıcı yolunda, GUI'den:
1. Her adımda ne yapılacağı ilk bakışta anlaşılıyor mu (rehber şeridi cümlesi, düğme adı)?
2. Tek net sıradaki eylem var mı, çelişen sayaç/düğme yok mu?
3. İş ve hata durumu görünür mü (çalışıyor, bitti, hata ve ne yapılacağı)?
4. Klavye: Tab sırası, odak halkası, Enter/Space ile eylem, tuzak yok.
5. Dar (375-768) ve geniş (>=1440) ekranda taşma, kesilme, erişilemeyen düğme yok.
6. Kaydedilmemiş değişiklik uyarıları anlaşılır mı?
Her madde için ekran görüntüsü + geçti/kaldı + düzeltme önerisi.

## 7. Riskler
- Rehber/pilot sıra ayrışması (D3) demo yolunda kafa karıştırabilir: demo GUI'den rehber şeridine göre, pilot yalnız yardımcı.
- Blender sahnesinde insan silueti "tanınabilir" gereği (`ogrenilenler.md §45`); ilk koşuda gözle doğrulanacak.
- Müzik adayları 10 sn için kısa; ACE-Step kısa süreyi sevmeyebilir, `--mod metin` yedeği.
- Bellek: ACE-Step + Stable Audio + Blender aynı anda açılmaz; sıra ve boşaltma şart.
