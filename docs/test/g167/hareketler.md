# G-167: Karakter hareketleri (kollar ve eller)

Bu not, başkalarının gördüğü karakterin kol ve el hareketleriyle ilgilidir. Oyuncunun kendi gördüğü eller `birinci_sahis.md` dosyasında.

## Kısaca

- 106 hareketin hepsi ölçüldü. 98'i yenilendi, 8'i temizdi ve dokunulmadı.
- Sürelere, adlara, ayaklara, yürüme hızlarına ve vuruş anlarına dokunulmadı.
- Şişman karakterlerin elleri karnına giriyordu. Oyun koduna bunu önleyen küçük bir adım eklendi.

| Ölçü (düz beden, 106 hareket) | Önce | Sonra |
| :--- | ---: | ---: |
| Kolu ya da eli gövdeye, kafaya, bacağa veya öbür kola 2 cm'den derin giren | 43 | 22 |
| 4 cm'den derin giren | 25 | 3 |
| Bir eklemi 75 dereceden çok burulan | 21 | 6 |
| Bileği 75 dereceden çok bükülen | 19 | 3 |

| Şişman ve iri bedenler (gövdeye ve bacağa giren en derin yer) | Önce | Sonra |
| :--- | ---: | ---: |
| Prisoner_3 (çok şişman), 20 hareket | 13,2 cm | 4,0 cm |
| Prisoner_1 (iri), 20 hareket | 5,2 cm | 4,0 cm |
| Guard_2 (şişman gardiyan), 10 hareket | 10,7 cm | 3,9 cm |

Bu ikinci tablodaki "önce", yeni hareketlerin bugünkü oyun koduyla hâlidir. "Sonra", yeni adımın eklenmiş hâlidir.

Resimler (Unreal'den):

- `hareket_1_gunluk.jpg`: duruş, yürüme, koşma, çömelme, taşıma, zıplama, alma, itme
- `hareket_2_is_oturma.jpg`: aletler, oturma, bardak, sigara
- `hareket_3_gardiyan_satici.jpg`: gardiyanlar ve satıcılar
- `hareket_4_sisman.jpg`: şişman ve iri karakterler, oyunun kendi animasyon koduyla

## Neler değişti

- **Duruş:** Göğüs yukarıda, kollar bedene yakın, parmaklar gevşek. Nefes alıyor, ağırlığını değiştiriyor, etrafa bakıyor.
- **Yürüme:** Baş göğsün üstünde. Kollar kalçanın yanında serbest sallanıyor.
- **Koşma:** Yumruklar kalça ile göğüs altı arasında gidip geliyor. Artık yüze çıkmıyor.
- **Çömelme ve taşıma:** Eller dizlerin önünde. Kutuyu tutan parmaklar dağılmıyor.
- **Aletler:** Kazma ve süpürme makinesinde sol kol gövdenin ve boynun içinden geçiyordu. Artık önünden geçiyor. Makineler karnın sağ önünde duruyor.
- **Oturma:** Eller uyluğun içine giriyordu. Artık üstünde duruyor. Kart, okey, direksiyon ve bardak yerleri aynı.
- **Gardiyanlar:** Kambur ve pençe elliydiler. Artık dik duruyorlar, elleri kemerde.
- **Satıcılar:** Karakterleri aynı kaldı. Yalnızca burkulan bilekleri ve yüze giren kolları düzeldi. Kantincinin zincir hareketi baştan yapıldı.
- **Sigara ve bardak:** Yüz küçüldüğü için filtre ve bardak yeni dudaklara göre ayarlandı.
- **Yere düşme, şok, bayılma, yatma, olta:** Kollar 180 dereceye kadar burulmuştu. Baştan yapıldı.

## Oyun kodundaki yeni adım

- Yeri: `Source/RocketYard/Animation/RYCharacterAnimInstance.cpp`, `KeepArmsOffBody`.
- Kolu, karakterin şişmanlığı kadar gövdeden uzaklaştırır. Eli uyluğun da dışında tutar.
- Süpürge, testere, kutu ve sallanan alet iki eldeyken eller birlikte gider. Aletten kopmazlar.
- Çömelirken makineyi 15 cm kaldırır. Böylece kalkan diz makineye girmez.
- Düz bedende hareketlerin çoğunu değiştirmez. Eli uyluktan uzak tutmak için birkaçında bileği kaydırır: Guard_StandUp 4,7 cm, PickUp 4,4 cm, Gym_Dips 4,3 cm, Tased_GetUp 3,7 cm, Guard_Trip 2,1 cm, zıplama ve yere inme 1,4 cm'ye kadar.
- Beden ölçüsünü `UCOMP_Avatar::GetBodyShape()` verir. Ağ üzerinden yeni bir şey gönderilmez.
- Satıcılar bu kodla oynatılmıyor. Şişman satıcılarda aynı ayar hareketin içine yazıldı.

## Nasıl ölçtüm

- Her hareket, oyundaki bedenin kendi iskeletinde kare kare hesaplandı. Hesap, Unreal'deki kemik yerleriyle karşılaştırıldı: fark en çok 0,16 cm.
- Kol ve el derisinin gövdeye, kafaya, bacaklara ve öbür kola ne kadar girdiği ölçüldü. Beden mahkûm tulumu giyiyor.
- Eklem burulması ve bilek bükülmesi, dinlenme duruşuna göre derece olarak ölçüldü.
- Yürürken taşımak, koşarken kazmak gibi 104 birleşik durum da ölçüldü. Yeni adımla 4 cm'den derin giren 5 durumdan 1'i kaldı.
- 87 hareketin Unreal'de iki yandan resmi çekildi ve bakıldı. Resmi çekilmeyenler aşağıda yazıyor.
- Son ölçüm, teslim edilen dosyalarla 26 Aralık 09.20'den sonra tekrarlandı. Sonuçlar aynı çıktı.

## Bilinen kusurlar

- **Çömelip yürürken süpürge tutmak:** Sol el, kalkan bacağa bir an 5 cm giriyor. Bilek de çok bükülüyor (79 derece).
- **Paralel bar (Gym_Dips):** En altta kalça ele 5 cm değiyor. Oyundaki yeni adım eli bardan 4 cm'ye kadar kaydırabiliyor.
- **Şoktan kalkma (Tased_GetUp):** El bacağa 4 cm giriyor. Yeni adımla bir an 5 cm oluyor.
- **Kazma:** Kazma omuzdan kalkarken omuz çeneye 4 cm değiyor.
- **Çakmak:** Eller yüzün önünde birbirine 3 cm değiyor.
- **Hızlı vuruşlar:** İtme, yumruk ve alet vuruşunda bilek 0,1 saniye kadar 70–80 derece bükülüyor.
- **Çok şişman bedende:** Çömelme, itme ve süpürgede 3–4 cm kalıyor.

## Denemediklerim

- Oyunu elle oynamadım. Çok oyunculu oturumda bakmadım.
- Yenilenen 11 hareketin ayrı resmi yok: Carry_Walk, Walk/Run/Jump_Hold, Walk/Run/Jump_Flash, Smoke_Blow, Smoke_Cough, Smoke_Draw, Smoke_Light. Bunları yalnızca ölçtüm. Dokunulmayan 8 hareketin de yeni resmi yok.
- Aletler, bardak ve sigara elde iken resim çekmedim. Yerleri yalnızca hesapla tutuldu.
- Yeni adımın işlemci süresini ayrıca ölçmedim.

## Yeniden yapmak için

- Ölçmek: `Tools/Blender/audit_clips_g167.py`
- Düzeltmek ve FBX yazmak: `Tools/Blender/fix_clips_g167.py` (duruş araçları `Tools/Blender/arms_g167.py` içinde)
- Unreal'e almak: `Tools/UE5/import_clips_g167.py Ad Ad ...`

## Bütün hareketler

Derinlik santimetre, burulma ve bükülme derece. Her değer, hareketin en kötü anıdır. Satıcıların değerleri düz bedende ölçüldü.

### Her an görülenler

| Klip | En derin yer, önce (cm) | sonra | En çok burulan eklem, önce (°) | sonra | Bilek bükülmesi, önce (°) | sonra | Not |
| :--- | :--- | :--- | :--- | :--- | ---: | ---: | :--- |
| BallThrow | 0,8 kafa | 0 | 99 omuz | 53 omuz | 77 | 54 |  |
| Carry | 0 | 0 | 34 bilek | 25 bilek | 34 | 34 | Parmaklar kutuyu altından sarar, dağılmaz. |
| Carry_Walk | 0 | 0 | 39 dirsek | 25 bilek | 27 | 34 | Oyunda şu an çalınmıyor (kollar Carry'den gelir). |
| Crouch_Idle | 0 | 1,6 gövde | 26 omuz | 38 omuz | 13 | 37 | Eller dizlerin önünde. |
| Crouch_Walk | 6,2 bacak | 0,7 gövde | 22 omuz | 25 dirsek | 33 | 19 | Eller, kalkan dizlerin üstünde kalır. |
| DiceThrow | 0 | 0 | 64 omuz | 64 bilek | 60 | 42 | Oyunda şu an çalınmıyor. |
| FallLoop | 0 | 0 | 43 omuz | 48 omuz | 21 | 6 |  |
| Give | 0 | 0 | 57 dirsek | 56 bilek | 21 | 15 |  |
| HitReact | 0 | 0 | 8 omuz | 42 omuz | 50 | 51 | Oyunda şu an çalınmıyor. |
| Idle | 0 | 0,6 gövde | 4 omuz | 34 omuz | 2 | 10 | Yeni duruş: nefes alır, ağırlığını değiştirir, sola, yere ve sağa bakar. |
| Idle_Flash | 0 | 0,7 gövde | 25 bilek | 34 omuz | 98 | 35 | Oyunda yalnızca sağ kol kullanılır. |
| Idle_Hold | 0 | 0,7 gövde | 24 bilek | 34 omuz | 18 | 10 | Oyunda yalnızca sağ elin parmakları kullanılır. |
| Jump | 0 | 1,4 gövde | 3 omuz | 80 omuz | 0 | 21 | Kollar yanlara açılır; ilk 0,1 saniyede omuz çok döner. |
| Jump_Flash | 0 | 1,3 gövde | 25 bilek | 76 omuz | 98 | 34 | Oyunda şu an çalınmıyor. |
| Jump_Hold | 0 | 1,3 gövde | 24 bilek | 79 omuz | 18 | 21 | Oyunda şu an çalınmıyor. |
| Kick | 0 | 0 | 98 omuz | 39 omuz | 17 | 8 |  |
| Land | 0 | 1,4 bacak | 148 bilek | 35 omuz | 39 | 10 |  |
| PickUp | 0 | 1,6 bacak | 29 omuz | 32 omuz | 26 | 27 | Sağ el yere uzanır, sol el uyluğa yaslanır. |
| Press | 0 | 0 | 47 omuz | 55 omuz | 22 | 49 |  |
| Pull | 0 | 0 | 44 omuz | 56 omuz | 14 | 46 |  |
| Reach | 0 | 0 | 42 omuz | 57 omuz | 9 | 46 |  |
| Run | 8,9 kafa | 0 | 71 omuz | 48 omuz | 42 | 9 | Yumruklar kalça ile göğüs altı arasında, yüze çıkmaz; ayaklar ve hız aynı. |
| Run_Flash | 2,7 gövde | 0 | 71 omuz | 48 omuz | 98 | 27 | Oyunda şu an çalınmıyor. |
| Run_Hold | 2,7 gövde | 0 | 71 omuz | 48 omuz | 42 | 9 | Oyunda şu an çalınmıyor. |
| Shove | 0 | 2,6 gövde | 60 omuz | 58 omuz | 76 | 79 | Çok hızlı hareket; bilek 0,1 saniye kadar çok bükülür. |
| TossMoney | 3,1 öbür kol | 2,4 öbür kol | 68 bilek | 57 bilek | 36 | 37 |  |
| Walk | 2,3 bacak | 0 | 22 omuz | 21 omuz | 33 | 17 | Yeni kol salınımı; ayaklar ve hız aynı. |
| Walk_Flash | 2,1 bacak | 0 | 36 bilek | 20 omuz | 98 | 31 | Oyunda şu an çalınmıyor. |
| Walk_Hold | 2,1 bacak | 0 | 26 dirsek | 21 omuz | 24 | 17 | Oyunda şu an çalınmıyor. |

### Alet ve makine

| Klip | En derin yer, önce (cm) | sonra | En çok burulan eklem, önce (°) | sonra | Bilek bükülmesi, önce (°) | sonra | Not |
| :--- | :--- | :--- | :--- | :--- | ---: | ---: | :--- |
| Dig | 18,5 gövde | 4,1 kafa | 171 omuz | 64 bilek | 103 | 45 | Kazma anı aynı (0,367 s). |
| Saw_Cut | 0 | 0 | 33 omuz | 33 omuz | 43 | 43 | Temizdi, dokunulmadı. |
| Saw_Hold | 0 | 0 | 94 omuz | 25 bilek | 53 | 26 | Makinenin yeri değişti: karnın sağ önünde. |
| ToolSwing | 0 | 2,4 öbür kol | 51 omuz | 73 bilek | 73 | 68 | Yarım saniyelik vuruş; sol bilek vuruş anında 0,1 saniye çok döner. |
| Vacuum_Hold | 0,9 kafa | 0 | 72 omuz | 23 bilek | 38 | 41 | Makinenin yeri değişti: karnın sağ önünde. |
| Vacuum_Suck | 0 | 0 | 71 omuz | 22 omuz | 24 | 38 | Makinenin yeri değişti: karnın sağ önünde. |

### Oturma, itme, masa

| Klip | En derin yer, önce (cm) | sonra | En çok burulan eklem, önce (°) | sonra | Bilek bükülmesi, önce (°) | sonra | Not |
| :--- | :--- | :--- | :--- | :--- | ---: | ---: | :--- |
| ArmWrestle | 5,3 kafa | 2,3 kafa | 119 omuz | 66 omuz | 51 | 46 | Oyunda şu an çalınmıyor (masadaki klip Sit_ArmWrestle). |
| Push_Brace | 0 | 1,4 kafa | 67 omuz | 49 omuz | 19 | 23 | Ellerin yeri aynı (arabanın kenarı). |
| Push_Walk | 0 | 0 | 70 omuz | 49 omuz | 17 | 23 | Ellerin yeri aynı (arabanın kenarı). |
| Sit_ArmWrestle | 0 | 0 | 82 omuz | 53 omuz | 32 | 36 |  |
| Sit_Bar | 3,7 bacak | 0 | 36 omuz | 29 bilek | 31 | 22 |  |
| Sit_Boat | 0 | 0 | 18 dirsek | 13 omuz | 15 | 19 |  |
| Sit_Cards | 6,7 bacak | 0 | 42 omuz | 38 bilek | 61 | 56 | Kartları tutan sol elin yeri aynı. |
| Sit_Cards_Play | 6,7 bacak | 2,7 öbür kol | 41 omuz | 41 bilek | 61 | 55 | Kartları tutan sol elin yeri aynı. |
| Sit_Drive | 0 | 0 | 63 omuz | 45 omuz | 57 | 50 |  |
| Sit_Okey | 0 | 0 | 13 bilek | 13 bilek | 16 | 16 | Temizdi, dokunulmadı. |
| Sit_Okey_Play | 0 | 0 | 33 omuz | 18 bilek | 70 | 43 |  |
| Sit_RideBack | 4,8 gövde | 0 | 54 dirsek | 22 bilek | 28 | 42 |  |
| Sit_RideFront | 7,0 gövde | 0 | 49 dirsek | 41 omuz | 25 | 25 | Sol el dizin 5 cm üstünde durur; oyun onu 5 cm indirir. |
| Sit_Rocket | 9,0 gövde | 1,4 bacak | 40 omuz | 28 omuz | 36 | 24 |  |
| Sit_Sofa | 4,5 bacak | 0 | 40 omuz | 23 omuz | 23 | 6 |  |
| Sit_Toilet | 4,6 bacak | 0 | 20 omuz | 17 bilek | 14 | 12 |  |

### Gardiyan

| Klip | En derin yer, önce (cm) | sonra | En çok burulan eklem, önce (°) | sonra | Bilek bükülmesi, önce (°) | sonra | Not |
| :--- | :--- | :--- | :--- | :--- | ---: | ---: | :--- |
| Guard_Idle | 0 | 1,0 gövde | 19 omuz | 33 omuz | 3 | 35 | Dik durur, eller kemerde. |
| Guard_Inspect | 3,5 öbür kol | 2,1 öbür kol | 40 omuz | 18 omuz | 10 | 46 |  |
| Guard_Point | 4,8 gövde | 0,5 gövde | 55 omuz | 36 omuz | 22 | 38 |  |
| Guard_Run | 10,4 kafa | 0 | 84 omuz | 48 omuz | 42 | 9 | Ayaklar ve hız aynı. |
| Guard_Search | 3,0 öbür kol | 0 | 30 bilek | 29 omuz | 29 | 34 |  |
| Guard_StandUp | 7,5 bacak | 2,7 bacak | 89 omuz | 55 omuz | 65 | 56 | Yerden kalkış; eller yere basar. |
| Guard_Tase | 1,5 gövde | 0,9 gövde | 45 omuz | 58 omuz | 11 | 33 | Şok tabancasını tutan elin yeri aynı. |
| Guard_Trip | 5,9 gövde | 2,1 gövde | 58 omuz | 77 omuz | 79 | 60 | Düşüş; kollar 0,1 saniye çok döner. |
| Guard_Walk | 7,5 bacak | 0 | 36 bilek | 23 omuz | 46 | 13 | Dik yürür; ayaklar ve hız aynı. |
| Guard_Watch | 2,9 öbür kol | 1,2 gövde | 54 omuz | 32 omuz | 31 | 39 | Eller kemerde, etrafa bakar. |

### Satıcılar

| Klip | En derin yer, önce (cm) | sonra | En çok burulan eklem, önce (°) | sonra | Bilek bükülmesi, önce (°) | sonra | Not |
| :--- | :--- | :--- | :--- | :--- | ---: | ---: | :--- |
| Trader_BlackMarket_Idle | 0 | 0 | 58 omuz | 43 omuz | 70 | 52 |  |
| Trader_Canteen_Chain | 10,5 kafa | 2,1 öbür kol | 104 omuz | 63 omuz | 89 | 31 | Baştan yapıldı: zinciri iki eliyle sırayla çeker. |
| Trader_Canteen_Greet | 0 | 0 | 54 omuz | 54 omuz | 52 | 52 | Temizdi; hareket aynı kaldı. |
| Trader_Canteen_Idle | 0 | 0 | 14 bilek | 14 bilek | 54 | 54 | Temizdi; hareket aynı kaldı. |
| Trader_Canteen_Serve | 0 | 0 | 53 omuz | 47 bilek | 67 | 49 | Kolları kendi göbeğine göre ayarlı. |
| Trader_Canteen_Shrug | 0 | 0 | 76 bilek | 75 omuz | 49 | 56 | Omuz silkme anında üst kol 0,1 saniye çok döner. |
| Trader_Canteen_Wipe | 0 | 0 | 33 omuz | 33 omuz | 52 | 52 | Temizdi; hareket aynı kaldı. |
| Trader_Casino_Idle | 2,1 öbür kol | 2,1 öbür kol | 84 bilek | 55 bilek | 41 | 48 | Deste ile kartların birbirine göre yeri aynı. |
| Trader_Club_Idle | 0 | 0 | 71 omuz | 58 omuz | 79 | 52 |  |
| Trader_Drunkard_Idle | 0 | 0 | 59 omuz | 58 omuz | 80 | 59 | Kolları kendi göbeğine göre ayarlı. |
| Trader_GuardShip_Idle | 0,7 kafa | 0,8 kafa | 60 bilek | 53 bilek | 82 | 56 | Kolları kendi göbeğine göre ayarlı. |
| Trader_Mafia_Idle | 0 | 0 | 53 omuz | 56 omuz | 84 | 55 | Kolları kendi göbeğine göre ayarlı. |
| Trader_Stoner_Idle | 0 | 0 | 56 omuz | 56 omuz | 45 | 45 | Temizdi, dokunulmadı. |

### Sigara ve bardak

| Klip | En derin yer, önce (cm) | sonra | En çok burulan eklem, önce (°) | sonra | Bilek bükülmesi, önce (°) | sonra | Not |
| :--- | :--- | :--- | :--- | :--- | ---: | ---: | :--- |
| Drink | 0 | 0 | 49 omuz | 42 bilek | 75 | 31 | Bardağın kenarı yeni alt dudağa gelir. |
| Drink_Hold | 0 | 0 | 31 bilek | 23 omuz | 43 | 31 | Sol el karnın önünde; otururken de uyar. |
| Smoke_Blow | 3,5 kafa | 1,3 kafa | 55 bilek | 35 omuz | 77 | 39 | Oyun bunun Zargana sürümünü çalıyor; ikisi aynı. |
| Smoke_Blow_Zargana | 4,9 kafa | 1,3 kafa | 46 bilek | 35 omuz | 58 | 39 |  |
| Smoke_Cough | 3,5 kafa | 2,6 gövde | 55 bilek | 59 omuz | 88 | 64 | Oyun bunun Zargana sürümünü çalıyor; ikisi aynı. |
| Smoke_Cough_Zargana | 4,9 kafa | 2,6 gövde | 45 bilek | 59 omuz | 60 | 64 |  |
| Smoke_Draw | 3,5 kafa | 1,3 kafa | 55 bilek | 32 omuz | 46 | 23 | Oyun bunun Zargana sürümünü çalıyor; ikisi aynı. |
| Smoke_Draw_Zargana | 4,9 kafa | 1,3 kafa | 46 bilek | 32 omuz | 15 | 23 | Sigara yeni dudaklara gelir. |
| Smoke_Flick | 0 | 0 | 21 dirsek | 38 omuz | 59 | 57 |  |
| Smoke_Hold | 0 | 0 | 17 omuz | 32 omuz | 30 | 26 |  |
| Smoke_Light | 3,5 kafa | 3,3 öbür kol | 56 bilek | 51 omuz | 78 | 72 | Oyun bunun Zargana sürümünü çalıyor; ikisi aynı. |
| Smoke_Light_Zargana | 4,9 kafa | 3,3 öbür kol | 47 bilek | 51 omuz | 69 | 72 | Sigara yeni dudaklarda, çakmak ucunun altında. |
| Smoke_TakeOut | 2,9 öbür kol | 1,3 gövde | 64 bilek | 59 bilek | 37 | 45 |  |

### Spor

| Klip | En derin yer, önce (cm) | sonra | En çok burulan eklem, önce (°) | sonra | Bilek bükülmesi, önce (°) | sonra | Not |
| :--- | :--- | :--- | :--- | :--- | ---: | ---: | :--- |
| Gym_Bench | 0 | 0 | 23 omuz | 23 omuz | 30 | 30 | Temizdi, dokunulmadı. |
| Gym_Curl | 0 | 0 | 57 dirsek | 60 bilek | 45 | 30 |  |
| Gym_Dips | 5,5 gövde | 5,1 gövde | 85 omuz | 55 omuz | 51 | 31 | Eller gerçek barların yerinde (±32 cm); en altta kalça ele değer. |
| Gym_DumbbellHold | 0 | 0 | 16 dirsek | 16 dirsek | 22 | 22 | Temizdi, dokunulmadı. |
| Gym_PullUp | 0 | 0 | 64 omuz | 64 omuz | 29 | 29 | Temizdi, dokunulmadı. |
| Gym_PunchL | 0 | 1,1 kafa | 66 omuz | 61 omuz | 40 | 83 | Yumruğun değdiği an aynı; kol kalkarken bilek 0,1 saniye çok bükülür. |
| Gym_PunchR | 0 | 0 | 66 omuz | 55 omuz | 38 | 78 | Yumruğun değdiği an aynı; kol kalkarken bilek 0,1 saniye çok bükülür. |

### Yer, su ve kalanlar

| Klip | En derin yer, önce (cm) | sonra | En çok burulan eklem, önce (°) | sonra | Bilek bükülmesi, önce (°) | sonra | Not |
| :--- | :--- | :--- | :--- | :--- | ---: | ---: | :--- |
| Death | 0 | 0 | 78 bilek | 78 bilek | 55 | 55 | Dokunulmadı; oyunda şu an çalınmıyor. |
| Faint | 0 | 0 | 180 omuz | 32 omuz | 66 | 38 | Oyunda şu an çalınmıyor. |
| Fish_Cast | 18,5 gövde | 2,6 öbür kol | 81 bilek | 70 bilek | 150 | 55 | Baştan yapıldı; oyunda şu an çalınmıyor. |
| Fish_Reel | 8,7 gövde | 4,2 gövde | 52 bilek | 44 omuz | 56 | 42 | Baştan yapıldı; oyunda şu an çalınmıyor. |
| Fish_Wait | 18,3 gövde | 2,6 öbür kol | 31 bilek | 40 omuz | 57 | 39 | Baştan yapıldı; oyunda şu an çalınmıyor. |
| HandsUp | 0 | 0 | 58 omuz | 58 omuz | 26 | 26 | Temizdi, dokunulmadı. |
| Lie_Bed | 1,8 gövde | 0,8 gövde | 87 omuz | 30 omuz | 72 | 51 | Sağ el karında, sol kol yanda. |
| Lockpick | 3,3 öbür kol | 3,3 öbür kol | 53 omuz | 33 omuz | 25 | 21 | Oyunda şu an çalınmıyor. |
| Swim | 2,3 öbür kol | 2,3 öbür kol | 83 omuz | 39 omuz | 30 | 46 |  |
| Tased_Fall | 0 | 0 | 180 omuz | 42 omuz | 69 | 42 | Baştan yapıldı: kollar havaya fırlar, yanlara düşer. |
| Tased_GetUp | 0 | 3,8 bacak | 178 omuz | 64 omuz | 105 | 65 | Baştan yapıldı: iki eliyle yerden destek alır. |
| Tased_Loop | 0 | 0 | 179 omuz | 31 omuz | 76 | 18 | Baştan yapıldı: yumruklar yerde titrer. |
