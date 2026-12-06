# ROCKET YARD — Oyun Tasarım Dokümanı (GDD v2.0)

**1–10 Kişilik Co-op Mahkum Adası, Kaçakçılık, Gece Teknesi Ticareti ve Roketle Kaçış Simülasyonu**

- **Oyuncu Sayısı:** 1 – 10 Co-op (Listen Server / Steam P2P)
- **Oyun Motoru:** Unreal Engine 5.8 (`5.8.4`) — C++ Base + Blueprint Child + DataTable Modüler Mimari
- **Görsel Stil:** Stilize / Low-Poly
- **İlham Kaynakları:** Schedule 1, Sea of Thieves (SoT), R.E.P.O, Liar's Bar

---

## 1. Yüksek Konsept ve Temel Döngü (20 Dakikalık Gün)
Bir oyun günü gerçek zamanda **20 dakika** sürer:
- **Gündüz (`12 dk` / `720 sn`):** Sabah gardiyanlar büyük bir gemiyle adaya gelir. Mahkumlar 4 iş kolunda çalışarak günlük kaynak kotasını doldurur ve nadir/kaçak eşyalar bulur.
- **Akşam Geçişi (Köprü & Dedektör):** Gündüz bitiminde oyuncular, ana adaya köprüyle bağlı olan **Mini Koğuş Adası**'na (küçük ahşap evler ve ortada kamp ateşi) geçer. Geçişte dedektörden geçilir.
- **Gece (`8 dk` / `480 sn`):** Mini koğuş adasına her gece farklı bir temalı tekne yanaşır. Oyuncular çaldıkları kaçak malları tekneye satar, parayı **Ortak Kasa**'ya veya **Kişisel Cep**'e atar ve gardiyan gemisinden bağımsız olarak gelen **Kara Borsa Teknesi**'nden roket parçası alır.

---

## 2. Dört İş Kolu ve Çoklu Günlük Kota
Sabah gardiyanların belirlediği günlük teslimat hedefleri **çoklu kaynak bazlıdır** (ör. *50 Odun, 20 Taş, 30 Saman, X Balık* — değerler `DT_DailyQuotas` tablosundan sonradan kolayca değiştirilebilir).

| İş Kolu | Normal Kota Ürünü | Nadir / Kaçak Buluntu (Örnek) | Mini Mekanik |
| :--- | :--- | :--- | :--- |
| **Odunculuk** | Odun, kereste | Altın kesesi, nadir reçine | Balta açısı & devrilme yönü |
| **Madencilik** | Taş, kömür, demir | Elmas, uranyum parçası | Zayıf noktaya ritmik kazma vuruşu |
| **Tarım** | Saman, patates, mısır | Yasaklı egzotik bitki | Ekim, sulama & hasat zamanlaması |
| **Balıkçılık** | Sıradan balık, yengeç | Altın yutmuş balık, antik sikke | Olta gerilimi & zamanlama barı |

---

## 3. Değerli Buluntu, Şüphe Barı ve Dedektör Mini-Oyunu
Çalışırken nadir/değerli bir eşya çıktığında oyuncu anlık karar verir:
1. **Gardiyana Teslim Et:** Oyuncunun **Şüphe Barı** azalır ve günlük kotaya katkı sağlar.
2. **Çal / Sakla:** Eşya gizli zulaya alınır. Akşam köprüden Mini Koğuş Adası'na geçerken **Dedektör Kontrolü** başlar:
   - *Schedule 1* polis arama mekaniğine benzer şekilde, hareketli bir ibrede **yeşil bölgeyi (sweet spot)** tutturma mini-oyunu oynanır.
   - Başarılı olursa kaçak mal fark edilmeden koğuş adasına geçirilir; başarısız olursa mala el konur ve şüphe artar.

---

## 4. Mini Koğuş Adası & Temalı Gece Tekneleri
- **Mekan:** Ana adaya bir köprüyle bağlanan küçük bir ada; etrafta küçük ahşap koğuş evleri, ortada toplanma/kamp ateşi bulunur.
- **Her Gece Farklı Tekne:** Gece boyunca kıyıya her akşam farklı bir alıcı tekne yanaşır ve her teknenin ürün bazlı alış fiyatı farklıdır (`DT_NightBoats` ile yönetilir):
  - **Mafya Teknesi:** Örneğin elması `$300` karşılığında alır, silah/metal parçalarına yüksek öder.
  - **Dansöz Teknesi:** Örneğin elması `$500` karşılığında alır, lüks/egzotik ürünlere yüksek öder.
  - **Esrarkeş Teknesi:** Yasaklı egzotik bitkilere en yüksek fiyatı verir.
  - **Alkolik Teknesi:** Fermente/tarım ürünlerine ve nadir içeceklere yüksek fiyat verir.
  - *(Yeni tekneler ve fiyat çarpanları `DT_NightBoats` tablosuna satır eklenerek koda dokunmadan eklenebilir.)*

---

## 5. Bağımsız Kara Borsa Teknesi (Black Market Boat)
- **Konum:** Gardiyan Gemisi'nden tamamen bağımsız, kıyıya yanaşan ayrı bir **Kara Borsa Teknesi**'dir.
- **Erişim Mekaniği:** Oyuncular doğrudan Kara Borsa Teknesi'ne giderek tekneyle etkileşime girer ve gardiyanlara yakalanmadan alışveriş yapar *(su altı tüneli kaldırıldı)*.
- **İçerik (`DT_BlackMarket`):** Roket parçaları, koltuk yükseltmeleri ve kaçakçı ekipmanları **Ortak Kasa** (veya kişisel para) ile satın alınır.

---

## 6. Ekonomi, Sosyal Kaos & Vurunca Para Düşürme
- **Ortak Kasa vs. Kişisel Cep:** Teknelerden kazanılan para ister tüm ekibin roket için kullandığı **Ortak Kasa**'ya, ister oyuncunun kendi **Kişisel Cebine** aktarılabilir.
- **Kaos Mekaniği (Vurunca Para Düşürme):** Kişisel cebinde para taşıyan bir oyuncuya takım arkadaşı **vurduğunda (melee / itme)** cebindeki paranın bir kısmı veya tamamı yere fiziksel olarak düşer; düşen parayı başka bir oyuncu kapabilir.

---

## 7. Roket İnşası, Montaj Mini-Mekanikleri & Koltuk Kaosu
- **Parça Montajı:** Kara Borsa'dan alınan roket parçalarını birleştirmek için *Schedule 1* tarzı kısa, tatmin edici montaj mini-mekanikleri (kaynak, vida/kablo bağlama, yakıt doldurma) bulunur.
- **Ayarlanabilir Koltuk Sayısı:** Roketin koltuk kapasitesi modüler olarak artırılabilir. Örneğin **8 kişilik** bir oyunda ekip sadece **4 koltuk** monte edip ateşlemeyi başlatırsa, ilk oturan 4 kişi roketle kaçar, kalan 4 kişi adada mahsur kalır!

---

## 8. Modüler Veri Odaklı Mimari (Ekleme/Çıkarma Esnekliği)
İleride oyuna yeni iş kolu, yeni tekne, yeni eşya veya süre değişikliği kolayca yapılabilmesi için tüm sayısal değerler ve içerikler `DataTable` / `DataAsset` yapısında tutulur:
- `DT_DailyQuotas`: Günlük çoklu kaynak kotaları (odun, taş, saman, balık vb.)
- `DT_WorkDrops`: İş kollarına göre normal ve kaçak/nadir drop olasılıkları
- `DT_NightBoats`: Gece tekneleri, spawn ağırlıkları ve ürün bazlı alış fiyatları
- `DT_BlackMarket`: Bağımsız Kara Borsa Teknesi ürünleri ve fiyatları
- `DT_RocketParts`: Roket aşamaları, parça maliyetleri ve koltuk kapasite seçenekleri
