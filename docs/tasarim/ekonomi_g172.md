# Ekonomi (G-172)

**Hedef:** Kaç kişi oynarsa oynasın roketin tamamı yaklaşık 3 saat sürsün, ilk alet 15–20 dakikada gelsin, hiçbir iş diğerlerini gereksiz kılmasın.

Sayılar `Tools/Tests/economy_g172.py` ile bulundu. Betik tabloları (`Content/Data/*.csv`) okur, geliri, gideri ve oyun süresini hesaplar.
**Bir işin kaç saniye sürdüğü koddan tahmin edildi, oyuncularla ölçülmedi.** Süreler bu yüzden karşılaştırma içindir. Gerçek oyunda sapma çıkarsa önce betiğin başındaki `TIMES` düzeltilir, sonra tablolar.

Örnek alınan eğri: kota her gün büyür (Lethal Company), ilk alımlar ucuz ve erkendir, her seviye bir öncekinin yaklaşık iki katıdır (Schedule I), ortak hedef kalabalıkla büyür ama kişi başına ucuzlar (REPO).

## 1. Formül

| | Hesap |
| :--- | :--- |
| Roket parçası | tablo fiyatı × ekip çarpanı, 5'in katına yuvarlanır |
| Günlük kota | tablo miktarı × ekip çarpanı × gün çarpanı × alet çarpanı |
| Kişisel giderler | tablo fiyatı, **her ekipte aynı**: alet, sepet, kantin, sandalye, kaçakçının diğer malları |

| Oyuncu | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Eski (yalnız kota) | 0,50 | 0,65 | 0,80 | 0,95 | 1,10 | 1,25 | 1,40 | 1,55 |
| **Yeni (kota + roket)** | **0,40** | **0,65** | **0,825** | **1,00** | **1,175** | **1,35** | **1,50** | **1,65** |

- Çarpan, oyun başladığından beri **aynı anda görülen en yüksek oyuncu sayısına** bakar (`AGS_IslandState::PeakPlayers`). Sunucuda durur, kaydedilir, hiç düşmez. Botlar sayılmaz.
- Sonradan gelen arkadaş kalan parçaların fiyatını hemen yükseltir. Ödenmiş parça ödenmiş kalır. O gün kotaya bir şey teslim edildiyse yeni kota ertesi sabah gelir.
- Eski kayıtta bu sayı yoktur; kayıttaki mahkum sayısı kullanılır.

## 2. Saatlik gelir (bir mahkum, aralıksız çalışma, $)

| İş | Eski, 1. seviye | Yeni, 1. seviye | Yeni, 3. | Yeni, 5. | Sınırı |
| :--- | ---: | ---: | ---: | ---: | :--- |
| Odun | 12.280 | 2.047 | 2.374 | 2.826 | yok |
| Balık | 10.426 | 2.703 | 4.056 | 5.461 | yok |
| Tarladaki kaçak otlar | 44.244 | 2.671 | – | – | günde 20 bitki, bütün ekibe 1.202 |
| Maden, 1 kişi | 26.395 | 5.385 | – | – | günde bir kez 1.526 (17 dk) |
| Maden, 4 kişi | 14.119 | 2.549 | – | – | günde bir kez 1.855 (44 dk) |
| Maden, 8 kişi | 12.561 | 2.312 | – | – | günde bir kez 2.526 (66 dk) |

Kota işi bu geliri böler: buluntuların bir kısmı kota için çalışırken de çıkar.

G-177 balık tutmayı yaklaşık %28 hızlandırdı. Fiyatlar aynı kalsaydı balık saatte 3.252 $ getirir, 8 kişilik oyun 2:49'a inerdi. Bu yüzden balıktan daha çok gümüş, daha az değerli taş çıkar; gelir hızlanmadan önceki yerinde kaldı.

## 3. Gider ($)

| Oyuncu | 1 | 2 | 4 | 6 | 8 |
| :--- | ---: | ---: | ---: | ---: | ---: |
| 1. aşama (3 parça) | 420 | 685 | 1.050 | 1.420 | 1.735 |
| 2. aşama | 780 | 1.275 | 1.950 | 2.640 | 3.225 |
| 3. aşama | 1.080 | 1.755 | 2.700 | 3.645 | 4.455 |
| 4. aşama | 1.480 | 2.405 | 3.700 | 4.995 | 6.105 |
| Sandalyeler (kişi başı 150) | 150 | 300 | 600 | 900 | 1.200 |
| **Toplam** | **3.910** | **6.420** | **10.000** | **13.600** | **16.720** |
| Kişi başı | 3.910 | 3.210 | 2.500 | 2.267 | 2.090 |
| Kişi başı, oyun saati başına | 1.156 | 1.064 | 761 | 747 | 713 |
| *Eski toplam* | *3.225* | *3.300* | *3.450* | *3.600* | *3.750* |

Aletler ve sepet (değişmedi, hepsi kişisel): 100, 250, 500, 900.

| 1. günün kotası | 1 | 2 | 4 | 6 | 8 |
| :--- | ---: | ---: | ---: | ---: | ---: |
| Odun / taş / mısır / balık | 24/12/19/9 | 39/20/31/14 | 60/30/48/22 | 81/41/65/30 | 99/50/79/36 |
| Ekibin iş gününden aldığı pay, 1. gün | %40 | %32 | %25 | %22 | %20 |
| 4. gün | %63 | %51 | %39 | %36 | %33 |
| *Eski pay, 1. gün* | *%140* | *%89* | *%66* | *%58* | *%54* |

## 4. Oyun süresi (saat:dakika)

| Oyuncu | 1 | 2 | 4 | 6 | 8 |
| :--- | ---: | ---: | ---: | ---: | ---: |
| Hızlı ekip (+%20 iş) | 2:47 | 2:47 | 2:47 | 2:47 | 2:47 |
| **Normal ekip** | **3:23** | **3:01** | **3:17** | **3:02** | **2:56** |
| Yavaş ekip (−%25 iş) | 4:57 | 4:55 | 4:08 | 3:53 | 3:51 |
| İlk alet | 9 dk | 11 dk | 11 dk | 15 dk | 9 dk |

- En erken kalkış 4. günün sabahıdır (2:47): kaçakçı bütün parçaları en erken 3. gece getirir.
- Eskiden süreyi para değil kaçakçının ziyaret sayısı belirliyordu: herkes yaklaşık 2:22'de, 8. günde bitiriyordu.
- Tek kişi daha uzun oynar, çünkü parçaları da tek başına takar.

## 5. Ne değişti

**Gün:** gündüz 12 → **36 dk**, akşam 1 dk, gece 7 → **14 dk**; bir gün 51 dk. Süreler `DT_Economy` tablosunda. Güneş, saat, tekneler, kapılar ve maden evreye ya da kalan süreye baktığı için kendiliğinden uyar.

**Kaçakçı:** her gelişinde 1 aşama → ilk gece **2 aşama**, sonraki her gece bir aşama fazla. Gece çekilişindeki ağırlığı 25 → 100: daha sık gelir. Sandalye 75 → 150.

**Kota ödülü:** gece 150 → dolan her ürün için **hemen 40**, hepsi dolduysa gece **60** (toplam 220).

| Mal (herkes / en iyi alıcı) | Eski | Yeni |
| :--- | ---: | ---: |
| Elmas | 500 / 1.000 | aynı |
| Zümrüt | 900 / 1.800 | 650 / 1.300 |
| Volkan elması | 400 / 800 | 350 / 700 |
| İnci | 320 / 640 | 140 / 280 |
| Altın kolye | 220 / 440 | 110 / 220 |
| Yakut | 210 / 420 | 90 / 180 |
| Altın saat | 180 / 360 | 90 / 180 |
| Kaçak rom | 210 / 420 | 80 / 160 |
| Altın külçe | 180 / 360 | 60 / 120 |
| Altın diş | 160 / 320 | 50 / 100 |
| Gümüş | 90 / 180 | 25 / 50 |
| Ot: yeşil, mor, altın | 120, 190, 380 / 240, 380, 760 | 25, 45, 110 / 50, 90, 220 |

| Kaynak | Eski | Yeni |
| :--- | :--- | :--- |
| Madende şans (gümüş, altın, elmas, zümrüt) | %20, 10, 2, 0,5 | %18, 6, 0,25, 0,1 |
| Madendeki tuhaf eşyalar | 250–600, altın klozet 3.000 | 45–110, altın klozet 300 |
| Madenin tartısında bir taş | 12, arabayla ×1,5 | 6, arabayla ×1,25 |
| Küçük ekibin madenindeki taş payı (1, 2, 3 kişi) | 0,45, 0,65, 0,80 | 0,70, 0,75, 0,85 |
| Ağaçtan altın saat | %18 | %6 |
| Tarladaki kaçak ot | 42 bitki, 85 sn'de yeniden | 8 bitki, 20 dk'da yeniden |
| Balıktan çıkan taşlarda gümüş, altın, yakut, inci | %30, 25, 20, 15 | %60, 18, 7, 3,5 |
| Balıktan çıkan taşlarda altın diş, elmas, zümrüt | %5, 4, 1 | %10,7, 0,6, 0,2 |
| Köpek balığından taş | 4–8 | 3–6 |
| Oltanın nadir balık artışı (2.–5. seviye) | 0,09–0,36 | 0,06–0,24 |
| Kota tabanı (odun, taş, mısır, balık) | 50, 25, 39, 20 | 60, 30, 48, 22 |
| Roketin 12 parçası | 125–425, toplam 3.150 | 300–1.400, toplam 9.400 |

## 6. Pazarlık (`DT_Haggle`)

| Reddedilen teklif | Sabır | Fiyat |
| :--- | :--- | :--- |
| Makul (şans ≥ %35) | eskisi gibi: %15 + fazla istenenin %40'ı | değişmez |
| Saçma (şans < %35), birinci | %10 daha fazla | o mal için **−%13** |
| Saçma, ikinci | %10 daha fazla | kalanından **−%22**; %40 ihtimalle o malı o gece hiç almaz |
| Saçma, üçüncü | %10 daha fazla | o malı o gece almaz |

- Kırgınlık mala ve satıcıya bağlıdır, tezgâhtaki herkes için geçerlidir: malı arkadaşına verip yeniden denemek işe yaramaz. Diğer mallar etkilenmez, ertesi gece sıfırlanır.
- Pencerede kırılan fiyat kırmızı görünür, alınmayan malda "Almıyor" yazar. Saçma teklif, gönderilmeden önce kırmızı uyarılır.

## 7. Yeni sayılar (G-201 … G-204, 2026-12-27)

Bu bölüm yukarıdaki formülün, alet fiyatlarının ve mal fiyatlarının yerine geçer; üst bölümler nereden gelindiğini göstermek için duruyor.

**Ekip çarpanı:** `1 + 0,65 × (oyuncu − 1)`. Tablolardaki kota ve roket fiyatı artık **tek kişiliktir**; 4 kişi eskisiyle aynı yerde kalsın diye eski sayılar 2,95'e bölündü.

| Oyuncu | 1 | 2 | 4 | 8 |
| :--- | ---: | ---: | ---: | ---: |
| Çarpan (eski) | 1,00 (0,40) | 1,65 (0,65) | 2,95 (1,00) | 5,55 (1,65) |
| 1. gün kotası: odun / taş / mısır / balık | 20/10/16/7 | 33/17/26/12 | 59/30/47/21 | 111/56/89/39 |
| Roketin 12 parçası | 3.185 (3.760) | 5.265 (6.120) | 9.395 (9.400) | 17.675 (15.520) |

**Mallar** (herkes / en iyi alıcı / ikinci alıcı). En iyi alıcı değerin en çok 1,5, ikincisi en az 1,25 katını öder. Pazarlıkla kimse 1,70 katını ödemez (`DT_Haggle.MostTimesValue`).

| Kademe | Mallar |
| :--- | :--- |
| Düşük, 45–95 | yeşil ot ve gümüş 45/65/60, altın diş 55/80/70, altın 70/105/90, rom 80/120/100, altın saat ve inci 90/135/115 |
| Orta, 110–180 | Mor Sis 110/165/140, altın kolye 120/180/150, yakut 140/210/175, Altın Reçine 160/240/200 |
| Nadir, 240–380 | elmas 320/480/400, volkan elması 350/525/440, zümrüt 380/570/475 |

Sahte elmas şakadır (2, sarhoş 3 verir), kademesi yoktur.

**Aletler:** üç yükseltme, 150, 350, 650. En üst seviye eski 5. seviye kadar güçlüdür; eski kayıttaki 5. seviye bugünün 4. seviyesi olur. Kota, ekibin aletleri ortalama 2. seviyeye gelince artar (%5, %10, %15).

**Hesabın gösterdiği:** Her ekip yaklaşık 2:47'de kalkar; bu, kaçakçının bütün parçaları getirebildiği en erken zamandır. Süreyi artık para değil kaçakçı belirliyor, çünkü G-196'dan beri ağır balıktan kesin mücevher çıkıyor: 1. seviye oltayla balık saatte yaklaşık 12.000 $, tarla ve maden 2.500–5.500 $ getiriyor. Bu sayılar tahmindir, oyuncularla ölçülmedi.

## 8. Gün süresi, kota ve gemiler (G-286 … G-290, G-305, 2026-12-29)

Bu bölüm kota tablosunun, gemi sırasının ve çantanın önceki sayılarının yerine geçer. Hesap: `Tools/Tests/economy_g172.py`; bir sayıyı denemek için `--set DaySeconds=1200 NightSeconds=480`. Sonuçlar tahmindir, oyuncularla ölçülmedi.

**Gemiler:** 1. gece yok. Sonra her gece iki farklı gemi; Kara Borsa 2., 4., 6. … gece (`DT_Economy`: `FirstBoatNight`, `MarketEveryNights`). Dün gelen bugün gelmez, uzun süredir gelmeyenin şansı artar.

**Oyunun süresi:** Para herkese yetiyor. Süreyi kaçakçının gelişi belirliyor: iki gecede bir gelir, gecede en çok `PartsPerNight` parça satar. 12 parça bitince bir gün sonra kalkılır.

| Gündüz / köprü / gece (dk) | Gecede parça | Kalkış günü | Oyun | Kotanın günden aldığı pay: 1. gün, 1 kişi … 8 kişi |
| :--- | ---: | ---: | ---: | :--- |
| 36 / 1 / 14 (eski) | 3 | 9 | 6:58 | %19 … %16 |
| **20 / 1 / 8 (seçilen, 2026-12-29)** | **4** | **7** | **3:05** | **%35 … %29** |
| 20 / 1 / 8 | 3 | 9 | 4:02 | %35 … %29 |
| 25 / 1 / 10 | 6 | 5 | 2:38 | %28 … %23 |
| 15 / 1 / 6 | 3 | 9 | 3:06 | %46 … %39 |

**Bir günün döngüsü (20 dakika gündüz, tek kişi):** yaklaşık 7 dakika kota, geri kalan 13 dakika maden, roket ve kaçak işleri. Beşinci gün kota 9 dakikaya yaklaşır. Gece 8 dakika: gemilere gidip satmak, almak ve dönmek.

**Kota (1. gün, odun / taş / mısır / balık).** Tablodaki sayı bir kişinindir (12/6/10/4); kişi çarpanı `DT_QuotaDayScaling.TeamFactors`.

| Oyuncu | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Çarpan | 1,00 | 1,90 | 2,75 | 3,60 | 4,40 | 5,20 | 5,95 | 6,70 |
| 1. gün | 12/6/10/4 | 23/11/19/8 | 33/17/28/11 | 43/22/36/14 | 53/26/44/18 | 62/31/52/21 | 71/36/60/24 | 80/40/67/27 |
| 5. gün | 17/8/14/6 | 32/16/27/11 | 46/23/39/15 | 60/30/50/20 | 74/37/62/25 | 87/44/73/29 | 100/50/83/33 | 113/56/94/38 |

- Günler: 1, 1,1, 1,2, 1,3, 1,4, sonra her gün +0,1; en çok 2 kat (eskisi 3,5 kat).
- Kota o an adada olan kişi sayısına göredir. Gün içinde gelen ya da giden, yalnız günün kalan kısmı kadar değiştirir; teslim edilen silinmez. Çıkan için 2 dakika beklenir, geri dönebilir. Gece değişmez, ertesi sabah yeni sayıyla başlar.
- Roket fiyatları eskisi gibi en kalabalık ana göre (`MorePerPrisoner`).

**Çanta:** 3, 4, 5, 7 göz (`DT_ToolUpgrades.BagSlots`), X-ray çantasıyla bir fazla (`DT_Economy.XRayBagSlots`). Her göz tek parça.

**Gardiyanın düşmesi:** 8–12 saniyede bir %1 (`DT_GuardRules`: `TripChance`, `TripEvery`), bir kovalamada en çok bir kez. Kovalama 22 saniyede bittiği için kovalama başına en çok yaklaşık %2. Oyuncunun yaptıkları (yüzüne don, sabun, bomba, tuvalet) hep düşürür; onlara dokunulmadı, çünkü malzeme isterler ve düşürmek işleri zaten bu.
