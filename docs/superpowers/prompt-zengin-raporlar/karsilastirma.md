# Prompt karşılaştırması: AMAT, gölgedeki gözcü (sc01_sh01)

**Model durumu:** MLX-Serve açık, fakat sohbet modelleri (Qwen3-Coder-30B, gemma-4-e4b) `unloaded`. Kurala göre gerçek model çağrısı yapılmadı; MLX-Serve başlatılmadı, model yüklenmedi.
**(b) gerçek model çıktısı değildir:** model JSON'u (`prompt-zengin/kayitli_yanit.json`) ajan tarafından elle yazılmış temsilî bir yanıttır ve `--kayitli-yanit` ile hattan geçirildi. Kodun eklediği her şey gerçektir: süreklilik kilidi, bitiş durumu ve süre birleştirmesi, LOOK=0 cümlesi, renk temizliği, Avoid varsayılanları, öz-denetim ve H3 sarmalayıcısı. Modelin yazacağı kalite ise **[denenmedi]**.

Deneme filmi: `prompt-zengin/filmler/amat-deneme` (`sinema.py baslat` ile kuruldu). Süreklilik: `golgedeki_gozcu` (insan), `kalyon_ambari` (1670 Osmanlı kalyonu ambarı), `gece_yarisi`, nesneler `sandik` ve `yelken_ortusu`. Plan: CU→ECU, göz hizası POV, slow push-in, 6 sn, 2.39:1. Eylem, Hazar'ın Türkçe girdisi aynen.

## (a) Eski `prompt_kur` çıktısı (1541 karakter)

```
integrated_multimodal_description: [Shot 1] CU to ECU, eye-level, straight-on POV, slow push-in. Hidden watcher in the dark, face swallowed by shadow, only sharp deep-set human eyes and the faint bridge of a weathered nose visible. Kutu/Örtü Ardından Bakan Tekinsiz Gözler: Zifiri karanlık yarığın içinden doğrudan izleyiciye hinlik ve sırla bakan gölgeli figürün gözlerine doğru kamera yaklaşımı. Lower cargo hold of a 17th-century Ottoman galleon, stacked rough oak crates, heavy tarred sailcloth tarps, midnight at sea, a single distant swinging oil lantern, no moonlight. Shot on a large-format digital cinema camera, 35mm lens feel, natural motion blur, realistic natural light. Neutral natural color, soft contrast, no stylized color grade. Lock character and creature posture explicitly (e.g. strictly upright bipedal two-legged humanoid, never four-legged or quadruped; zero limb or arm distortion). All doors, wheels, vehicles and props must be physically grounded with zero floating mechanisms or unintended welding sparks. Realistic matte skin, natural pores, subtle skin texture; avoid glossy, AI-beautified faces. Real-world physics and rigid architecture: stone towers, shoreline buildings, walls, terrain, moon, and horizon stay completely solid, stationary, and undistorted with no rising, warping, or morphing structures; only natural dynamic elements move under real gravity. No subtitles, watermarks, or logos.
overall_soundscape: natural ambience only, no dialogue, no speech, no voices, no music.
non_diegetic_music: N/A
```

## (b) Yeni zengin prompt, `prompt_kur` sonrası H3'e giden metin (3294 karakter)

```
integrated_multimodal_description: [Shot 1] Continuity lock: character golgedeki_gozcu: hidden watcher in the dark, face swallowed by shadow, only sharp deep-set human eyes and the faint bridge of a weathered nose visible; location kalyon_ambari: lower cargo hold of a 17th-century Ottoman galleon, stacked rough oak crates, heavy tarred sailcloth tarps; time gece_yarisi: midnight at sea, a single distant swinging oil lantern, no moonlight; capture: Shot on a large-format digital cinema camera, natural motion blur, realistic natural light.

Close-up pushing slowly into an extreme close-up, straight-on eye-level POV framing into a narrow dark slit between stacked oak cargo crates and a draped black sailcloth tarp, 85mm anamorphic lens, 2.39:1 widescreen, shallow depth of field at f/2.0 with foreground cloth fibers and splintered wood edges falling into soft blur while focus holds on the eyes inside the gap.

Subject & Action (1670 Shadowed Watcher, Eyes Behind the Slit): The hidden watcher stays concealed in the black cavity behind the crates and the sailcloth. Shadow swallows almost the whole face; only a pair of sharp, deep-set human eyes, the faint bridge of a weathered nose and fine creases around the eyelids are readable. The eyes hold a steady, knowing stare straight into the lens with quiet cunning, unblinking, natural dark irises with a thin film of moisture.

Environment (Galleon Cargo Hold at Midnight): Rough splintered dark oak crate planks frame one side of the opening and heavy damp tarred sailcloth folds frame the other, leaving a tight irregular horizontal slit into darkness. Fine dust motes drift slowly across the opening as the hold creaks with the slow roll of the ship.

Camera Motion & Dynamics: Slow, steady straight push-in on a smooth glide toward the slit, rock-steady with zero shake. End state: The camera settles at the slit with the two eyes filling the gap; they narrow by a millimetre in quiet amusement and the lantern catchlights sit still in the pupils. Duration: 6 seconds. Aspect ratio 2.39:1, one continuous take.

Lighting & Atmosphere: Extreme low-key single-source chiaroscuro. A faint sliver of warm 2000K light from a distant unseen swinging oil lantern grazes the crate edges and the coarse weave of the tarp and places two tiny wet catchlights in the pupils. The lantern sways slightly with the ship, so the grazing shadow on the wood grain shifts a little. Everything else falls into deep black; no fill light, no moonlight.

Image Quality: Photorealistic live-action historical thriller footage with natural dynamic range, crisp tactile textures of damp sailcloth weave, splintered oak, fine skin creases and wet corneal reflections, deep clean blacks. Clean neutral source for a separate color pass: no film grain, no color filter, no LUT look, no color grade.

Avoid / Negative constraints: no glowing or supernatural eyes, no red or yellow demon eyes, no monster face, no fully lit face, no bright fill light, no modern cardboard boxes or plastic tarps, no modern clothing, no horror-mask look, no deformed or asymmetric pupils, no CGI plastic look, no HDR halo, no watermark, no text, no subtitles, no logos.
overall_soundscape: natural ambience only, no dialogue, no speech, no voices, no music.
non_diegetic_music: N/A
```

## (c) Hazar'ın Gemini promptu (3587 karakter)

```
Close-up pushing slowly into an intense extreme close-up, straight-on eye-level POV framing peering directly into a narrow dark slit between stacked wooden ship crates and a draped heavy black sailcloth tarp, 85mm anamorphic cinema lens, 2.39:1 widescreen framing, ultra-shallow depth of field f/2.0, foreground cloth fibers and splintered oak edges melting into dark soft blur while razor-sharp focus locks onto a pair of unsettling human eyes deep inside the pitch-black gap.

Subject & Action (1670 Shadowed Watcher — Uncanny Eyes Behind the Slit): Concealed completely inside the pitch-black cavity behind rough-hewn dark oak cargo crates and heavy draped coarse sailcloth inside a 17th-century Ottoman galleon's lower hold. Almost the entire face of the hidden figure is swallowed by impenetrable shadow—only a pair of sharp, deep-set, unnervingly intense human eyes, the faint shadowed bridge of a weathered nose, and subtle dark creases around the eyelids are barely discernible. The eyes are locked straight into the camera lens with quiet, calculating cunning, malice, and a dark secret—watching unblinkingly from the dark. Purely realistic human eyes with natural dark irises and faint moisture—zero supernatural glowing eyes, zero monster pupils.

Environment (1670 Dark Galleon Cargo Hold at Midnight): Tightly framed foreground occlusion created by rough, splintered dark oak crate planks on one side and heavy, damp, coarse-woven dark burlap and tarred sailcloth folds on the other, forming a tight, irregular claustrophobic horizontal slit into pitch darkness. Faint dust motes drift slowly across the narrow opening.

Lighting & Atmosphere: Extreme low-key single-source Caravaggio chiaroscuro lighting. Only a very faint, stray sliver of warm dim amber light (2000K) from a distant, unseen swinging oil lantern in the ship's hold grazes the rough edges of the wooden crate, the coarse weave of the foreground tarp, and catches inside the slit as two tiny, razor-sharp wet specular catchlights in the hidden figure's pupils. Everything else inside the gap and around the edges drops into deep, impenetrable nocturnal black—no overhead lighting, no fill light, no blue moonlight flood.

Camera Motion & Dynamics (for video models): Slow, relentless, hypnotic straight push-in creeping steadily closer toward the narrow dark slit until the shadowed watching eyes fill the tight gap. The hidden eyes hold their piercing, knowing stare directly into the lens without blinking, narrowing only by a chilling millimeter with quiet, secretive amusement. The distant unseen lantern sways almost imperceptibly with the ship's slow roll at sea, causing the tiny warm catchlights in the eyes and the grazing shadow along the wood grain to shift subtly while fine dust particles float across the dark foreground. Rock-steady camera glide, zero shake, zero eye or anatomy distortion.

Image Quality: Photorealistic live-action historical thriller cinema still/footage, natural high dynamic range, crisp tactile textures of weathered damp sailcloth weave, rough splintered oak, fine skin creases, and wet corneal reflections, deep clean blacks with zero artificial film grain, zero heavy teal-and-orange color filter, zero HDR halo.

Avoid / Negative constraints: No glowing supernatural eyes, no red or yellow demon eyes, no monster or creature face, no full face illuminated, no bright room or fill light, no modern cardboard boxes or plastic tarps, no modern clothing, no cartoon or horror-mask look, no deformed eyes or asymmetric pupils, no CGI plastic look, no watermark, no text.
```

## Bölüm bölüm değerlendirme

| Bölüm | (a) Eski kurucu | (b) Yeni hat | (c) Gemini |
|---|---|---|---|
| Süreklilik kilidi | Tarifler var ama eylem metnine karışık | Ayrı "Continuity lock:" satırı, kayıtlardan kodla; model kimlik uyduramaz | Yok; dönem ve mekân yalnız Subject/Environment içinde |
| Kadraj | "CU to ECU, eye-level, straight-on POV": lens, en-boy, alan derinliği yok | Lens 85mm, 2.39:1, f/2.0, ön plan bulanıklığı | Aynı düzey, en zengin |
| Özne ve eylem | Türkçe eylem metni çevrilmeden gidiyor | İngilizce, tek baskın eylem (sabit bakış), görünen yüz parçaları tanımlı | Çok zengin; "malice, dark secret" gibi soyut duygular da var |
| Ortam | Mekân tarifinin tek cümlesi | Sandık, örtü, yarık, toz; gemi salınımı | Aynı düzey |
| Kamera | "slow push-in" | Push-in + **End state** + **Duration 6 sn, 2.39:1, tek çekim** | Push-in + bitiş anı var; süre ve en-boy yok |
| Işık ve atmosfer | Yalnız "single distant swinging oil lantern" (saat tarifinden) | 2000K fener, chiaroscuro, göz parıltısı, dolgu ışığı yok | Aynı düzey |
| Görüntü kalitesi | capture_lock + grade_lock; "35mm lens feel" planla çelişiyordu | Fotogerçekçi doku + LOOK=0 temiz kaynak cümlesi; çelişen 35mm kilitten atıldı | "zero film grain, zero teal-and-orange": olumsuz, LOOK=0 ile uyumlu |
| Kaçınılacaklar | Genel jenerik kurallar (kule, kıyı binaları: bu plana ilgisiz) | Plana özel negatifler + varsayılanlar | Plana özel, en kapsamlı |
| Ses | `overall_soundscape` var | Sarmalayıcıdan aynen | Yok (H3 alanları yok) |

**Hattın yakaladığı iki gerçek hata (düzeltildi, commit a1ca6e8):**
1. Renk temizliği "wood grain" ifadesini film grain sandı. Cümleciği sildi ve "with the ship, Everything else" gibi yarım bir cümle bıraktı.
2. `capture_lock` içindeki "35mm lens feel" planın 85mm kadrajıyla çelişiyordu. Kadraj lens verdiğinde lens ifadesi artık kilitten atılıyor.

**Gemini'de olup bizde bilerek olmayanlar:** uzun tire (yasak), "for video models" başlık eki, soyut duygu yığını. Öz-denetim bunları zorlamaz; model istemi tek eylem ve gözlenebilir ayrıntı ister.

**Açık risk:** Film `gorsel_kurallar.bakis_yonu` "karakter kameraya bakmaz, POV tepkisi değilse" diyor. Bu plan doğrudan kameraya bakış. Plan açısı "POV" dediği için istisna geçerli, fakat gerçek model bu kuralı görüp bakışı yumuşatabilir. Gerçek modelle denenmeli.

## Üç satır özet
- (a) Türkçe eylem çevrilmeden gidiyor; lens, ışık yönü, bitiş durumu ve süre yok; ilgisiz jenerik kurallar yer kaplıyor.
- (b) Gemini'nin bölüm yapısını ve yoğunluğunu yakalıyor. Bunun üstüne kodla kilit, bitiş durumu, süre/oran, LOOK=0 ve öz-denetim ekliyor (model metni temsilî, [denenmedi]).
- (c) Betimleme en zengin olan; ama süreklilik kilidi, süre ve ses alanı yok ve uzun tire içeriyor. Hat (b) bunları belirlenimci olarak kapatıyor.

