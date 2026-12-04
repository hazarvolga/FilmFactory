# Gerçek proje testi rehberi (2026-12-04)

Renk, Blender, karakter sayfası, göz denetimi kartı ve toparlama (Faz A-E) iki depoda main'de. Bu belge, gerçek bir filmle neyi nerede deneyeceğini ve neyin henüz denenmediğini toplar. Arayüz: SPA (5182 önizleme; günlük kullanımda kendi sunucun).

## Ne eklendi, nerede denenir

| Ne | Nerede | Nasıl dene | Dikkat |
|---|---|---|---|
| **Renk aşaması** | Yeni ekran: Kurgu ile Ses arasında "Renk" | Look DNA'dan başlangıç LUT'u kur; sahne/plan bazında güç ve ayar; önizleme; DaVinci paketi | Kaynak hep temiz (`_LOOK0`); iç renkli master `_RENK`. Master ekranında "iç renk / temiz" seçimi |
| **Blender paketi** | Blender motorlu planlarda paket kartı | QA, Atmosfer, Hava, Turntable | Atmosfer görüntüye renk basmaz; Blender 5.3 gerekir; MLX boşaltılıp başlar |
| **Karakter sayfası** | Kadro kartı → karakter sayfası | 10 panel (4 görünüm + 6 detay) üret, birleşik sayfa, panel düzelt, kilitle | FLUX işi: ön kontrol + onay penceresi. Kilitli sayfa değişmez, düzeltme yeni sürüm açar |
| **Göz denetimi karar kartı** | Pilot çubuğu (keyframe adımında) | Pilotu "Brief'ten otomatik ilerle" ile çalıştır; kişi sayısı/nesne uyuşmazlığında kart çıkar | Kart: neden, küçük resim, "Yeniden üret", "Bölgesel düzelt", "Kabul et (yönetmen)". Pilot kareyi kendisi kabul etmez |
| **Kadro önizleme onayı** | Kimlik kartı → FLUX önizleme | Ön kontrol, onay penceresi, sonra iş | RAM yetmezse (412) aynı pencereden yeniden dene |
| **Hikâye Kontroller sekmesi** | Hikâye ekranı | Öneri terfisi, sahne sırası, MLX yönetimi, proje temizliği | Onaylı senaryoda sıra değişince bayatlık uyarısı |
| **Lisans raporu** | Teslim / `lisans` | Hunyuan3D GLB kullanıldıysa ve bölge AB/Birleşik Krallık/Güney Kore ya da boşsa uyarı | Uyarıdır, teslimi durdurmaz |
| **Bellek devri** | Çekim kuyruğu | Çekilecek take yokken ya da DUR varken modeller boşaltılmaz | Kırmızı oy "tamam_red" olarak kaydedilir |

## Henüz gerçek veriyle denenmedi

1. İç renkli master'ın gerçek görüntüde nasıl durduğu (testler sentetik klipte).
2. Gerçek FLUX ile karakter sayfası tutarlılığı (panel zinciri mock'la test edildi).
3. Blender motorlu gerçek bir planda Atmosfer/Hava düğmeleri (Blender 5.3 duman testleri tmp klasörde geçti).
4. Göz kartının canlı görünümü (test filminde bekleyen keyframe kararı yoktu).
5. Kadro önizleme onay penceresinin canlı görünümü (test filminde karakter yok).

## Bilinen kararlar

- 24 GB boş RAM kapısı yalnız H3 çekimi için. FLUX işleri (kadro önizleme, karakter sayfası, Blender paketi) 8 GB eşiğini kullanıyor. FLUX düşük RAM'de sorun çıkarırsa bu eşik yükseltilir.
- Arka uç testleri tamamen yeşil (861). Skill ve SPA testleri yeşil.
- Ertelenen küçükler: eski ön yüzde belirteç zinciri, pilot duraklatılmışken temizlik yarışı, eski filmlerde Hunyuan tahmininin Blender klasörünü ayırt etmemesi.

## Geri bildirim için

Bir şey ters giderse: hangi ekran, hangi düğme, ekranda çıkan metin. Mümkünse ekran görüntüsü.
