# Roket: sipariş, helikopter, taşıma, iskele, takma (G-216 … G-219)

Kullanıcının isteği 2026-12-27. Akış:

1. **Sipariş.** Kara Borsa'da parça satın alınınca kasadan para düşer, parça "yolda" olur (`AGS_IslandState::RocketPartsOrdered`).
2. **Ertesi gece** helikopter denizden gelir, yanardağın ağzında durur, yükü paraşütle bırakır, gider (`ARocketDelivery`).
3. **Yük** roketin solundaki boşluğa iner. Ağ [E] ile açılır, parçalar paletin çevresine dizilir (`ARocketCargo`).
4. **Taşıma.** Bir oyuncu bir parça taşır, iki eli doludur, yavaşlar. Merdivenle iskeleye çıkar.
5. **Takma.** Elinde parça varken roketin üstünde parçanın yeri belirir. Orada [E]: parça yerine asılır ve o parçanın kendi oyunu başlar (`ARocketFitSpot`). Bırakıp giden, kaldığı yerden sürdürür; başkası da sürdürebilir.

Aynı aşamanın üç parçası istenen sırayla ve aynı anda üç oyuncu tarafından takılabilir. Sonraki aşama öncekinin üçü bitince açılır.

## Ölçüler (cm, roket uzayı: +Y kapı, +X oyuncunun sağı girişten bakınca, z 0 = rampanın üstü; mağara zemini z -65)

İskele sekizgen bir halka: iç kenarın merkeze uzaklığı 335, dış kenarın 455. Kenar k'nin normali 45k derece (0 = +X, 90 = +Y kapı tarafı).

| Kat | Döşemenin üstü | Kalkarken açılan kanat |
| :-- | :-- | :-- |
| 1 | 205 | Kapı köprüsü: +Y kenarı, 150 geniş, 335'ten 218'e |
| 2 | 440 | Sol ön (135°): 150 geniş, 335'ten 225'e |
| 3 | 675 | Ön (+Y): 130 geniş, 335'ten 150'ye |

Merdiven kulesi sağda: x 455…655, y -195…195. Kat sahanlığı y -195…-85, ara sahanlık y 85…195. İçteki kol (x 455…555) yukarı -Y'den +Y'ye, dıştaki kol (x 555…655) +Y'den -Y'ye çıkar. Zemin → kat 1: 270 (ara sahanlık z 70), katlar arası 235 (ara sahanlık +117,5).

Yük (-690, 0, -65) noktasına iner. Konsol (-330, 500) noktasında durur.

## Parçalar, yerleri ve oyunları

| No | Parça | Durulan yer | Tahtanın ortası (açı°, uzaklık, z) | Oyun (`Fit`) |
| --: | :-- | :-- | :-- | :-- |
| 1 | Ayaklar ve kanatlar | Zemin, sol ön | 135, 300, 120 | `Spring`: yaylı ayağı bastır, delikler hizadayken pimi çak |
| 2 | Kuyruk sacları | Zemin, ön | 90, 200, 150 | `Blister`: sacın altındaki kabarcığı elinle kenardan dışarı sür |
| 3 | Kapı eşiği ve korkuluk | Kat 1, köprü | 90, 214, 262 | `Wedge`: iki kamayı çekiçleyip eşiği su terazisine getir |
| 4 | Gövde sacları | Kat 2, sol ön | 135, 182, 590 | `Stretch`: sacı ger, her kaburgada kancala |
| 5 | Burun | Kat 3, ön | 90, 118, 800 | `Lower`: ipte sallanan burun halkalarını düz indir |
| 6 | Kapı ve lombozlar | Kat 1, köprü | 90, 205, 345 | `Porthole`: camları çevirip dişleri yuvaya denk getir |
| 7 | Yakıt hatları | Kat 1, arka | 255, 215, 345 | `Pipes`: boruları çevirip yolu birleştir, vanayı aç |
| 8 | Yalıtım ve oksijen | Kat 1, sağ ön | 62, 222, 300 | `Leak`: köpük sür, kabaran kaçağı bantla |
| 9 | Yan tanklar | Kat 1, sol | 180, 292, 340 | `Roll`: tankı iterek yuvasına yuvarla, tam durdur |
| 10 | Ana motor | Zemin, ön | 90, 130, 85 | `Jacks`: üç krikoyu sırayla kaldır, motoru yatırma |
| 11 | Kumanda masası ve çip | Roketin içi | masa, z 300 | `Tune`: iki düğmeyle ekrandaki dalgayı yakala |
| 12 | Yan iticiler ve ateşleyici | Zemin, sol | 180, 285, 95 | `Puff`: lüleyi çevir, buhar atışıyla asılı kutuları düşür |
