# Serbest motion ("Code ile Üret") spec

Tarih: 2026-12-04. Karar sahibi: Hazar (onaylı, otonom uygulama yetkisiyle). Kaynaklar: `docs/superpowers/motion-arastirma-2026-12-04.md`, `docs/superpowers/referans/threejs-2026-12-04/NOTLAR.md` (41 referans, görseller commit edilmez).

## Amaç

Storyboard'daki "Code ile Üret" alanı yalnız tipografik motion graphics değil, gerektiğinde Three.js ile 3B dünyalar da üretir. Arayüz kullanıcısı 6 şablona mahkûm kalmaz. Üretim `sinema.py kod` tek hattında kalır.

## Bugünkü durum (doğrulanmış)

- `skills/sinema-studyo/scripts/kod.py` plan başına özel HTML'yi render eder: `<film>/03_previz/kod/<plan>.html`, saydam katman için `<plan>_overlay.html`. Yoksa 6 şablondan (pafta, baslik, veri, jenerik, mimari, sahne3d) üretir.
- Motorlar: cinecode (ana, `capture.mjs` kare kare seek), HyperFrames (kurulu), Remotion (lisans onayı gerekli).
- Eksikler: (1) plan metninden plana özel 2B/3B sahne üreten adım yok (`_kod_oneri.py` yalnız şablon önerir); (2) özel HTML'yi yazan/yükleyen arka uç rotası ve SPA arayüzü yok; (3) eski GUI'deki `Sahne3DNesneAyarlari.tsx` ve `MimariParamsForm.tsx` SPA'ya (`codex-gui-spa/components/kod-render.tsx`) taşınmadı; (4) uygulama içi iframe önizleme X-Frame-Options DENY kararıyla kapalı.

## Gereksinimler

1. **Şablon katmanı:** Yapay zekâ kod yazmaz, doğrulanmış bir sahne tarifi (JSON şeması) doldurur; bizim runtime'ımız render eder. 3B sahne ve mimari parametre formları SPA'ya gelir.
2. **Hazır parça kütüphanesi (Three.js):**
   - Atmosfer ön ayarları: sis, kar fırtınası, orman ışığı (god rays), sualtı, gece okyanus, bulut üstü, çöl tozu, gece şehir, uzay.
   - Dönüşüm efektleri: akan malzeme (maske ilerlemesi), parçacığa dağılma, patlama/geri toplanma, nokta bulutu (mesh yüzey örnekleme).
   - Kamera/lens sözlüğü: orbit, dolly-in, push-in, crane, fly-through, takip, rack focus, el kamerası salınımı (kare indeksine bağlı), lens mm, DOF; Blender kamera katmanıyla aynı terimler.
3. **Sekans mimarisi:** Set (sahne kodu/tarifi) sekans başına bir kez kurulur; her plan yalnız kamera yolu, zaman aralığı ve ışık değişikliği tarif eder. Süreklilik (`continuity.json`) kimlikleri kullanılır.
4. **Serbest katman:** Yerel kod modeli (MLX-Serve Qwen3-Coder) plan metni + Look DNA + continuity + seçili stil paketi + few-shot örneklerden sahne modülü yazar. Sahne sözleşmesi: `export {duration, init(ctx), renderAt(t)}` (HyperFrames adapter kuralları); API allowlist'i istemde.
5. **Denetim (render öncesi zorunlu):**
   - Statik: `Math.random`, `Date.now`, `performance.now`, `fetch/XHR/WebSocket`, dış URL importu, `setTimeout`/rAF zaman kaynağı yasak; import allowlist. Rastgele her şey tohumlu PRNG'den.
   - Dinamik: kare 0/orta/son render, konsol hatası, boş/siyah kare, aynı kare iki kez render edilip piksel farkı (belirlenimcilik).
   - LOOK=0: sahne renk tonu/grade/grain basmaz; bloom ve DOF optik efekt olarak kalabilir. Stil paketi ışığı tarif eder, rengi renk katmanına bırakır.
6. **Düzeltme döngüsü:** Denetim hatası ya da eleştirmen notu modele geri döner, en fazla N tur (varsayılan 3). Eleştirmen hedefi onaylı keyframe'dir (varsa); karşılaştırma görsel benzerlik + VLM kararı. Döngü `sinema.py` alt komutu.
7. **Güvenli önizleme:** iframe `sandbox="allow-scripts"` (allow-same-origin yok) + değişmez CSP (`default-src 'none'`, yalnız yerel asset origin'i); kontrol MessageChannel ile. X-Frame-Options kararıyla çelişmeyecek biçimde ayrı bir önizleme yolu.
8. **Motor yönlendirici:** plan tipine göre {2B şablon, 2B serbest, 3B şablon, 3B serbest, Blender}. Fotogerçekçi ve durağan sahne Blender'a önerilir; stilize/efekt ağırlıklı sahne Three.js'e.
9. **WebGPU:** cinecode yakalayıcısında Mac/Metal headless Chrome'da WebGPU çalışıyor mu test edilir; çalışmazsa sahneler WebGL ile render edilir (Three.js WebGPURenderer + WebGL yedeği). three-gpu-pathtracer (MIT) WebGPU gerektirir, yalnız WebGPU doğrulanırsa seçenek olur.
10. **Stil paketleri:** İlk sürümde 2 paket. Paket = kurallar (ışık basamakları, kontur, palet ipucu yalnız ışık için, malzeme, kamera eğilimleri) + few-shot örnek + denetim kontrolleri. papercraft (MIT) biçimi örnek alınır. Aday: "manga / çizgi roman" ve "hologram nokta bulutu".
11. **Arayüz:** Storyboard'da plan başına "Code ile Üret" alanı: mod (şablon / serbest), stil paketi, atmosfer, dönüşüm efekti, kamera; "Sahne üret" (ön kontrol + onay penceresi), önizleme, metinle düzeltme isteği, şablona geri dön, render (mevcut kod render akışı).

## Kurallar (değişmez)

- Üretim yalnız `sinema.py` alt komutlarıyla; Python `vendor/videoturko/.venv/bin/python`.
- Ajan film onayı yazmaz, not uydurmaz, `--kapi-atla` yok; `remotion_lisans_kabul` otomatik geçmez.
- GPU/LLM ağır işler ön kontrol + onay belirteci ile başlar; MLX-Serve yerel; testlerde model çağrısı mock.
- Testler canlı film verisine dokunmaz. Gerçek render testleri yalnız tmp klasörde ve `FF_KOD_TESTS=1` ile.
- Alınan açık kaynak yalnız MIT/Apache (atıf korunur): motion-prompt, dream-loop kalıbı, Three-Live fikri, claude-animation-skill, papercraft, mrdoob/codevember-2026, ttillberg/codevember-2026, MengTo/Skills, pixelfx, threejs-game-skills. Kaçın: OpenMontage (AGPL), mcp-for-blender ≥2.4 (GPL), Theatre studio (AGPL), Remotion (ücretli), TRELLIS.2/godogen (NVIDIA). GSAP lisans notuyla ya da anime.js (MIT).
- Türkçe arayüz metni, CLI bayrağı yok, uzun tire yok.

## İlk sürüm başarı ölçütü

Aşağıdaki sahnelerin her biri serbest ya da şablon katmanından, denetimden geçerek, iki render'da piksel aynı MP4 olarak üretilebilir (tmp klasörde, gerçek LLM yerine kayıtlı model yanıtıyla test): karahindiba dağılması, heykelde akan altın (prosedürel heykel ya da yerel GLB), patlayan küpler, kar fırtınası, karlı vadi uçuşu, hologram nokta bulutu, manga stilinde basit sahne.
