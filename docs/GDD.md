# ROCKET YARD — Oyun Tasarım Dokümanı (GDD v2.0)

**1–8 Kişilik Co-op Mahkum Adası, Kaçakçılık, Gece Teknesi Ticareti ve Roketle Kaçış Simülasyonu**

- **Oyuncu Sayısı:** 1 – 8 Co-op (Listen Server / Steam P2P)
- **Oyun Motoru:** Unreal Engine 5.8 (`5.8.4`) — C++ Base + Blueprint Child + DataTable Modüler Mimari
- **Görsel Stil:** Stilize / Low-Poly
- **İlham Kaynakları:** Schedule 1, Sea of Thieves (SoT), R.E.P.O, Liar's Bar

---

## 1. Yüksek Konsept ve Temel Döngü (29 Dakikalık Gün)
Bir oyun günü gerçek zamanda **29 dakika** sürer (süreler `DT_Economy` tablosunda):
- **Gündüz (`20 dk` / `1200 sn`):** Sabah gardiyanlar büyük bir gemiyle adaya gelir. Mahkumlar 4 iş kolunda çalışarak günlük kaynak kotasını doldurur ve nadir/kaçak eşyalar bulur.
- **Akşam Geçişi (`1 dk` / `60 sn`, Köprü & Dedektör):** Gündüz bitiminde oyuncular, ana adaya köprüyle bağlı olan **Mini Koğuş Adası**'na (küçük ahşap evler ve ortada kamp ateşi) geçer. Geçişte dedektörden geçilir.
- **Gece (`8 dk` / `480 sn`):** Mini koğuş adasına her gece farklı bir temalı tekne yanaşır. Oyuncular çaldıkları kaçak malları tekneye satar, parayı **Ortak Kasa**'ya veya **Kişisel Cep**'e atar ve gardiyan gemisinden bağımsız olarak gelen **Kara Borsa Teknesi**'nden roket parçası alır.
- *Karar (2026-12-15, K1):* gün toplam 20 dk = gündüz 12 + akşam geçişi 1 + gece 7. Akşam geçişinin 1 dakikası geceden düşüldü.
- *Karar (2026-12-26, G-172 / G-174):* gündüz 3 katına (36 dk), gece 2 katına (14 dk) çıktı. Roketin tamamı her ekip boyutunda yaklaşık 3 saat sürer; hesap `docs/tasarim/ekonomi_g172.md` dosyasında.
- *Karar (2026-12-29, G-288):* gündüz 20, akşam geçişi 1, gece 8 dakika; kaçakçı gecede en çok 4 roket parçası satar. Oyun hesapla yaklaşık 3 saat, kalkış 7. gün.
- *Karar (K4):* gardiyan gemisi, ana kara tarafındaki lacivert gemidir (haritada `GuardShip`).

---

## 2. Dört İş Kolu ve Çoklu Günlük Kota
Sabah gardiyanların belirlediği günlük teslimat hedefleri **çoklu kaynak bazlıdır** (ör. *50 Odun, 20 Taş, 30 Saman, X Balık* — değerler `DT_DailyQuotas` tablosundan sonradan kolayca değiştirilebilir).

| İş Kolu | Normal Kota Ürünü | Nadir / Kaçak Buluntu (Örnek) | Mini Mekanik |
| :--- | :--- | :--- | :--- |
| **Odunculuk** | Odun, kereste | Altın kesesi, nadir reçine | Balta açısı & devrilme yönü |
| **Madencilik** | Taş | Gümüş, altın; en derinde elmas, zümrüt | Derine inme, yatağı kırmadan önce tanıma, parlayan çatlağa isabetli vuruş |
| **Tarım** | Saman, patates, mısır | Yasaklı egzotik bitki | Ekim, sulama & hasat zamanlaması |
| **Balıkçılık** | Sıradan balık, yengeç | Altın yutmuş balık, antik sikke | Olta gerilimi & zamanlama barı |

### Kota tutmazsa (Karar 2026-12-15, K3)
- Şüphe seviyesi oyundan kalktı (G-225); kota tutmayan günün cezası açığın yarına eklenmesidir.
- **1 gün tutmazsa:** eksik kalan miktar (açık) ertesi günün kotasına eklenir.
- **2 gün üst üste tutmazsa:** ödül kesilir: o gece gece tekneleri **%25 daha az öder** (Kara Borsa fiyatları değişmez). Kesinti sabah biter.
- **3 gün üst üste tutmazsa:** ertesi gün herkesin maksimum enerjisi **%20 düşer** (100 → 80). Kota tutunca bir sonraki gün normale döner.
- **Seri:** kota bir kez tutunca sıfırlanır. Açık, eksik kalan miktarın tamamıdır; ertesi günün kendi hedefinden fazla olamaz.
- Değerler `DT_QuotaPenalty` tablosunun `Default` satırında (F6-02). Kodda sabit yok.
- *Karar notu (2026-12-16, F6-02, Kişi 1):* "Ödül mü, Kara Borsa mı" seçimi ve oranlar ekipçe değiştirilebilir; tabloyu değiştirmek yeterli.

### Kaybetme (Karar 2026-12-16, F6-02)
Ada tek yoldan kaybedilir: kota. O zaman herkesin ekranına maç sonu ekranı gelir, saat durur ve kayıt silinir; kaybedilen ada yüklenemez.
1. **Kota 5 gün üst üste tutmazsa:** müdür adayı kapatır. 4. günün gecesi herkese "SON UYARI" gelir.
2. ~~Herkes aynı anda hücredeyse~~ kaldırıldı (2026-12-29, G-286): hücreye düşmek oyunu bitirmez. Yakalanan herkes yatakhanede kendi odasına kapatılır (1–8 numara), süresi dolunca ya da kilidi açınca çıkar.
- Değer `DT_QuotaPenalty` (`LoseStreak`); 0 yapılırsa kural kapanır.

### Kayıt (F6-02)
- Host her sabah (yeni gün başlarken) adayı otomatik kaydeder: gün, ortak kasa, rokete takılı ve bekleyen parçalar, sandalyeler ve yerleri, kota serisi ve açık, her mahkumun parası, iki çantası, şüphesi ve göğüs numarası. Oyundan çıkmış oyuncular da kayda girer.
- Ana menüden "Kaydı yükle" ile host aynı günün sabahından devam eder. Oyuncular Steam kimliğiyle eşleşir.

---

## 3. Değerli Buluntu ve Dedektör Mini-Oyunu
Çalışırken nadir/değerli bir eşya çıktığında oyuncu anlık karar verir:
1. **Gardiyana Teslim Et:** Günlük kotaya katkı sağlar.
2. **Çal / Sakla:** Eşya bel çantasına (kaçak zula; 3 gözle başlar, tezgâhta 4, 5 ve 7 olur, X-ray çantasıyla 8; her göz tek parça, G-305) girer; doluysa yere düşer. Normal eşyalar çantaya girmez, elde ya da tuktukta taşınır (2026-12-23, G-77). Akşam köprüden Mini Koğuş Adası'na geçerken **Dedektör Kontrolü** başlar:
   - *Karar (2026-12-15, K2):* şüphe ve anında el koyma kalktı (G-224, G-225). Kapıdaki gardiyan üst araması yapar: oyuncu cebindeki malı fareyle dedektörden kaçırır; ilk kaptırmada o cep, ikincide hepsi gider, elektroşok ve hücre gelir. Gardiyan yoksa yalnız alarm çalar.
   - Kaçağı geçirmenin üç yolu var (balığın içine saklamak 2026-12-23'te kaldırıldı): **X-ray'e dayanıklı çanta**, köprüden **korkuluğun üstünden atmak** ve **sigortayı indirip** X-ray'i kapatmak (sabotaj).

---

## 4. Mini Koğuş Adası & Temalı Gece Tekneleri
- **Mekan:** Ana adaya bir köprüyle bağlanan küçük bir ada; etrafta küçük ahşap koğuş evleri, ortada toplanma/kamp ateşi bulunur.
- **Her Gece Farklı Tekne:** Gece boyunca kıyıya her akşam farklı bir alıcı tekne yanaşır ve her teknenin ürün bazlı alış fiyatı farklıdır (`DT_NightBoats` ile yönetilir):
  - **Mafya Teknesi:** Örneğin elması `$300` karşılığında alır, silah/metal parçalarına yüksek öder.
  - **Dansöz Teknesi:** Örneğin elması `$500` karşılığında alır, lüks/egzotik ürünlere yüksek öder.
  - **Hippi Teknesi:** Yasaklı egzotik bitkilere en yüksek fiyatı verir.
  - *(Yeni tekneler ve fiyat çarpanları `DT_NightBoats` tablosuna satır eklenerek koda dokunmadan eklenebilir.)*

---

## 5. Bağımsız Kara Borsa Teknesi (Black Market Boat)
- **Konum:** Gardiyan Gemisi'nden tamamen bağımsız, kıyıya yanaşan ayrı bir **Kara Borsa Teknesi**'dir.
- **Erişim Mekaniği:** Oyuncular doğrudan Kara Borsa Teknesi'ne giderek tekneyle etkileşime girer ve gardiyanlara yakalanmadan alışveriş yapar *(su altı tüneli kaldırıldı)*.
- **İçerik:** Kaçakçı ilk gece roketin sıradaki 6 parçasını, sonraki her gece 3 parça fazlasını getirir (`DT_RocketParts`, `DT_Economy`). Parça fiyatları ekibin büyüklüğüne göre değişir. Sandalye ve kaçakçı ekipmanları `DT_BlackMarket` tablosundadır. Roket parçaları ve sandalyeler **Ortak Kasa**'dan, ekipman kişisel paradan ödenir.

---

## 6. Ekonomi, Sosyal Kaos & Vurunca Para Düşürme
- **Ortak Kasa vs. Kişisel Cep:** Teknelerden kazanılan para ister tüm ekibin roket için kullandığı **Ortak Kasa**'ya, ister oyuncunun kendi **Kişisel Cebine** aktarılabilir.
- **Kaos Mekaniği (Vurunca Para Düşürme):** Kişisel cebinde para taşıyan bir oyuncuya takım arkadaşı **vurduğunda (melee / itme)** cebindeki paranın bir kısmı veya tamamı yere fiziksel olarak düşer; düşen parayı başka bir oyuncu kapabilir.

---

## 7. Roket İnşası, Montaj Mini-Mekanikleri & Koltuk Kaosu
- **Parça Montajı:** Kara Borsa'dan alınan roket parçalarını birleştirmek için *Schedule 1* tarzı kısa, tatmin edici 12 montaj işi vardır: kaynak dikişi, su terazisi ve cırcır, perçin, ipte koni indirme, boru, tank ve hortum, çip lehimi, ateşleme kabloları ve basınç testi… Roketteki iş gardiyana ses gitmesine yol açmaz. Ayrıntı: `docs/tasarim/roket_teslimat_g216.md`.
- **Sandalyeler:** Roketin içine en fazla 8 sandalye taşınıp bağlanır, istenince sökülür. Örneğin **8 kişilik** bir oyunda ekip sadece **4 sandalye** bağlayıp ateşlemeyi başlatırsa, ilk oturan 4 kişi roketle kaçar, kalan 4 kişi adada mahsur kalır!

---

## 8. Modüler Veri Odaklı Mimari (Ekleme/Çıkarma Esnekliği)
İleride oyuna yeni iş kolu, yeni tekne, yeni eşya veya süre değişikliği kolayca yapılabilmesi için tüm sayısal değerler ve içerikler `DataTable` / `DataAsset` yapısında tutulur:
- `DT_DailyQuotas`: Günlük çoklu kaynak kotaları (odun, taş, saman, balık vb.)
- `DT_WorkDrops`: İş kollarına göre normal ve kaçak/nadir drop olasılıkları
- `DT_NightBoats`: Gece tekneleri, spawn ağırlıkları ve ürün bazlı alış fiyatları
- `DT_BlackMarket`: Bağımsız Kara Borsa Teknesi ürünleri ve fiyatları
- `DT_RocketParts`: Roketin 12 parçası, sırası ve fiyatları
