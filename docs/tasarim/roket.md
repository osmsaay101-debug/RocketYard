# Yeni roket konsepti (G-53)

Durum: 2026-12-22'de hazırlandı, **kullanıcı onayı bekliyor**. Onaydan önce modelleme ve kod başlamaz.
Resimler oran ve kurgu için taslak modeldir (`Tools/Blender/concept_rocket_g53.py`), oyuna girecek modeller daha detaylı olacak.

| İskelet | 3 parça | 6 parça | 9 parça | 12 parça |
| :---: | :---: | :---: | :---: | :---: |
| ![](../img/g53/s00.jpg) | ![](../img/g53/s03.jpg) | ![](../img/g53/s06.jpg) | ![](../img/g53/s09.jpg) | ![](../img/g53/s12.jpg) |

![Salon](../img/g53/cabin.jpg)

## Kullanıcının istediği
- Roket modeli komple değişir, koğuş yenilenirken kullanılan detayda modellenir.
- Basit bir iskeletle başlar, üstüne parça takıldıkça gelişir.
- Parçalar kaçakçıdan alınır.
- En fazla 8 sandalye, takılıp çıkarılabilir.

## Parçalar
İskelet, rampa ve merdiven bedava, ilk günden durur. Her parça, bugünkü 2D montaj ekranındaki 12 görevden birine düşer. Fiyatlar öneridir, toplam bugünkü gibi 3150.

| No | Aşama | Parça | Fiyat | Görev |
| ---: | :--- | :--- | ---: | :--- |
| 1 | Taşıyıcı | Ayaklar ve kanatlar | 125 | Cıvata |
| 2 | Taşıyıcı | Kuyruk sacları | 150 | Perçin |
| 3 | Taşıyıcı | Kapı eşiği ve korkuluk | 175 | Denge |
| 4 | Gövde | Gövde sacları | 200 | Pas temizleme |
| 5 | Gövde | Burun | 225 | Vinç |
| 6 | Gövde | Kapı ve lombozlar | 225 | Kaynak |
| 7 | Yakıt | Yakıt hatları | 275 | Boru |
| 8 | Yakıt | Yalıtım ve oksijen | 300 | Bant |
| 9 | Yakıt | Yan tanklar | 325 | Yakıt doldurma |
| 10 | Motor ve kumanda | Ana motor | 350 | Kriko |
| 11 | Motor ve kumanda | Kumanda masası ve çip | 375 | Kablo |
| 12 | Motor ve kumanda | Yan iticiler ve ateşleyici | 425 | Ateşleme |

- **Stok (öneri):** kaçakçı yalnızca sıradaki aşamanın 3 parçasını satar; sonraki aşama bir sonraki gelişinde açılır. En az 4 ziyaret gerekir. Gemi gecelerin yaklaşık %58'inde geliyor (koddaki kurallardan hesap), bu da ortalama 6. gece demek.
- Ödeme bugünkü gibi ortak kasadan. Alınan parça roket alanında belirir, gardiyan araması alamaz.

## Sandalyeler ve salon
- Salon roketin gerçek içi: merdivenle çıkılır, ışınlanma kalkar. 8 yuva var.
- Sandalye kaçakçıdan tek tek alınır (öneri 75, bedava koltuk yok; bugün yarısı bedava, ek koltuk 150). İskelet hâlindeyken de takılır.
- Elde taşınır, boş yuvaya takılır, boşken sökülür. Oturan varken ve geri sayımda sökülmez. Roket alanından dışarı çıkmaz.
- Kalkışta yalnızca oturanlar kaçar.

## Kod notları
- Tek sıralı `ERocketStage` yerine takılı parçaların çoğaltılan kaydı gerekir. "n/5" yazan yerler: `RocketSiteBase.cpp`, `WBP_MainHUD_Status.cpp`, `WBP_MainMenuBase.cpp`, `WBP_RocketAssemblyBase.cpp`. Dükkândaki "zaten takılı" kontrolü (`BlackMarketShipBase.cpp`) aynı aşamadaki diğer iki parçayı yanlışlıkla engeller, değişmeli.
- Kalkışı `ARocketLaunchFXController` yapıyor ve roketi `SM_Rocket_Flyer` adıyla arıyor. Yeni roket ayrı bir aktör olur, parçalar ona bağlı bileşenlerdir.
- Sandalye taşıma için `UCOMP_PrisonerCarry` ve `ACaveHopper` kalıbı kullanılır. Sunucu mesafe, sıklık ve yuvanın boşluğunu denetler.
- Sınır 10 koltuk yazan yerler 8 olur. Roket 0. aşamadayken her giriş koltuk sayısını sıfırlıyor (`GM_PrisonIsland.cpp`), yoksa erken alınan sandalyeler kaybolur.
- Eski kayıt: aşama ve parça adları yeni parçalara çevrilir, takılı parçalar ve sandalye yuvaları kayda eklenir.
- Kaçakçı gemisi dosyaları G-50'de değişiyor; tezgâh işi o bitince yapılır.

## Ölçü ve bütçe
- Boy 9,3 m (bugün 9,6 m), gövde çapı 3,7 m, kanatlarla yaklaşık 6,6 m (bugün 6,2 m).
- Hedef: bitmiş roket ve 8 sandalye en çok 60.000 üçgen, uzak modellerle. Bugün roket 31.796, rampa 6.018, silo 35.752. Kare süresi önce ve sonra ölçülür.

## Yapım sırası
1. İskelet, rampa, sandalyeler.
2. 12 parça, aşama aşama.
3. Kod: parça takma, sandalyeler, yürünen salon, kayıt.
4. Kaçakçının tezgâhı (G-50'den sonra).
5. Kalkış, 2D ekrandaki roket çizimi, eski modellerin temizliği.

## Riskler
- 3150 ucuz kalabilir: tam kazılmış bir mağara gününün getirisi hesapla 5.600 civarı, oyunda ölçülmedi.
