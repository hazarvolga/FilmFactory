# Kurgucu stilleri

Yönetmen stilleri `capp/directors-styles.md`'de; bu dosya kurgucuların çalışma ilkelerini ve bunların
`dinamik fragman --stil` ön ayarlarına nasıl çevrildiğini anlatır. Stiller teknik ve tavırdır, kopyalanacak sahneler
değil: bir kurgucunun adını kullanmak, onun filmlerindeki kesmeleri taklit etmek demek değildir. Aşağıdaki özetler
kurgucuların yaygın bilinen röportaj, kitap ve filmlerinden çıkarılmış genellemelerdir; tek bir filme indirgeme.

## Ortak temel: Murch'ün altı kuralı (feda hiyerarşisi)

Walter Murch ("In the Blink of an Eye") altı kriteri bir puan kartı olarak değil, aşağıdan yukarı bir
**feda hiyerarşisi** olarak kurar: ideal kesme altısını birden tutturur; çakışırsa alttan feda edilir.
Öncelik sırası: **duygu** (%51, asla feda edilmez), **hikâye** (%23, neredeyse hiç), **ritim** (%10,
zorlarsa), **göz izi** (%7), iki boyutlu ekran düzlemi / 180° aks (%5), üç boyutlu mekân sürekliliği (%4,
ilk feda edilecek). Doğru duyguyu veren ama aksı kıran kesme, aksa sadık ama duygusu ölü kesmeden iyidir.
Kesme, seyircinin göz kırpacağı ana, yani bir düşüncenin bittiği yere düşer. Paketin seçim mantığı bu
sırayı izler: duygu etiketi > hikâye konumu > vuruş > hareket enerjisi.

**J/L kesme ilkesi:** J-cut (sonraki ses önce) ve L-cut (önceki ses yeni karede sarkar) sabit duygu
etiketleri değil, işlevsel ses yerleştirme araçlarıdır; etkiyi iki sahnenin içeriği belirler.

## Stiller ve ön ayarlar

| `--stil` | Kurgucu (bilinen işbirliği) | İlke | Paketteki karşılığı |
|---|---|---|---|
| `fragman-evi` | Fragman stüdyoları | Üç perde, hızlanan montaj, karartma + darbe, başlık kartı | Varsayılan yapı |
| `murch` | Walter Murch (Coppola, Minghella) | Duygu her şeyin üstünde; kesme düşüncenin sonunda; ses kurguyu taşır | Uzun kesme (×1,3), az efekt, en yüksek duygu ve hikâye ağırlığı |
| `schoonmaker` | Thelma Schoonmaker (Scorsese) | Müziğe yaslanan montaj, dondurulmuş kare, ani hız değişimi, enerji | Donma (`dondur`), flaş, itme; yüksek efekt oranı |
| `kahn` | Michael Kahn (Spielberg) | Klasik görünmez kurgu; gerilimi uzatıp tek bir kesmede patlatmak | Uzun kesme (×1,4), sade, güçlü hikâye sırası |
| `menke` | Sally Menke (Tarantino) | Doğrusal olmayan bölümler, uzun gerilim, müzikle ironik karşıtlık | Hikâye sırası gevşek, dondurma, darbe yok |
| `lee-smith` | Lee Smith (Nolan) | Paralel kurgu: iki-üç zaman çizgisi aynı doruğa doğru sıklaşarak kesilir | Montajda hikâyenin iki yarısı dönüşümlü kesilir |
| `sixel` | Margaret Sixel (Miller) | Çok hızlı kesmede bile okunurluk: özne kadraj merkezinde, göz izi korunur | Çok kısa kesme (×0,6), sarsıntı/itme; çekimde özneyi merkeze kur |
| `walker` | Joe Walker (Villeneuve) | Sabır, uzun tutuşlar, sesin ve sessizliğin baskısı, nadir ama ağır vuruş | Çok uzun kesme (×2), efekt yok, montaj enerjisi düşük |
| `machliss` | Paul Machliss (Wright) | Her eylem müziğe kilitli: kapı, adım, silah vuruşta | Kesmeler tam vuruş katında, flaş |
| `allen` | Dede Allen (Penn, Lumet) | Şok kesme, ses bindirmeleri (J/L), klasik kuralları bilerek kırmak | Glitch ve flaş geçiş, kısa kesme |
| `eisenstein` | Sergey Eisenstein (Sovyet montajı) | Çarpışma montajı: anlam iki planın çatışmasından doğar | Montajda yüksek/düşük enerji dönüşümlü, hikâye sırası serbest |

```bash
python3 $S/sinema.py dinamik fragman $F --muzik 06_ses/muzik/MX_tam.wav --stil walker --dry-run
python3 $S/sinema.py dinamik fragman $F --muzik 06_ses/muzik/MX_tam.wav --stil lee-smith --kartlar "..."
```

## Türe göre öneri

| Tür | İlk deneme | Alternatif |
|---|---|---|
| Bilimkurgu korku fragmanı | `walker` kurulum hissi + `fragman-evi` | `lee-smith` (iki hat: içerisi / dışarısı) |
| Aksiyon | `sixel` | `machliss` (müzik baskınsa) |
| Psikolojik dram | `murch` | `kahn` |
| Suç / kara mizah | `schoonmaker` | `menke` |
| Deneysel, sanat filmi | `eisenstein` | `allen` |

## Kurgucu ajan için çalışma kuralları

1. Önce bütün anları gör (`dinamik anlar`), sonra kes. Sevdiğin ana bağlanma; hikâyeye hizmet etmiyorsa çıkar.
2. Her kesmeye sor: bu kesme bir duygu mu değiştiriyor, bilgi mi veriyor, ritim mi kuruyor? Hiçbiri değilse gereksiz.
3. Eyleme kes (hareketin ortasında), bakışa kes (bakılan şeye), sese kes (sonraki planın sesi önce gelsin: J kesme).
4. Korku: sessiz-sessiz-patlama. Patlamadan önceki sessizlik, patlamadan daha önemlidir; karartmayı vuruştan önce koy.
5. Göz izi: art arda iki hızlı planda öznenin ekrandaki yeri yakın olsun (`sixel`); uzaksa seyirci kaybolur.
6. Stil bir başlangıçtır: farklı `--stil` ve `--seed` ile 2-3 sürüm üret, yönetmenle karşılaştır, kazanan planı sakla.
