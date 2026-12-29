# Roket: sipariş, helikopter, taşıma, iskele, takma (G-216 … G-219)

Kullanıcının isteği 2026-12-27. Akış:

1. **Sipariş.** Kara Borsa'da parça satın alınınca kasadan para düşer, parça "yolda" olur (`AGS_IslandState::RocketPartsOrdered`).
2. **Ertesi gece** helikopter denizden gelir, yanardağın ağzında durur, yükü paraşütle bırakır, gider (`ARocketDelivery`).
3. **Yük** roketin solundaki boşluğa iner. Ağ [E] ile açılır, parçalar paletin çevresine dizilir (`ARocketCargo`).
4. **Taşıma.** Bir oyuncu bir parça taşır, iki eli doludur, yavaşlar. Merdivenle iskeleye çıkar.
5. **Takma.** Elinde parça varken roketin üstünde parçanın yeri belirir. Orada [E]: parça yerine asılır ve o parçanın kendi oyunu başlar (`ARocketFitSpot`). Bırakıp giden, kaldığı yerden sürdürür; başkası da sürdürebilir.

Aynı aşamanın üç parçası istenen sırayla ve aynı anda üç oyuncu tarafından takılabilir. Sonraki aşama öncekinin üçü bitince açılır.

## Ölçüler (cm, roket uzayı: +Y kapı, +X oyuncunun sağı girişten bakınca, z 0 = rampanın üstü; mağara zemini z -65)

İskele (G-282'den beri) roketin sağında, merdivenin yanında bir servis kulesidir; roketin solu, arkası ve burnu açıkta durur. Döşemeler sekizgen bir halkanın kenarlarıdır: iç kenarın merkeze uzaklığı 335, dış kenarın 455. Kenar k'nin normali 45k derece (0 = +X merdiven tarafı, 90 = +Y kapı tarafı).

| Kat | Döşemenin üstü | Kenarlar | Kalkarken açılan kanat |
| :-- | :-- | :-- | :-- |
| 1 | 205 | 0, 45, 90 | Kapı köprüsü: +Y kenarı, 150 geniş, 335'ten 218'e |
| 2 | 440 | 0, 45 | Sağ ön (45°): 150 geniş, 335'ten 225'e |
| 3 | 675 | 0 | Sağ (+X): 130 geniş, 335'ten 150'ye |

Merdiven kulesi sağda: x 455…655, y -195…195. Kat sahanlığı y -195…-85, ara sahanlık y 85…195. İçteki kol (x 455…555) yukarı -Y'den +Y'ye, dıştaki kol (x 555…655) +Y'den -Y'ye çıkar. Zemin → kat 1: 270 (ara sahanlık z 70), katlar arası 235 (ara sahanlık +117,5).

Yük (-690, 0, -65) noktasına iner. Konsol (-330, 500) noktasında durur.

## Parçalar, yerleri ve oyunları

| No | Parça | Durulan yer | Tahtanın ortası (açı°, uzaklık, z) | Oyun (`Fit`) |
| --: | :-- | :-- | :-- | :-- |
| 1 | Ayaklar ve kanatlar | Zemin, sol ön | 135, 300, 120 | `Spring`: yaylı ayağı bastır, delikler hizadayken pimi iki vuruşta çak; 2 pim |
| 2 | Kuyruk sacları | Zemin, ön | 90, 200, 150 | `Seam`: iki sacın ek yerini kaynak torcuyla boydan boya izle; hızlı geçilen ya da kaçırılan yerde boşluk kalır, dönüp kapatılır |
| 3 | Kapı eşiği ve korkuluk | Kat 1, köprü | 90, 214, 262 | `Sill`: kirişin boştaki ucunu kaldır, su terazisinin kabarcığını ortaya getir; sonra iki cıvatayı cırcırla sık |
| 4 | Gövde sacları | Kat 2, sağ ön | 45, 182, 590 | `Rivet`: rulo sacı tek hamlede çekip kapat, kenardaki 4 perçini bas |
| 5 | Burun | Kat 3, sağ | 0, 118, 800 | `Cone`: ipte sallanan tek koniyi flanşa indir, oturunca kelepçeyi kapat |
| 6 | Kapı ve lombozlar | Kat 1, köprü | 90, 205, 345 | `Porthole`: camı çevirip dişleri yuvaya denk getir, içeri it; 2 cam |
| 7 | Yakıt hatları | Kat 1, merdivenin yanı | 345, 215, 345 | `Pipes`: boruları çevirip yolu birleştir, vanayı aç |
| 8 | Yalıtım ve oksijen | Kat 1, sağ ön | 62, 222, 300 | `Leak`: köpük sür, kabaran kaçağı bantla; 2 kaçak |
| 9 | Yan tanklar | Kat 1, sağ | 0, 292, 340 | `Roll`: ağır tankı sallayıp tümsekten yatağa aşır, kayışı kapat, yakıt hortumunu tak |
| 10 | Ana motor | Zemin, ön | 90, 130, 85 | `Jacks`: üç krikoyu sırayla kaldır, motoru yatırma |
| 11 | Kumanda masası ve çip | Roketin içi | masa, z 300 | `Tune`: çipi yuvaya hizalayıp bastır, 4 köşe bacağını lehimle, eski televizyonda üç düğmeyle yeşil dalgayı turuncuya oturtup 0,8 sn tut |
| 12 | Yan iticiler ve ateşleyici | Zemin, sol | 180, 285, 95 | `Ignite`: üç ateşleme kablosunu kendi rengindeki kutba tak, şalteri kaldır, basıp bırakarak ibreyi 1,6 sn yeşilde tut |

## Montaj oyunlarında ortak olanlar (G-231, G-232)

- Roketin başındaki iş **ses çıkarmaz**: gardiyan duymaz, "sessiz olun" baskını yoktur.
- Oyuna girince oyuncunun elindeki alet kendiliğinden kalkar; iş bitince, ESC ile ya da başka bir nedenle bırakınca geri gelir.
- Ekranın en altında 38 px yüksekliğinde ince bir şerit vardır: solda ne yapılacağı, sağda 2–3 kelimelik tuşlar. Yalnızca o an basılacak tuş yanar.
- El: eldiven, bilek ve mahkum tulumunun kolu; kadrajın kenarından uzanır. Çekiç sağ alt kenarda bekler, yalnızca vuruşta gelir.
- Sıradaki yer yeşil bir halkayla gösterilir; durum parçanın kendisinden okunur (akkor dikiş, kabarcık, ibre, lehim dumanı).
- Kurallar `RocketFitRules.cpp` içinde, sunucu aynı girdilerle yeniden hesaplar. Parça sayısı değişen bir oyunun eski kaydı baştan başlar.
