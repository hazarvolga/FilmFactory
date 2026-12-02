# Endüstriyel Ürün ve Film Prop Tasarımı (2B / 3B Üretim Kılavuzu)

Bu kılavuz `sinema-studyo` içinde Nesne (`objects`) kartları ve 3B `.glb` prop üretimi için geçerlidir. Amaç fiziksel ve
tarihsel tutarsızlıkları önlemektir: kum saatinin Edison ampulü çıkması, top namlusunun içe bakması, 17. yüzyıl
masasında krom vida. Bir prop'u ürün tasarımcısı gibi tarif et: ne olduğu, nasıl çalıştığı, nasıl üretildiği, ne
büyüklükte olduğu ve hangi yüzü kameraya döndüğü.

Bu kılavuz `continuity.json` kilidini, onay kapılarını ve `blender-sahne.md` kurallarını ezmez; onları besler.

## 0. Akış özeti

1. **Model tarifi** yaz (§1-4). Kart tarifi ve 3B kararı bu tarifden çıkar.
2. **2B kart** üret ve onaylat (`gorsel nesne`, stres testi en az 2 poz/ışık). Tasarım burada kilitlenir.
3. **3B yolunu seç** (§5): parametrik Blender, görselden 3B, hazır kütüphane ya da karma.
4. **3B kaynak** gerekiyorsa onaylı 2B tasarımdan türet (§6).
5. **Kalite kapısı** (§7): üç açılı önizleme onaylı 2B kartla yan yana; geçmeyen model kilitlenmez.

## 1. Altın kural: önce kesin fonksiyonel nesne adı

- Her İngilizce tarif nesnenin kesin fonksiyonel adıyla başlar ve ad tarifte bir kez daha tekrar eder:
  `17th-century brass-and-glass hourglass`, `cast-bronze naval cannon on a wooden truck carriage`,
  `hand-forged iron oil lantern`.
- Nesne adını atlayıp yalnız parça adı yazmak yasaktır. `upper bulb, lower bulb` tek başına modeli elektrik ampulüne
  götürür; `hourglass with two hand-blown glass bulbs` doğru yoldur.
- Çok anlamlı adları belirginleştir: `bulb` → `glass bulb of the hourglass`, `barrel` → `cannon barrel` / `wooden
  barrel (cask)`, `chest` → `iron-bound sea chest`, `glass` → `drinking glass` / `glass pane`.
- Sözcük sırası sabittir (FLUX baştaki sözcüklere daha çok ağırlık verir):

  `[dönem] [malzeme + üretim tekniği] [fonksiyonel ad], [gerçek boyut], [anatomi], [işlev durumu], [yıpranma], [dışlananlar]`

  Örnek: `17th-century hand-blown glass and turned oak hourglass, 28 cm tall tabletop hourglass, two clear glass bulbs
  joined at a narrow waist, held between round oak top and base plates by four turned oak pillars, fine golden sand
  half run through, light wear on the plates, no metal screws, no electric parts`.

## 2. Çalışma anatomisi

Bir prop'u yalnız rengiyle değil, nasıl çalıştığı ve parçalarının nasıl birleştiğiyle tarif et. Her tarif şu üç
katmanı taşır:

| Katman | Ne yazılır | Örnek |
|---|---|---|
| Gövde / iskelet | taşıyıcı parçalar, birleşim yöntemi | tablalar ve sütunlar, menteşe, perçin, kama, dikiş, lehim, zıvana |
| İşlev / içerik | nesnenin çalışırken ne yaptığı, iç durumu | dar boğazdan akan kum, kundakta duran namlu, yanan fitil |
| Etkileşim noktası | elin ya da başka nesnenin değdiği yer | kulp, tetik, kapak mandalı, sap; aşınma buradan başlar |

**Yön (oryantasyon):** her prop'un bir **fonksiyonel önü** vardır ve tarifte yazılır. Top: namlu ağzı ileri ve dışa
(lumbuzdan dışarı), kuyruk topuzu geriye. Fener: kapı paneli kameraya. Kitap: sırt ya da kapak, plana göre. Görsel
modeli yönü kendiliğinden doğru kurmaz; `muzzle pointing forward, away from the deck` gibi açık yazılır.

**Simetri:** ekseninde dönen nesneler (kum saati, şişe, fener gövdesi, namlu, sütun) dönel simetrik, kutu nesneler
ayna simetrik tarif edilir. Simetri bozuksa (kırık kulp, eğik kapak) bunu açıkça yaz; yoksa model rastgele bozar.

**Ölçek:** gerçek dünya boyutu zorunludur ve metrik yazılır (`28 cm tall`, `2.4 m long barrel`). Ölçek iki yerde
kullanılır: istemde orantı için, Blender'da metre birimi olarak. Kontrol: prop 1,75 m'lik insan silueti yanında
inandırıcı mı (§7).

### Sık kullanılan prop'lar için anatomi notları

| Prop | Mutlaka bulunur | Sık yapılan hata |
|---|---|---|
| Kum saati (17. yy) | iki üflenmiş cam hazne, dar boğaz, iki tabla, 3-4 torna sütun, ince kum | ampul, metal vida, tek hazne, kum yok |
| Deniz topu, kundaklı | dökme namlu, kulaklar (trunnion) kundağın yanaklarında, dört ahşap teker, kama, bağlama halatı | namlu ters, teker yok ya da kauçuk teker, kulaksız namlu |
| Yağ / mum feneri | delikli teneke ya da demir gövde, boynuz ya da cam paneller, havalandırmalı konik başlık, halka sap | elektrik feneri, LED parıltı, modern cam silindir |
| Kodeks / folyo kitap | ahşap kapaklar üstü deri, sırtta kabarık bantlar, köşe koruyucular, kopçalar | ciltsiz kâğıt deste, modern karton kapak, yazı fontu |
| Pusula (gemi) | ahşap kutu, kardan askısı, kadran kartı, cam kapak | dijital ekran, plastik gövde |
| Sandık | ahşap gövde, demir köşebent ve şeritler, menteşe, kilit dili, taşıma halkaları | modern menteşe, vida başı |
| Modern el cihazı (tablet) | dayanıklı kasa, ekran camı, port kapakları, gerçek boyut (`11-inch`) | gerçek marka logosu, okunur arayüz metni |

## 3. Dönem ve malzeme disiplini (CMF: renk, malzeme, yüzey)

- Malzemeyi üretim tekniğiyle birlikte yaz: `hand-blown slightly wavy clear glass`, `turned aged brass with dark
  patina`, `oiled oak timber`, `hand-tooled oxblood leather`, `sand-cast bronze with pitted surface`.
- **Yıpranma hikâye anlatır:** aşınma elin değdiği yerde (sap, kapak kenarı), pas ve küf nemin toplandığı yerde (alt
  kenar, perçin çevresi), solma güneşe bakan yüzde olur. `evenly weathered` yerine nereden ve neden yıprandığını yaz.
- Dönem dışlama listesi negatife ve tarifin sonuna girer:

| Dönem | Dışlananlar |
|---|---|
| 17. yüzyıl ve öncesi | `electric bulb, filament, LED, plastic, chrome plating, stainless steel, Phillips screw, hex bolt, rubber tyre, printed label, barcode, modern typeface` |
| 18-19. yüzyıl | yukarıdakiler + dönemine göre: elektrik 1880 öncesi yok, plastik yok, çelik vida başları sınırlı |
| Günümüz | gerçek marka logosu, okunur gerçek arayüz, telifli karakter (kırmızı çizgi: logo yalnız izinle, kodla bindirilir) |

- Dönemi bilinmeyen ya da karışık bir malzeme gerekiyorsa tahmin etme: yönetmene sor, kararı karta yaz.

## 4. Model tarifi şablonu

Her nesne kartı için önce bu tarifi yaz; 2B istem, 3B yol seçimi ve Blender ölçüleri buradan çıkar. (Kod bu bloğu
henüz okumuyor; şimdilik kartın notuna ve STATE.md'ye yazılır, istem elle türetilir.)

```yaml
ad: kum_saati                     # kart kimliği
fonksiyonel_ad: 17th-century brass-and-glass hourglass
donem: 1650-1700, Ottoman naval
boyut_m: {yukseklik: 0.28, genislik: 0.12, derinlik: 0.12}
on_yon: dönel simetrik (ön yok)   # top için: "namlu ağzı +Y, lumbuzdan dışarı"
parcalar: [ust_tabla, alt_tabla, sutun x4, cam_hazne x2, kum]
malzeme: {tabla: turned oak, sutun: turned oak, hazne: hand-blown clear glass, kum: fine golden sand}
islev_durumu: kumun yarısı akmış
yipranma: tablalarda el aşınması, camda hafif dalga
dislananlar: [electric bulb, filament, metal screws, plastic]
kadrajlar: [CU sc03_sh02, MS sc05_sh01]   # en yakın plan detay seviyesini belirler
3b_yolu: parametrik                # parametrik | gorselden | kutuphane | karma (bkz. §5)
seffaf_parca: [cam_hazne]
ince_parca: []
```

**Detay seviyesi en yakın plandan gelir:** prop yalnız geniş planda görünüyorsa siluet ve ana renk yeter; yakın planda
görünüyorsa birleşim yerleri, yüzey dokusu ve yıpranma da modellenir. Görünmeyecek detaya zaman harcama.

## 5. 3B yolu: nesne türüne göre karar

Görselden 3B (Hunyuan3D) tek bir görselden şekil tahmin eder: arka yüzleri uydurur, ince parçaları eritir, sonucu tek
parça mesh olarak ve UV/doku olmadan verir (`ogrenilenler.md` §33). Bu yüzden her prop'a uygun değildir.

| Nesne türü | Örnek | Yol | Neden |
|---|---|---|---|
| Dönel simetrik | kum saati, şişe, namlu, sütun, fener gövdesi, vazo | **Parametrik Blender**: profil eğrisi + döndürme (Screw/Lathe) | profilden kesin geometri; yapay zekâ simetriyi bozar |
| Kutu / sert yüzey | sandık, kitap, kutu, masa, tabela, tablet | **Parametrik Blender** (kutu + pah + kenar yuvarlatma) | düz yüzeyler ve keskin kenarlar görselden 3B'de yumuşar |
| İnce / tel parçalı | halat, zincir, teçhizat, tel kafes, tekerlek telleri, gözlük çerçevesi | **Parametrik Blender** (eğri + kalınlık) | ince parçalar görselden 3B'de erir ya da boruya döner |
| Saydam / yansıtıcı / ışıklı | cam, ayna, krom, alev, ekran | **Parametrik** ya da karma: geometri modellenir, cam ve ışık malzeme olarak verilir | görselden 3B saydamlığı opak katıya çevirir |
| Çok parçalı mekanik | kundaklı top, menteşeli kapak, çark, makara | **Karma**: ana gövde görselden 3B ya da parametrik, hareketli parçalar ayrı ve adlı | parçalar ayrı olmazsa animasyon ve düzeltme imkânsız |
| Organik | karakter, hayvan, ağaç, meyve, kumaş yığını | **Görselden 3B** (ya da Mixamo/Meshy/kütüphane) | parametrik modelleme pahalı, yapay zekâ burada güçlü |
| Genel, dönemsiz | taş, kütük, fıçı, basit mobilya | **Kütüphane**: `blender kaynak polyhaven --tur model` (CC0, `rights.json`'a yazılır) | hazırı varsa üretme |
| İç mekân, güverte, kamara | top güvertesi, kamara, atölye | **Blender Master Set** + `floorplan` (`blender-sahne.md`), gerçek metre ölçüsü | tek kare görselden 3B iç mekân kuramaz |

Parametrik modellerde parçalar **adlı** (`govde`, `sutun_1`, `cam_hazne_ust`), birim **metre**, pivot **tabanın ortası**,
taban **z = 0** üzerinde, malzemeler PBR olur. Çalışan örnek: `blender donanim` (`ogrenilenler.md` §33).

## 6. 3B kaynak görseli (yalnız "görselden" ve "karma" yolunda)

- **Tasarım kaynağı onaylı 2B karttır.** 3B kaynak, kilitli 2B referansla aynı nesneyi göstermelidir. Metinden sıfırdan
  yeni bir görsel üretilirse tasarım değişir (`ogrenilenler.md` §30 açığı); bu durumda kaynağı 2B kartla yan yana koyup
  yönetmene göster.
- Tek nesne, kesilmeden, 3/4 açıdan, düz ve gölgesiz stüdyo fonu. Fon tonu nesneyle **zıt** olmalı: koyu nesne açık gri
  fonda, açık renkli, beyaz, gümüş ya da cam nesne orta-koyu gri fonda. Fon ile nesne aynı tondaysa arka plan kesimi
  nesneden parça koparır.
- 3B kaynağa girmez: duman, alev, sis, su dalgası, parlak hale, ışın, yansıma, kaide, masa, zemin gölgesi. Bunlar
  görselden 3B'de katı levhaya döner. Alev, duman ve su ayrı VFX katmanıdır (`references/vfx-kompozit.md`).
- Saydam parçalar 3B kaynakta saydam gösterilmez; buzlu ya da opak siluet olarak gösterilir, saydamlık Blender'da
  malzemeyle verilir.
- Karakter kartı üç görünümlüyse yalnız tek görünüm kaynağa girer (kod bunu `__kart__` kartlarında zaten yapar).

## 7. Kalite kapısı (model kilitlenmeden önce)

Üç açılı önizlemeyi (`<ad>__glb_onizleme/kareler`) Read ile aç ve onaylı 2B kartla yan yana denetle:

| Denetim | Geçer |
|---|---|
| Kimlik | 2B karttaki aynı nesne: siluet, parça sayısı, oranlar |
| Yön | fonksiyonel ön tarifteki yönde; namlu, sap ve kapak doğru tarafta |
| Ölçek | metre biriminde, 1,75 m insan siluetine göre inandırıcı |
| İnce parçalar | erimiş ya da boruya dönmüş parça yok |
| Artık | zemin tablası, kaide ya da fon parçası yok |
| Saydam / ışıklı parçalar | malzeme olarak verilmiş, opak katı değil |
| Dönem | dışlama listesindeki hiçbir iz yok |
| Parçalar | hareket edecek ya da düzeltilecek parçalar ayrı ve adlı |

Geçmeyen modeli kilitleme. Önce kaynağı ya da yolu değiştir (§5); aynı yolla tekrar tekrar üretme. Kilit yönetmenin
kararıdır (`blender glb-al`); hata sınıfı (`object-integrity`, `prop-physics`) not edilir.

## 8. Koda düşen işler (uygulama durumu)

### Tamamlananlar (Faz 1, 2.11.0)
- **Onaylı 2B karttan 3B kaynak (`gorsel glb`):** yalnızca `__foto__` kartlarında değil, tüm onaylı 2B referans kartlarından `edit` motoruyla `__3d_kaynak.png` türetilir (karakter üç görünümlü `__kart__` ise tek görünüm kırpılır); onaylı 2B kart yoksa açık uyarıyla `t2i` yedeğe düşülür.
- **Zıt fon otomasyonu (`_glb_zit_fon`):** parlak/açık renkli veya saydam nesnelerde (parlaklık ölçümü veya `white`, `porcelain`, `ivory`, `glass`, `crystal`, `silver`, `chrome`, `pearl`, `cream`, `ceramic` anahtar sözcükleri) orta-koyu mat gri, koyu nesnelerde açık mat gri stüdyo fonu otomatik seçilir.
- **Arka plan kesimi ve sağlık denetimi (`_glb_kamera.py`):** çevrimdışı önbellekli `rembg` (`bria-rmbg` / `u2net`) birincil yol, CIE-Lab kenar medyanı + taşma dolgusu + alt gölge bandı budama yedek yoldur; `maske_saglik_kontrol` sonuçları `CUTOUT_RAPOR:` / `CUTOUT_UYARI:` ile raporlanır.
- **GUI `.cutout.png` önizleme:** `<ad>.cutout.png` dosyası `.glb` yanına kaydedilir ve CastGallery/CastCard üzerinde 3B önizlemelerle birlikte tıklanabilir önizleme olarak açılır.
- **Çözünürlük varsayılanı ve yedekleme:** `config.json -> glb.cozunurluk` (varsayılan **`384`**, 02.12.2026 M5 Max 256/384/512 ölçümüyle doğrulandı; bkz. `ogrenilenler.md` §48); mevcut `.glb` üzerine yazılmadan önce `<ad>.glb.bak` olarak yedeklenir.
- **Dönem dışlama ve önizleme kadrajı:** 17. yüzyıl dönem dışlama kuralları 3B kaynak istemine işlenir; uzun prop'ların üst/alt kenarının kırpılmaması için önizleme kamera mesafesi (`dist = 2.75`) artırıldı.

### Açık kalanlar (Faz 2)
- **Parametrik Blender `prop-kur`:** dönel simetrik, kutu/sert yüzey ve ince parçalı prop'lar (§5) için otomatik parametrik Blender kurulumu henüz koda bağlanmadı.
- **YAML model tarifi (§4) otomatik yönlendirme:** model tarifi bloğu kod tarafından okunmuyor; `3b_yolu` kararı henüz otomatik yönlendirilmiyor.
- **PBR doku pişirme:** görselden 3B (Hunyuan3D) çıktısı ham geometri verir; dokulu yüzey için Blender'da malzeme atama veya doku pişirme adımı gerekir.
