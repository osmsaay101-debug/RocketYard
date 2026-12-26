# Rocket Yard karakter stili ve ortak beden (G-161, G-167)

**Durum:** G-161 ortak bedeni kurdu (2026-12-25). G-167 yüzü, duruşu, elleri, kıyafetleri ve hareketleri yeniledi (2026-12-26); kullanıcı yeni görünüşü resimlerden onayladı.

## 1. Benzer oyunlardan çıkan sonuç

| Oyun | Ne yapıyor | Bizim için ders |
| :--- | :--- | :--- |
| [Sea of Thieves](https://cinemablend.com/games/2382482/new-sea-of-thieves-video-breaks-down-character-and-ship-customization) | Her beden tipine ayrı kıyafet modellemek yerine kıyafeti bedene uyduran şekil değişimleri kullanıyor. Her kıyafet her aksesuarla çalışıyor. | Parça başına tek model, şekli ortak alanlar değiştirir. |
| [Schedule I](https://thunderstore.io/c/schedule-i/p/DooDesch/Personify/changelog) | Cinsiyet, kilo, ten, saç, ağız, yüz kılı, göz, kaş, üst, alt, ayakkabı, şapka, gözlük, dövme. | Düzenleyicinin bölüm listesi buna yakın olmalı. |
| [PEAK](https://www.nuuvem.com/bb-en/item/peak), [R.E.P.O.](https://www.gamespark.jp/article/2025/11/29/159989.html) | Co-op oyunda görünüm, arkadaşı uzaktan tanımak için var. | Uzaktan okunan silüet (kafa, şapka, gövde) detaydan önce gelir. |

## 2. Stil
Eski yüz "sakin" yapılmıştı: kaşlar yüksek ve düz, göz bebeğinin çevresi hep beyaz, ağız düz bir çizgi. Oyunda bu, boş bakan hasta biri gibi görünüyordu. G-167'nin çizgisi:

- **Yüz bir şey düşünür.** Kaşlar gözün hemen üstünde ve hafif çatık, üst kapak göz bebeğine değer, bir ağız köşesi yukarıda. Burun kökü, elmacık ve çene belli. Boş bakış yok.
- **Kafa** hâlâ iri ve oval ama eskisinin yüzde 88'i: boyun dörtte birinden biraz fazlası.
- **Gövde** omuzdan geniş, belden ince, kollar kalın. **Bacak** kısa, **bot** iri.
- **El** çizim eli: küt, kalın parmak, geniş avuç; çizgiler boyada ve kabartmada. Birinci şahısta görünen el aynı eldir.
- **Yüzey** detaylı ama gerçekçi değil: dikiş, solma, kir, gözenek, boyalı iris, tek tek yontulmuş saç tutamı.
- **Renk** soluk ve kirli. Turuncu mahkûm rengi, lacivert gardiyan rengidir; oyuncu gardiyan üniforması seçemez.

**Giyilen her şey mahkûm işi.** Bir parça ancak şunlardan biriyse girer: hapishanenin verdiği (tulum, forma, iş pantolonu), onarılmış (yama, bant, ip) ya da hurdadan yapılmış (çarşaf bandana, yemek tası miğfer, somun yüzük). Mağazadan alınmış gibi duran parça konmaz. Uydurma tema, yazı ve logo yok.

## 3. Bozulmayan beden nasıl kuruluyor
Şekil, yüzeye değil **uzaya** uygulanır. "Kilo" bir uzay eğmesidir: ten, gömlek, kemer ve ceket aynı eğmeden geçer. Bu yüzden üst üste duran katmanların sırası bozulmaz, içtekiler dışarı çıkmaz.

- Eğmeler modelin durağan duruşunda uygulanır (Unreal morph target), iskelet ve deri ağırlıkları hiç değişmez. Hareket dosyaları bu yüzden bozulmaz.
- Bilekten sonrası ve botun tabanı hiç eğilmez: alet tutuşu ve yere basış her bedende aynıdır.
- Kilolu bedende kollar gövdeye girmesin diye oyun üst kolları şekle göre biraz açar.
- Boy, bütün modelin ölçeğidir (yüzde 94-106).

**Yeni görünüş de bir uzay eğmesidir (G-167).** Parçalar eski ölçüde yontulur, dosyaya yazılırken `avatar_look_g167.py` içindeki tek bir eğmeden geçer: kafa küçülür, omuz genişler, bel incelir, kol kalınlaşır, yüz değişir. Ten, saç, gözlük, gömlek ve gardiyan üniforması aynı eğmeden geçtiği için birbirine oturur. İskelet aynı kalır.

## 4. Teknik sözleşme
**Uzay:** metre, Z yukarı, yüz -Y'ye bakar, ayak z=0, x=0 iskeletin ortası (`character_kit_g50.py` ile aynı).

**Parçalar** (`/Game/Art/Characters/Avatar/SK_Av_<Yuva>_<Ad>`): hepsi V3 mahkûm iskeletinde, `SK_Av_Body` lider, diğerleri onu izler (Leader Pose).
Yuvalar: `Hair, Brows, Beard, Moustache, Glasses, Hat, Top, Pants, Shoes, Extra`.
`SK_Av_Body`: kafa, gözler, kulaklar, boyun, üst göğüs, kollar, eller. Kıyafetlerde ten olmaz.

**Dokular** (`T_Av_<Yuva>_<Ad>_BC / _N / _ORM / _M`): `ORM` alfa = ten maskesi. `M`: R = TintA, G = TintB, B = TintC ağırlığı. Boyanacak yüzey açık gri çizilir, renk çarpılarak gelir; kir, dikiş ve metal maskenin dışındadır.

**Şekiller** (morph target adları):

| Grup | Adlar | Aralık |
| :--- | :--- | :--- |
| Beden | `Fat`, `Thin`, `Bulk`, `Belly` | 0..1 |
| Kafa | `HeadSize`, `HeadWide`, `Jaw`, `Cheeks` | -1..1 |
| Göz | `EyeSize`, `EyeGap`, `LidTop`, `LidTilt`, `Blink` | -1..1 (`Blink` 0..1) |
| Kaş | `BrowUp`, `BrowTilt`, `BrowThick` | -1..1 |
| Burun | `NoseSize`, `NoseWide`, `NoseLong`, `NoseHook`, `NoseUp` | -1..1 |
| Ağız | `MouthWide`, `MouthCurve`, `LipThick` | -1..1 |
| Kulak | `EarSize`, `EarOut` | -1..1 |
| Mimik | `MouthOpen`, `MouthSide`, `BrowOne`, `LidLow`, `LookX`, `LookY` | -1..1 (`MouthOpen` 0..1) |
| Teknik | `UnderHat` (şapka takılınca saç kafaya yapışır), `OverCoat` (kalın üst giyilince sakal ve takı öne gelir), `UnderSleeve` (uzun kol altında bedenin kolu incelir) | 0..1 |

Düzenleyicideki "Kilo" sürgüsü eksi yönde `Thin`, artı yönde `Fat` kullanır. Teknik şekilleri oyuncu seçmez, giyilenlerden çıkar.

**Büyük bedende bozulmama kuralları:**
- Kalça ekleminin üstündeki kumaş uyluğa değil leğen kemiğine ve bele bağlıdır; yoksa şişman biri koşarken etek ve kemer bacakla birlikte savrulur.
- Koltuk altının altındaki kumaşta kol ağırlığı yoktur.
- Sakal, kilo ve irilik için gövdenin değil altındaki çene derisinin hareketini izler.

**Mimikler** (`UCOMP_Avatar`): yüz ruh hâline göre hareket eder. Göz kırpma ve bakış kendi kendine, ağız sesli sohbetin ses düzeyiyle açılır; gülme, şaşırma, kızma, acı ve yorgunluk oyundaki olaylardan gelir. Hepsi her makinede ayrı hesaplanır, ağa yük bindirmez. Uzaktaki yüz kıpırdamaz.

**Düzenleyicide yeni sürgüler:** "Alt göz kapağı", "Tek kaş", "Çarpık gülüş".

**Veri:** `DT_AvatarParts` (parçalar; her birinin kalıcı bir kod numarası var), `DT_AvatarColors` (renkler), `DT_AvatarPresets` (Koca, Zargana, gardiyanlar, satıcılar). Görünüm `FRYAvatar` içinde yaklaşık 60 bayttır.

**Ağ:** istemci yalnızca seçimini yollar. Sunucu her değeri tabloya ve aralığa göre düzeltir, gardiyana ait parçaları reddeder, sıklığı sınırlar ve `PS_Prisoner` üzerinden herkese çoğaltır.

## 5. Dosyalar
- `Tools/Blender/avatar_kit_g161.py`: beden, uzay eğmeleri, parça sınıfı, dışa aktarma, resimler.
- `Tools/Blender/avatar_<grup>_g161.py`: parçalar (saç, yüz kılı, şapka ve gözlük, kıyafet, görevli kıyafetleri).
- `Tools/Blender/avatar_look_g167.py`: G-167'nin görünüşü (kafa, omuz, bel, kol, yüz) tek eğmede.
- `Tools/Blender/avatar_prisonwear_g167.py`, `avatar_prisonhats_g167.py`, `avatar_prisongear_g167.py`: mahkûm işi kıyafet, şapka, gözlük ve takılar.
- `Tools/Blender/hand_g55.py`, `hand_grasp_g167.py`: el ve tutuş pozları. `build_wrestle_arms_g167.py`: bilek güreşinin kolları.
- `Tools/Blender/fix_clips_g167.py`: hareketleri yeni bedende ölçer (el gövdeye giriyor mu, bilek burkuluyor mu) ve düzeltir.
- `Tools/UE5/import_avatar_g161.py`: Unreal'a aktarma, malzeme, tablolar. `view_avatar_g161.py`: motor resimleri.
- Ölçüm sonuçları: `docs/test/g167/`.

## 6. Kare süresi (önce ve sonra)
Ölçüm: `Tools/UE5/time_avatar_g161.py`, RTX 4050 dizüstü, 1600x900, ada haritası, boş iskelenin üstünde 8 mahkûm ve 2 gardiyan, duran pozda. Sayı, 10 karakterin boş sahneye eklediği çizim süresidir (iki turun aralığı).

| Uzaklık | Eski (tek mesh) | G-161 (beden ve parçalar) | G-167 (yeni beden, yüz, mahkûm parçaları) |
| :--- | ---: | ---: | ---: |
| 4 m | 0,45 – 0,70 ms | 1,07 – 1,31 ms | 1,40 ms |
| 8 m | 0,61 – 0,69 ms | 1,08 – 1,18 ms | 1,24 ms |
| Yukarıdan, 11 m | 0,67 – 0,71 ms | 1,24 – 1,28 ms | 1,32 ms |
| 35 m | 0,72 ms | 1,14 – 1,15 ms | 1,20 ms |

- G-167 sütunu tek turdur (2026-12-26); on karakterin tamamı kareye 0,1 ms kadar ekler.
- Eski hâle göre fark karakter başına yaklaşık 0,05 ms; sekiz oyuncu ve iki gardiyan aynı anda ekrandayken kareye yaklaşık 0,5 ms ekler.
- Uzakta küçük parçalar (kaş, gözlük, takı, el eşyası) hiç çizilmez, bütün parçaların iki uzak kademesi vardır.
- Ölçülmeyen: hareket eden bedenin animasyon süresi ve oyunun içindeki toplam kare süresi.
