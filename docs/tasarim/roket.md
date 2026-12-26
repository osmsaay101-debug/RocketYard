# Yeni roket konsepti (G-53)

Durum: 2026-12-22'de hazırlandı, aynı gün kullanıcının düzeltmeleriyle yenilendi (sıradan sandalye, hurda görünüm, koğuş detayı). **Kullanıcı 2026-12-22'de onayladı.**
Resimler `Tools/Blender/build_rocket_g53.py` modelinden, Blender'da işlendi (malzemeler ve sandalyeler `rocket_kit_g53.py`). Dokular henüz işlenmedi, oyuna aktarılmadı.

| İskelet | 3 parça | 6 parça | 9 parça | 12 parça |
| :---: | :---: | :---: | :---: | :---: |
| ![](../img/g53/s00.jpg) | ![](../img/g53/s03.jpg) | ![](../img/g53/s06.jpg) | ![](../img/g53/s09.jpg) | ![](../img/g53/s12.jpg) |

| Kapı | Ayak | Burun |
| :---: | :---: | :---: |
| ![](../img/g53/near.jpg) | ![](../img/g53/foot.jpg) | ![](../img/g53/nose.jpg) |

![Roketin içi](../img/g53/cabin.jpg)

![Sandalyeler](../img/g53/chairs.jpg)

## Oyun motorundan (1. adım: iskelet, rampa, sandalyeler)

2026-12-22. Harita açılıp yalnızca bellekte değiştirildi; haritada hâlâ eski roket duruyor.

| ![](../img/g53/motor_on.jpg) | ![](../img/g53/motor_doseme.jpg) |
| :-- | :-- |
| ![](../img/g53/motor_sandalyeler.jpg) | ![](../img/g53/motor_alt.jpg) |

- Yer: rampanın üstü (-1800, 10000, 185), kapı tünele bakıyor (`yaw` 180).
- Rampa iki basamaklı beton (`SM_RocketScrap_Pad`), eski döner tablalı rampanın yerine geçer.
- İki çalışma lambası (`SM_RocketScrap_WorkLamp`): 480 lümen gölgeli, 230 lümen gölgesiz, 45 m'den sonra söner.
- Kare süresi (1600×1000, 6 açının ortalaması, iki ölçüm): eski roket 4,54 ve 5,36 ms; iskelet, sandalyeler ve lambalar 5,25 ve 5,47 ms. 12 parça takılınca yeniden ölçülecek.
- Resimler: `Tools/UE5/view_rocket_g53.py`.

### 1. aşama: parça 1, 2 ve 3

| ![](../img/g53/motor_1asama_on.jpg) | ![](../img/g53/motor_1asama_arka.jpg) |
| :-- | :-- |
| ![](../img/g53/motor_1asama_esik.jpg) | ![](../img/g53/motor_1asama_ayak.jpg) |

- `SM_RocketPart_01` ayaklar ve kanatlar 12.092 üçgen, `_02` kuyruk sacları 4.762, `_03` eşik ve korkuluk 3.632; hepsinde 4 LOD ve çarpışma gövdeleri var. Saclar tek katlı, malzemeleri çift taraflı.
- Roketin orta noktasına konur, yer ve yön ayarı gerekmez.
- Kapı eşiği konsepttekinden 15 cm kısa: merdiven artık içinden geçmiyor, önüne yaslanıyor.
- Lambalar: önde 340 (gölgeli) ve 230, arkada üçüncü bir 230 lümen. Haritaya konurken son ayar yapılacak.
- Kare süresi (aynı çalıştırmada, 9 açının ortalaması): parçasız 4,00 ms, üç parçayla 4,05 ms.

### 2. aşama: parça 4, 5 ve 6

| ![](../img/g53/motor_2asama_on.jpg) | ![](../img/g53/motor_2asama_kapi.jpg) |
| :-- | :-- |
| ![](../img/g53/motor_2asama_ic.jpg) | ![](../img/g53/motor_2asama_burun.jpg) |

- `SM_RocketPart_04` gövde sacları 12.340 üçgen, `_05` burun 13.630, `_06` kapı çerçevesi ve lombozlar 3.400, `_06_Door` kapı kanadı 1.314; hepsinde 4 LOD ve çarpışma gövdeleri var. Gövde saclarının dokusu 4096, çünkü odanın içinden de yakından görülüyor.
- Kapı kanadı ayrı model: kalkışta kapanabilsin diye. Başlangıç noktası menteşenin altı; roketin ortasına göre (47, 196, 208), kapalıyken `yaw` 0, açıkken -110. Konseptteki 62° merdivenin önünü kapatıyordu.
- Kanadın iç yüzüne demir takviye, tutamak ve tahta sürgü eklendi. Lombozların içeride paslı bir halkası var.
- Lomboz camı saydam değil (kirli cam dokusu).
- Dış görünüş resmi 1,6 kat, burun resmi 5 kat ışıkla çekildi: çalışma lambaları tepeye yetişmiyor. Gölgesiz iki lamba da duvardan geçip odayı aydınlatıyor. Haritaya konurken burun için yukarı bakan bir lamba ve odanın kendi ışığı ayarlanacak.
- Kare süresi (bilgisayar boşken, 5 açı, ikişer tur): eski roket 3,98 ve 3,56 ms; parçasız 4,97 ve 4,44; 6 parçayla 5,20 ve 4,75.

### 3. aşama: parça 7, 8 ve 9

| ![](../img/g53/motor_3asama_on.jpg) | ![](../img/g53/motor_3asama_tank.jpg) |
| :-- | :-- |
| ![](../img/g53/motor_3asama_yalitim.jpg) | ![](../img/g53/motor_3asama_oksijen.jpg) |

- `SM_RocketPart_07` yakıt hatları 5.914 üçgen (çarpışmasız, duvara yapışık), `_08` yalıtım ve oksijen 6.736, `_09` yan tanklar 15.258; hepsinde 4 LOD var.
- Yakıt boruları alt uçta dışarı kıvrılıyor: yataklar takılınca içlerine gömülmesin.
- Resimler görünüm betiğinin normal ışığında. Sağ yandaki lamba açık renkli yerleri fazla parlatıyor; haritaya konurken ayarlanacak.
- Kare süresi (aynı yöntem): eski roket 3,92 ve 5,10 ms; parçasız 5,52 ve 5,76; 9 parçayla 4,56 ve 4,94. Turlar arası oynama parçaların etkisinden büyük; ölçülebilir bir ek yük görünmüyor.
- Toplam yaklaşık 130 bin üçgen (iskelet, döşeme, rampa, 9 parça, 8 sandalye): 100 bin hedefi aşıldı. 12 parça bitince birlikte ölçülüp iskeletin hafifletilmesi gerekip gerekmediğine bakılacak.

### 4. aşama: parça 10, 11 ve 12

| ![](../img/g53/motor_4asama_on.jpg) | ![](../img/g53/motor_4asama_masa.jpg) |
| :-- | :-- |
| ![](../img/g53/motor_4asama_farlar.jpg) | ![](../img/g53/motor_4asama_ates.jpg) |

- `SM_RocketPart_10` ana motor 4.378 üçgen, `_11` kumanda masası, çanak anten, farlar ve hoparlör 3.658, `_12` yan iticiler 3.816; hepsinde 4 LOD var.
- `SM_RocketPart_11_Glow` (392 üçgen) yalnızca parlayan yerler: far camları ve televizyon ekranı. Çip takılınca görünür yapılabilsin diye ayrı.
- Televizyonun görüntüsünü `M_RocketScreen` malzemesi çiziyor (doku yok): çıkış yolu ve üstünde ilerleyen bir nokta.
- `SM_RocketPart_12_Igniter` (956 üçgen) akü ve takviye kabloları. Roket kalkarken yerde kalacağı için ayrı.
- Lüle takozların arasına sığıyor: ağzı merkezden 80 cm, takozların iç yüzü 91 cm.
- Toplam yaklaşık 147 bin üçgen: 12 parça 92 bin, iskelet 21 bin, 8 sandalye 18 bin, döşeme 9 bin, lambalar ve rampa 7 bin.
- Kare süresi (bilgisayar boş, 5 açının ortalaması, iki tur): eski roket 3,74 ve 3,73 ms; iskelet, sandalyeler ve lambalar 4,31 ve 4,26; 12 parçayla 4,43 ve 4,60. 12 parçanın yükü yaklaşık 0,2 ms, yeni roketin eskisine göre farkı yaklaşık 0,8 ms.
- Karar: 100 bin üçgen hedefi aşılsa da iskelet hafifletilmiyor; farkın çoğu parçalardan değil, iskelet, sandalye ve lambaların bulunduğu ilk hâlden geliyor. Haritaya konurken lambaların payına ayrıca bakılacak.

## Haritada, oyunun içinde

| Kapıdan görünüş | Oturanlar | Roketin içi |
| :---: | :---: | :---: |
| ![](../img/g53/oyun_far.jpg) | ![](../img/g53/oyun_seats.jpg) | ![](../img/g53/oyun_inleft.jpg) |

- Roketi, rampayı ve lambaları `ARocketSiteBase` kendisi kurar; haritada yalnızca o durur. Parça listesi ve fiyatlar `DT_RocketParts`, sandalye fiyatı `DT_BlackMarket` tablosunda.
- Kaçakçı yanaştığında hangi aşamanın parçalarını getirdiği belli olur ve o ziyaret boyunca değişmez.
- Sandalye: yerden [E] ile alınır, rokette [E] ile bağlanır, [E] ile oturulur, [G] ile sökülür. Taşıyan yavaşlar ve iki eli doludur.
- Eski kayıtlar açılırken aşama takılı parçalara, koltuk sayısı bağlı sandalyelere çevrilir.

## G-173: ayrıntılar, kalkış öncesi ve her parçaya ayrı görev

| Motor ve pompalar | Kumanda | Perçin görevi | Vana görevi |
| :---: | :---: | :---: | :---: |
| ![](../img/g173/motor.jpg) | ![](../img/g173/kumanda.jpg) | ![](../img/g173/gorev_percin.jpg) | ![](../img/g173/gorev_vana.jpg) |

- **Ayrıntı modelleri:** her parçanın bir ek modeli var (`SM_RocketDetail_01` … `12`): lüleler, borular, pompalar, vanalar, perçin sıraları, yamalar, kablolar, göstergeler, şalterler. Parça takılınca görünür. Siluet, ölçü, kapı, merdiven ve sandalyeler değişmedi. Hepsi tek malzeme kullanır. Yalnızca 7. ve 10. parçanın pompalarına çarpılır.
- **Kalkış öncesi:** geri sayım başlayınca lambalar alttan üste sırayla yanar, rampada buhar ve duman birikir, tanklar sırayla buhar atar. `ARocketSiteBase::SwitchPrelaunch(true / false)`. Kalkarsa lambalar yanık gider, iptal olursa söner.
- **Görevler:** her parçanın görevi `DT_RocketParts` tablosunun `Task` sütunundadır. Boş ya da yanlış yazılırsa eski sıra (cıvata, kaynak, basınç) geçerli olur.

| Parça | Görev (`Task`) | Oyuncu ne yapar |
| ---: | :--- | :--- |
| 1 | Cıvata (`Bolts`) | Anahtarı fareyle döndürür |
| 2 | Perçin (`Rivets`) | Çekiç her indiğinde vurur |
| 3 | Panel (`Panel`) | İki eliyle iki kenarı tutup teraziler, pimler girer |
| 4 | Pas ve yama (`Sand`) | Pası kazır, deliğe yama koyar |
| 5 | Vinç (`Hoist`) | Zinciri bir sol bir sağ elle çeker |
| 6 | Kaynak (`Seam`) | Eski kaynak işi |
| 7 | Vana (`Valves`) | Vanayı çevirir, ağır gelen ibreyi yeşile getirir |
| 8 | Kayış (`Straps`) | Kolu pompalar, yeşilde kilitler |
| 9 | Yakıt (`Gauge`) | Eski basınç işi |
| 10 | Cıvata (`Bolts`) | Başka dizilişle cıvata |
| 11 | Kablo (`Cables`) | Fişi kendi rengindeki yuvaya takar |
| 12 | Ateşleme (`Spark`) | Lambaların yandığı sırayla şalterlere basar |

- Kurallar `Escape/RocketTasks.*`, görünüş `Escape/RocketTaskView.*`. Sunucu aynı kuralları kendi yürütür ve sonucu o verir. Yarım kalan iş ve kol yardımı (G-160) bütün görevlerde geçerli.
- **Ekrana sığma:** yakın görüş, tahtanın ölçüsüne ve ekranın en-boy oranına göre uzaklığını kendi ayarlar (`FRocketFraming`). 16:9, 16:10 ve 21:9 ekranda eski uzaklık yeter; 4:3 ekranda görüş biraz geri çekilir.

## Kullanıcının istediği
- Roket modeli komple değişir, koğuş yenilenirken kullanılan detayda modellenir.
- Basit bir iskeletle başlar, üstüne parça takıldıkça gelişir.
- Parçalar kaçakçıdan alınır.
- En fazla 8 sandalye, takılıp çıkarılabilir. Koltuk değil, sıradan sandalye.
- Roket daha eski parçalardan ve hurdadan yapılmış görünür.

## Parçalar
İskelet (maden rayı, iskele borusu, maden direği, toplama tahta döşeme), rampa ve merdiven bedava, ilk günden durur. Her parça, bugünkü 2D montaj ekranındaki 12 görevden birine düşer. Fiyatlar öneridir, toplam bugünkü gibi 3150.

| No | Aşama | Parça | Fiyat | Görev | Neyden yapılmış |
| ---: | :--- | :--- | ---: | :--- | :--- |
| 1 | Taşıyıcı | Ayaklar ve kanatlar | 300 | Cıvata | Çelik kirişler, kamyon yayları ve ayak yerine tekerlekler. Kanatlar eski tabela ve sac parçalarından kesilmiş. |
| 2 | Taşıyıcı | Kuyruk sacları | 350 | Perçin | Kesilip düzleştirilmiş variller ve oluklu çatı sacı, alt gövdeyi sarıyor. |
| 3 | Taşıyıcı | Kapı eşiği ve korkuluk | 400 | Denge | Kamyon kasasından eşik, demir korkuluk, çelik kuşak ve iple asılı iki lastik. |
| 4 | Gövde | Gövde sacları | 550 | Pas temizleme | On dört ayrı hurda: gemi sacı, oluklu sac, tahta, minibüs kaportası, düzleştirilmiş varil. Üstünde kaynaklı yamalar. |
| 5 | Gövde | Burun | 650 | Vinç | Farklı renkte saclar, en tepede eski bir liman şamandırası ve demir anten. |
| 6 | Gövde | Kapı ve lombozlar | 750 | Kaynak | Sürgülü ve parmaklıklı bir hücre kapısı. Pencereler çamaşır makinesi kapağı. |
| 7 | Yakıt | Yakıt hatları | 800 | Boru | Birbirini tutmayan su boruları, bantla kapatılmış kaçaklar, kazan vanaları ve bir bahçe hortumu. |
| 8 | Yakıt | Yalıtım ve oksijen | 900 | Bant | Bele iple bağlanmış hücre yatakları ve battaniyeler. Kapının iki yanında dört oksijen tüpü. |
| 9 | Yakıt | Yan tanklar | 1000 | Yakıt doldurma | Üst üste kaynatılmış dörder varilden iki tank ve eski bir gaz tankı, zincirle bağlı. |
| 10 | Motor ve kumanda | Ana motor | 1100 | Kriko | Bir kamyon motoru ve altında dövülmüş saclardan kaynatılmış lüle. |
| 11 | Motor ve kumanda | Kumanda masası ve çip | 1200 | Kablo | Okul sırası üstünde eski televizyon, araba göstergeleri ve kırmızı düğme. Dışarıda tavadan çanak anten, araba farları ve hoparlör. |
| 12 | Motor ve kumanda | Yan iticiler ve ateşleyici | 1400 | Ateşleme | Tankların altına üç küçük lüle. Ateşleyici, takviye kablolu bir kamyon aküsü. |

- **Fiyat:** tablodaki sayı 4 kişilik ekip içindir; ekip çarpanıyla değişir (1 kişi ×0,40 … 8 kişi ×1,65, G-172).
- **Stok (öneri):** kaçakçı yalnızca sıradaki aşamanın 3 parçasını satar; sonraki aşama bir sonraki gelişinde açılır. En az 4 ziyaret gerekir. Gemi gecelerin yaklaşık %58'inde geliyor (koddaki kurallardan hesap), bu da ortalama 6. gece demek. *(G-172: ilk gece 2 aşama, sonraki her gece bir aşama fazla.)*
- Ödeme bugünkü gibi ortak kasadan. Alınan parça roket alanında belirir, gardiyan araması alamaz.

## Sandalyeler ve roketin içi
- Oda roketin gerçek içi: merdivenle çıkılır, ışınlanma kalkar. Yerde boyayla çizilmiş 8 yer ve her birinde bir halka var.
- Dört sıradan tip, hepsi yıpranmış ve tamir görmüş: ahşap, katlanır, plastik bahçe, okul sandalyesi. Yere sabit değil, iple bağlanır.
- Sandalye kaçakçıdan tek tek alınır (öneri 75, bedava sandalye yok; bugün koltukların yarısı bedava, ek koltuk 150). İskelet hâlindeyken de konur.
- Elde taşınır, boş yere konup bağlanır, boşken çözülüp alınır. Oturan varken ve geri sayımda alınamaz. Roket alanından dışarı çıkmaz.
- Kalkışta yalnızca oturanlar kaçar.

## Kod notları (işten önce yazıldı)
- Tek sıralı `ERocketStage` yerine takılı parçaların çoğaltılan kaydı gerekir. "n/5" yazan yerler: `RocketSiteBase.cpp`, `WBP_MainHUD_Status.cpp`, `WBP_MainMenuBase.cpp`, `WBP_RocketAssemblyBase.cpp`. Dükkândaki "zaten takılı" kontrolü (`BlackMarketShipBase.cpp`) aynı aşamadaki diğer iki parçayı yanlışlıkla engeller, değişmeli.
- Kalkışı `ARocketLaunchFXController` yapıyor ve roketi `SM_Rocket_Flyer` adıyla arıyor. Yeni roket ayrı bir aktör olur, parçalar ona bağlı bileşenlerdir.
- Sandalye taşıma için `UCOMP_PrisonerCarry` ve `ACaveHopper` kalıbı kullanılır. Sunucu mesafe, sıklık ve yerin boşluğunu denetler.
- Sınır 10 koltuk yazan yerler 8 olur. Roket 0. aşamadayken her giriş koltuk sayısını sıfırlıyor (`GM_PrisonIsland.cpp`), yoksa erken alınan sandalyeler kaybolur.
- Eski kayıt: aşama ve parça adları yeni parçalara çevrilir, takılı parçalar ve sandalyelerin yerleri kayda eklenir.
- Kaçakçı gemisi dosyaları G-50'de değişiyor; tezgâh işi o bitince yapılır.

## Ölçü ve bütçe
- Boy 8,7 m, anten ucuyla 9,5 m (bugün 9,6 m), gövde çapı 3,7 m, kanatlarla yaklaşık 6,6 m (bugün 6,2 m).
- Hedef: bitmiş roket ve 8 sandalye en çok 100.000 üçgen, uzak modellerle. Resimdeki model 257 bin, 8 sandalye 27 bin; oyuna girerken küçük ve görünmeyen parçalar dokuya işlenir. Bugün roket 31.796, rampa 6.018, silo 35.752. Kare süresi önce ve sonra ölçülür.

## Yapım sırası
1. İskelet, rampa, sandalyeler.
2. 12 parça, aşama aşama.
3. Kod: parça takma, sandalyeler, roketin içi, kayıt.
4. Kaçakçının tezgâhı (G-50'den sonra).
5. Kalkış, 2D ekrandaki roket çizimi, eski modellerin temizliği.

## Riskler
- *(G-172: toplam 9.400 oldu, hesap `ekonomi_g172.md` dosyasında.)* 3150 ucuz kalabilir: tam kazılmış bir mağara gününün getirisi hesapla 5.600 civarı, oyunda ölçülmedi.
