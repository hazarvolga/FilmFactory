# Endüstriyel Ürün ve Film Prop Tasarımı (2B / 3B Üretim Kılavuzu)

Bu referans, `sinema-studyo` içinde **Nesneler (`objects`)** ve **3B `.glb` prop üretimi** sırasında fiziksel tutarsızlıkları (ör. kum saatinin Edison ampulü çıkması, top namlularının ters bakması, dönem dışı malzeme karışımı) önlemek için uyulması gereken endüstriyel tasarım ilkelerini tanımlar.

## 1. Altın Kural: Önce Kesin Fonksiyonel Nesne Adı
- Her İngilizce nesne tarifi **mutlaka nesnenin kesin fonksiyonel adıyla** başlar (`17th-century brass-and-glass hourglass`, `cast-bronze naval cannon`, `hand-forged iron oil lantern`).
- Nesne adını atlayıp yalnızca parça adları yazmak yasaktır (ör. `hourglass` demeden `upper bulb, lower bulb` yazmak görsel modelinin bunu elektrik ampulü sanmasına yol açar).

## 2. Çalışma Anatomisi ve Simetri
Bir prop'u yalnızca dış rengiyle değil, **nasıl çalıştığı ve parçalarının nasıl birleştiğiyle** tarif et:
- **Gövde / İskelet:** Üst-alt tablalar, dikey sütunlar, menteşeler, perçinler, kulp veya ayak bağlantıları.
- **İçerik / İşlev:** Kum saatinde dar boğazdan akan ince altın kum; kitapta sırt dikişi, köşe pirinç koruyucular ve eskitilmiş kâğıt sayfalar; topta tekerlekli ahşap kundak, kamalar ve dışa bakan namlu.
- **Ölçek:** Gerçek dünya boyutu mutlaka belirtilir (`28 cm tall tabletop hourglass`, `heavy folio codex 35 cm tall`, `hand-held 11-inch rugged tablet`).

## 3. Dönem ve Malzeme Disiplini
- Malzeme yüzeyini üretim tekniğiyle birlikte yaz: `hand-blown slightly wavy clear glass`, `turned aged brass with dark patina`, `oiled oak timber`, `hand-tooled oxblood leather`.
- 17. yüzyıl gibi tarihsel dönemlerde modern endüstriyel izler (Edison filamanı, plastik, krom kaplama, modern vida başı, LED) kesinlikle dışlanır.

## 4. 3B Üretim (`.glb`) İçin Temiz Geometri Kuralı
- 3B kaynak görseli (`__3d_kaynak.png`) tek parça, düz açık gri stüdyo fonunda, 3/4 açıdan ve kesilmeden üretilir.
- Duman, alev, sis, su dalgası, parlak haleler ve kaide/masa eklentisi 3B kaynak istemine sokulmaz (Image-to-3D bunları katı levhaya dönüştürür).
- Çoklu ve mekanik iç mekânlar (top güvertesi, kamara) tek kare Image-to-3D yerine **Blender 3B Set & Kat Planı** üzerinden gerçek metre ölçüsüyle kurulur.
