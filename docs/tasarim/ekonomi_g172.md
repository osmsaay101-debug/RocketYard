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
| Balık | 10.426 | 2.687 | 4.114 | 5.617 | yok |
| Tarladaki kaçak otlar | 44.244 | 2.671 | – | – | günde 20 bitki, bütün ekibe 1.202 |
| Maden, 1 kişi | 26.395 | 5.385 | – | – | günde bir kez 1.526 (17 dk) |
| Maden, 4 kişi | 14.119 | 2.549 | – | – | günde bir kez 1.855 (44 dk) |
| Maden, 8 kişi | 12.561 | 2.312 | – | – | günde bir kez 2.526 (66 dk) |

Kota işi bu geliri böler: buluntuların bir kısmı kota için çalışırken de çıkar.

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
| Kişi başı, oyun saati başına | 1.052 | 993 | 758 | 731 | 713 |
| *Eski toplam* | *3.225* | *3.300* | *3.450* | *3.600* | *3.750* |

Aletler ve sepet (değişmedi, hepsi kişisel): 100, 250, 500, 900.

| 1. günün kotası | 1 | 2 | 4 | 6 | 8 |
| :--- | ---: | ---: | ---: | ---: | ---: |
| Odun / taş / mısır / balık | 24/12/19/9 | 39/20/31/14 | 60/30/48/22 | 81/41/65/30 | 99/50/79/36 |
| Ekibin iş gününden aldığı pay, 1. gün | %43 | %35 | %27 | %24 | %22 |
| 4. gün | %68 | %55 | %42 | %38 | %35 |
| *Eski pay, 1. gün* | *%140* | *%89* | *%66* | *%58* | *%54* |

## 4. Oyun süresi (saat:dakika)

| Oyuncu | 1 | 2 | 4 | 6 | 8 |
| :--- | ---: | ---: | ---: | ---: | ---: |
| Hızlı ekip (+%20 iş) | 2:47 | 2:47 | 2:47 | 2:47 | 2:47 |
| **Normal ekip** | **3:43** | **3:14** | **3:18** | **3:06** | **2:56** |
| Yavaş ekip (−%25 iş) | 5:02 | 4:55 | 4:19 | 3:54 | 3:51 |
| İlk alet | 10 dk | 12 dk | 13 dk | 17 dk | 11 dk |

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
| Balıktan elmas, zümrüt | %4, %1 | %1, %0,3 |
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
