# Animasyon Prensipleri: AI Video Hareket Fiziği, Kurgu ve 2D/3D Hibrit Estetik

Bu modül, Disney'in 12 temel animasyon ilkesini ve çağdaş animasyon kuramlarını `cekim_kuyrugu.py`, `gorsel.py` ve `dinamik.py` üzerinden AI video üretimine ve stilize projelere uyarlar.

## 1. AI Video İçin Disney'in 12 Temel İlkesi (Thomas & Johnston, 1981)

Yapay zeka video modelleri (MiniMax H3 vb.) varsayılan olarak ağırlıksız, tekdüze hızlı ve süzülen hareketler üretme eğilimindedir. Aşağıdaki 12 ilkenin `shotlist.json` (`action`, `slices`, `start_state`) içine işlenmesi fiziksel inandırıcılığı doğrudan artırır:

| İlke | Fiziksel İşlev | `sinema-studyo` / AI Prompt Karşılığı |
|---|---|---|
| **1. Ezilme & Esneme (Squash & Stretch)** | Hacmi koruyarak kütle ve esneklik hissi | Sert çarpma/adım anlarında ağırlık çökmesi, kumaş/su esnemesi |
| **2. Beklenti / Hazırlık (Anticipation)** | Ana eylemden önceki kısa ters/hazırlık hareketi | Çekiç indirmeden kolun geriye kalkması; kesmeden hemen önce gözü hazırlar |
| **3. Sahneleme (Staging)** | Tek net odak, temiz silüet, dikkat dağıtan öğe yok | `gorsel.py kare` ve `start_state`'te net silüet ayrımı |
| **4. Düz İleri vs Pozdan Poza** | Spontane akış vs anahtar kare kontrolü | **Pose-to-Pose** = `keyframe` (i2v) + `chain_from` (kompozisyon kilidi) |
| **5. Takip Eden & Örtüşen Eylem** | Ana gövde dursa da saç, pelerin, halat ataletle sürer | Promptta zorunlu: `heavy wet wool cloak and hemp ropes continuing to sway with inertia` |
| **6. Yavaş Giriş & Çıkış (Slow In/Out)** | Başlangıç ve bitişte yumuşak ivmelenme/yavaşlama | Mekanik sabit hız yerine doğal ivmelenen kamera/nesne hareketi |
| **7. Kavisler (Arcs)** | Organik hareketler düz çizgi değil kavis izler | Kafa çevirme, kol kaldırma, gemi yalpalamasında doğal yaylar |
| **8. İkincil Eylem (Secondary Action)** | Ana eylemi destekleyen küçük fiziksel tepki | Harita izlerken titreyen mum alevi, rüzgârda savrulan pelerin ucu |
| **9. Zamanlama (Timing)** | Kare sayısı = algılanan ağırlık/kütle | Dev kalyon ve bronz toplar ağır/yavaş; şok kesmeler kısa/keskin |
| **10. Abartı (Exaggeration)** | Okunabilirliği artıran ölçülü dramatik vurgu | Fırtına dalgası ölçeği, fener ışığı kontrastı, mimik netliği |
| **11. Sağlam Çizim (Solid Drawing)** | 3B kütle, ağırlık merkezi, doğal asimetri | Zemine basan ayaklar, iskeleye oturan gövde (`NO floating props`) |
| **12. Çekicilik (Appeal)** | Kötü karakterde bile göz alıcı silüet/tasarım | `01_bible/` karakter kartında ayırt edici silüet ve kostüm detayı |

## 2. Kurgu ve Ritim İçin Animasyon Teknikleri (`dinamik.py`)

- **Satoshi Kon Match-Cut (Eşleştirme Kesmesi):** Uzay ve zamanı grafik şekil, hareket yönü veya doku üzerinden bağlar. Kısa AI kliplerinde (ör. 56 kare / 2.33 sn) akıcılığı sıçratır (ör. kum saatinde akan altın kum -> gece yağan fırtına yağmuru veya çırpınan siyah sancak).
- **Osamu Tezuka Sınırlı Animasyon Ritmi:** Her kareyi sürekli hareketle doldurmak yerine, gerilimli sabit tutuşlar (hold) ile ani kinetik patlamalar arasında kontrast kurar. AI kliplerindeki durağan anlar `dinamik.py anlar` ile gerilim tutuşu olarak değerlendirilebilir.
- **Paul Wells Taksonomisi:** **Ortodoks** (fiziksel gerçekçilik), **Gelişimsel** (anlatı + biçimsel gerilim, Švankmajer/Trnka), **Deneysel** (soyut ritmik görsel müzik).
- **Thomas Lamarre - Animetizm vs Sinematizm:** Derinliğe (Z-ekseni) balistik dalış (sinematizm) yerine yanal kayan çok düzlemli katmanlar ("açık kompozitleme", Miyazaki/Anno) alternatif görsel dil sunar.
- **Eisenstein Plazmatikliği & Japon Metamorfozu:** Formun, kimliğin veya nesnenin ışığa/enerjiye dönüşmesi (rüya, travma, **Docu-Animation / Postmemory** sekansları için güçlü araç: *Waltz with Bashir*, *Persepolis*, *Flee*).

## 3. Tekinsiz Vadi'den Kaçınan 2D/3D Hibrit Görünüm Şablonları

Fotogerçekçi insan yüzünde Tekinsiz Vadi (Mori, %85-95 benzerlik) riski taşıyan veya stilize estetik isteyen projeler için kanıtlanmış `capture_lock` referansları:

- **Hacimsel 2D (*Klaus* - KLaS + M.O.E. mantığı):** Düz siyah dış çizgiler olmadan el çizimi 2D karakterler üzerine 8 katmanlı hacimsel ışık (ambient, bounce, rim, subsurface scattering) ve pürüzlü fırça dokusu ("hareketli konsept sanat").
- **El Boyaması 3D (*Arcane* / *Spider-Verse* mantığı):** Sade 3B geometri üzerine el boyaması 2B dokular, seçici kare hızı (on-twos / 12 fps karakter + 24 fps kamera) ve çizgi roman ışık kesikleri.
