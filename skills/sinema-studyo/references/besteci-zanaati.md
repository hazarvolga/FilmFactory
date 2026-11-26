# Besteci Zanaatı: Film Müziği Yazım Rehberi

Bu dosya `score_plan.json` ve cue promptlarını yazarken kullanılır. Hedef: ACE-Step'e "sinematik bir şey"
değil, **belirli bir beste** tarif etmek.

## 1. Skor felsefesi (önce bunu seç)

| Felsefe | Ne zaman | Pratik sonuç |
|---|---|---|
| Duvardan duvara duygusal rehber | Ana akım dram, aile filmi | Çok cue, belirgin tema, geniş orkestra |
| Seyrek iğne (sparse) | Bağımsız gerçekçilik | Az cue, uzun sessizlikler, solo enstrüman |
| Ton yatağı (drone bed) | Yükseltilmiş gerilim, korku | Temasız dokular, pedal tonlar, alçak frekans |
| Yalnız dünya içi (diegetic) | Dogme dürüstlüğü, belgesel | Radyo, sokak müziği; skor yok |
| Ritmik motor | Reklam, fragman, aksiyon | Ostinato, puls, hit'lerle senkron |

**Alt metni puanla:** sahne zaten ağlıyorsa müzik geri çekilir; müzik sahnenin söylemediğini söyler.

## 2. Motif tasarımı

- 4-8 nota, 1-2 ölçü. İki ölçüde tanınmalı, ıslıkla çalınabilmeli.
- **Kimlik = aralık + ritim.** Bir imza aralığı seç (yükselen 6'lı = özlem, küçük 2'li = tehdit,
  tam 4'lü/5'li = kahramanlık/açıklık, triton = tekinsizlik) ve bir ritmik kalıp (noktalı, senkoplu, düz).
- Motifin bir "soru" ve bir "cevap" yarısı olsun: 2. yarı 1. yarının ritmini tekrar edip melodiyi çözer.
- Ton merkezine (1. derece) motifin sonunda dön ya da bilinçli olarak dönme (çözülmemiş = merak).

### Dönüşümler (aynı temadan 15+ cue)

| Dönüşüm | `varyasyon` | Dramatik etki |
|---|---|---|
| Ana | `ana` | Tanışma, kimlik |
| Büyütme (augmentation) | `buyutme` | Genişleme, umut, final |
| Küçültme (diminution) | `kucult` | Telaş, kovalamaca |
| Oktav aşağı + seyrek | `sakin`, `oktav-` | Yalnızlık, iç ses |
| Ters çevirme (inversion) | `ters` | Karşıt güç, karakterin karanlık yüzü |
| Mod değişimi (majör ↔ minör) | `keyscale` ile | Aynı karakter, farklı kader |
| Yeniden armonileme | `akorlar` ile | Aynı melodi, yeni anlam |
| Enstrüman değişimi | `palet` ile | Yakınlık (solo) ↔ destan (tutti) |

## 3. Armoni sözlüğü (duyguya göre)

| Duygu | Yol | Not |
|---|---|---|
| Hüzün, kabul | `i - VI - III - VII` (Dm Bb F C) | Pop'ta da var; seyrek voicing ile sinematik |
| Hayret, keşif | Kromatik medyant (C → E, C → Ab) | Ani ışık değişimi gibi |
| Umut yükselişi | `IV - V - vi` ve askıda akorlar (sus2, sus4) | Çözülmeyi geciktir |
| Tehdit | Frigyen (i - bII), pedal üstünde ostinato | Bas sabit, üst değişir |
| Gerilim | Cluster, yükselen riser, triton | Hit'ten 0,5 sn önce kes |
| Nostalji | `I - iii - IV - iv` (minör IV) | Majörde minör renk |
| Minimal puls | Tek akor, 8'lik ostinato, katman ekleyerek | Reklam ve belgesel için güvenli |

## 4. Orkestrasyon ve miks dostu yazım

- **Diyalog bandı (yaklaşık 1-4 kHz) konuşma altında boş kalsın.** VO aralığında melodiyi çello/bas
  klarinet bölgesine (≈100-500 Hz) indir veya yalnız pad bırak. `qc` bunu ölçer.
- Yoğunluk katmanları: 1 (solo) → 2 (solo + pad) → 3 (+ puls) → tutti. Dinamik eğrideki 8+ değerler tutti'dir.
- Alçak frekans = bilinçaltı korku; tiz ince ton = gerilim teli; kalp atışı/nefes = mahremiyet paniği.
- Ses alanı: piyano ve çello yakın mikrofon (`close-miked`), yaylı yatak oda (`room`), koro uzak (`hall`).
- Telefonda dinlenecek içerikte hikâye bilgisi mid'lerde olsun; yalnız basla kurulan cue telefonda kaybolur.

## 5. Senkron zanaatı

- **Her kesmeyi vurma.** Her kesmeye müzikle tepki vermek (Mickey-Mousing) çizgi film gibi durur. Sahne başına
  1-3 öncelik-1 hit yeterli; geri kalanı öncelik 2.
- Hit'ler: dramatik dönüm, darbe, bakış, başlık kartı, sahne geçişi. Hareket başlangıcı hit değildir; sonucu hit'tir.
- Cue girişini bir **neden** başlatır (bakış, kapı, karar). Nedensiz giren müzik izleyiciyi manipüle eder.
- Cue çıkışını ses köprüsüyle yap: sonraki sahnenin ortam sesi altına girsin, müzik kuyruğu üstüne biner.
- **Geçici müzik tuzağı:** animatic'te kullanılan geçici parça kurguyu şekillendirir. Ya ACE-Step ile üret
  ya da hiç koyma; lisanslayamayacağın bir parçaya alışma.

## 6. ACE-Step prompt sözlüğü (İngilizce)

Prompt sırası: **ana enstrüman + artikülasyon → eşlik → doku/mekân → kayıt karakteri → duygu → yasaklar.**

| Kategori | Kullan | Tek başına kullanma |
|---|---|---|
| Enstrüman | solo cello, felt piano, celesta, harp harmonics, low brass, string quartet, analog synth drone, taiko, frame drum, ney, kemençe, oud, kanun | "orchestra" |
| Artikülasyon | sul tasto, sul ponticello, col legno, pizzicato, tremolo, legato, staccato ostinato, sustained pedal, swells | "beautiful melody" |
| Doku | sparse, layered, pulsing, granular, airy, dense, hollow, shimmering | "cinematic" |
| Mekân / kayıt | close-miked, dry room, intimate, large hall reverb, tape saturation, vintage, lo-fi | "high quality" |
| Duygu | melancholic, restrained, yearning, ominous, tender, defiant, uneasy, hopeful | "epic", "emotional" |
| Yasak | no vocals, no choir, no drum kit, no trailer braams, no EDM drop | |

Örnek (dram, sakin varyasyon):
`solo cello carrying a slow yearning melody, sul tasto, felt piano sustained chords underneath, sparse string pad,
close-miked dry room, restrained and melancholic, no vocals, no choir, no drums, instrumental film score cue`

Türk/Anadolu rengi gerekiyorsa: `ney long breathy phrases, kanun ornaments, frame drum soft pulse, makam-like
melodic inflection` (gerçek bir makamın adı yerine "-like" kullan; model yaklaşık üretir, kulakla doğrula).

## 7. Tür reçeteleri

| Tür | Palet | Tempo | Armoni | Doruk yapısı |
|---|---|---|---|---|
| Psikolojik gerilim | Prepared piano, low strings, synth drone | 60-80 | Frigyen, pedal, cluster | Uzun yükseliş, hit'ten önce sessizlik |
| Aile dramı | Felt piano, solo cello, string quartet | 66-84 | i-VI-III-VII, askıda akorlar | Son perdede büyütülmüş tema |
| Belgesel (doğa/şehir) | Marimba ostinato, strings, soft synth | 90-110 | Tek akor puls, yavaş değişim | Katman ekleyerek, düz doruk |
| Ürün reklamı (15-30 sn) | Pluck synth, claps, piano | 100-124 | I-V-vi-IV, majör | Logo kartında son vuruş |
| Fragman | Low brass, taiko, strings, risers | 80-100 → yarım zaman | Minör, kromatik medyant | Üç perde: dünya → çatışma → montaj; başlıktan önce sessizlik |
| Bilimkurgu yalnızlık | Analog synth, glass harmonics, solo voice-like synth | 60-76 | Modal, Lidya | Doruk yok; açılan doku |
| Müzik klibi | Şarkının kendisi | Şarkı | Şarkı | Nakarat = en yoğun kesme |
