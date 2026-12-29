# G-275 — Hitbox, doku, gölge, ışık ve hareket raporu (2026-12-29)

**Nasıl bakıldı:** Oyunun kendisi ekransız çalıştırıldı.
- `Tools/UE5/walk_audit_g275.py` yürünebilen her yeri 50 cm arayla gezdi, oyuncuyu durduran şekil ile görünen modeli karşılaştırdı (117.582 nokta).
- `Tools/UE5/surface_audit_g275.py` dokuları ve malzemeleri taradı.
- 13 bakıştan sabah, öğle, akşam ve gece resimleri alındı.

Gemiler (G-272) ile maden ve roket mağarası (G-261…G-270) bu taramanın dışında.

## 1. Hitbox

| Hata | Yer | Karar |
| :--- | :--- | :--- |
| Tahta köprünün iki ucunda eğik tahtaların çarpışması yok, ayak 31 cm'ye kadar gömülüyor | x 3950–4100 ve x 8500–8700, y −14350 | ✅ düzeldi |
| Gözetleme kulesinin ayakları ve çaprazları modele uymuyor | (−410, −10050) ve (−750, −2600) | ✅ düzeldi |
| Köprü kafesinin çaprazları 31 cm'ye kadar içinden geçiliyor | köprü boyunca 8 parça | ✅ düzeldi |
| Avlu bankının diz hizasında görünmez parça | avlu bankları | ✅ düzeldi |
| Okey ve pişti tabureleri içinden geçiliyor | (11506, −14837) ve (11100, −14726) | ✅ boşken durdurur, oturulunca açılır |
| Bilek güreşi tabureleri içinden geçiliyor | (11714, −14451) | bilerek böyle |
| Kontrol noktasının görünmez duvarları, kantin penceresi, kaçış afişinin önü | köprü çıkışı, kantin, koğuş | bilerek böyle |
| Açık köprü kapısının kanatları | (8847, −14664) | bilerek: açıkken kimseyi sıkıştırmaz |
| Köprünün eksik tahtaları oyuncuyu taşıyor, yanlarda halat aralarından geçilmiyor | köprü boyunca | bilerek: denize düşürmez |
| Kale filesi, alet standı, balık sepeti rafı | saha ve iş yerleri | hata değil: ip arası ve tahta altı boşluğu |
| Ağaç gövdelerinin çarpışması 18 cm'ye kadar geniş | 63 ağaç | bırakıldı |

Düzeltmeden sonraki taramada ilk beş satır bir daha çıkmadı (91 bulgu grubu 80'e indi). Yürünen yollar açık.

## 2. Doku ve malzeme

| Hata | Yer | Karar |
| :--- | :--- | :--- |
| Ağaç gövdelerinde sivri kenarlı siyah lekeler | iki adadaki geniş yapraklı ağaçlar | ✅ düzeldi |
| Çalı ve yaprakların içi simsiyah | iki ada | ✅ düzeldi |
| Lavabo aynası titriyor (iki yüzey aynı yerde) | 8 lavabo | ✅ ayna 6 mm öne alındı |
| `texture_pbr_20260108_roughness` sRGB olarak işaretli | yalnızca eski tarla malzemesi | bırakıldı, gözle görülmüyor |
| `T_ShoreMap` ayarları | kıyı | bilerek böyle |

![Solda önce, sağda sonra (açılar farklı)](doku_once_sonra.jpg)

## 3. Gölge ve ışık

- Gölgeler 320 m'ye kadar çiziliyor, bir gölge diliminden ötekine geçiş yumuşak. Ot, taş ve ayak dibine kısa temas gölgesi eklendi.
- Geceden sabaha geçerken gölgeler adayı süpürmüyor: sönen ışık yerinde kalıyor.
- Akşam gökte iki güneş vardı, bir tane kaldı.
- Gündüz, akşam ve gece gölge içi daha aydınlık. Madene düşen gök ışığı aynı oranda kısıldı, maden eskisi kadar karanlık.
- Kontrol noktası lambası, röntgen sigorta kutusu, gardiyanların göğüs lambası ve kule projektörleri kısıldı.

Yeni gölge ayarlarının çizim süresi, aynı oyunda motorun olağan ayarıyla (200 m, 3 dilim, temas gölgesi yok) karşılaştırıldı, 1280×720:

| Bakış | Olağan ayar | Yeni ayar |
| :--- | :--- | :--- |
| Avlu | 7,55 ms | 8,07 ms |
| Ana ada | 7,09 ms | 7,33 ms |
| Orman | 6,29 ms | 6,51 ms |
| İskele | 7,04 ms | 7,34 ms |

![Solda önce, sağda sonra](isik_golge_once_sonra.jpg)

## 4. Karakter hareketi

- Ayakta dönerken ayaklar yerde kalıyor, gövde 50 dereceyi geçince küçük adımlarla arkadan geliyor. Önceden ayaklar yerde kayarak dönüyordu.
- Kalkışta öne, dururken arkaya, koşarak dönerken içe eğiliyor.
- Kalkış ve duruş biraz yumuşadı: 340 cm/sn yürüyüşten duruş yaklaşık 0,2 sn.
- İnişte dizler esniyor.
- Ölçülen: yürürken basan ayak 0,1 saniyede 1 cm'den az oynuyor. İki oyunculu denemede sunucu, istemcinin yürüyüşünü ve dönüşünü düzgün gördü.
- Yüzme ve çömelme animasyonlarına dokunulmadı.

![Hareket kareleri](hareket_kareleri.jpg)
