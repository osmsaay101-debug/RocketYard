# Rocket Yard — Sanat Stil Rehberi

> **Madde:** F0-07 · **Durum:** onaylandı (2026-12-15) — karar **B, stilize low-poly**
> Bu rehber oyunun tek bir görsel dil konuşması için yazıldı. F7'deki sanat maddeleri bu karara göre yapılır. Yeni bir model, doku ya da malzeme oyuna girmeden önce buradaki kurallara uymalı.

## 1. Sorun: iki tarz karışık
Şu an oyunda iki ayrı tarz yan yana duruyor:
- **Düz, çizgi film tarzı tiling dokular:** çimen, kum, deniz, tahta, oluklu sac. Çoğu 512 px, düşük kontrastlı (parlaklık sapması 0,03–0,06).
- **AI ile üretilmiş, parçalı modeller ve atlaslar:** roket, kabin, gemiler, aletler, karakterler. Işık ve gölge dokunun içine işlenmiş. 2048–4096 px, yüksek kontrastlı (parlaklık sapması 0,10–0,18).

Bu iki tarz yan yana gelince sahne "ucuz" görünüyor: düz zeminin üstünde ayrıntılı, kirli ve ışığı içine işlenmiş modeller duruyor.

## 2. Denenen adaylar: `Map_StyleTest`
Harita: `Content/Maps/TestMaps/Map_StyleTest.umap`. Aynı 9 nesne üç sıra hâlinde duruyor: mahkûm, gardiyan, kasa, varil, sandalye, tabela, mısır, palmiye, kaya.
- Harita `Tools/UE5/build_style_test_map.py` ile yeniden kurulabilir.
- Malzemeler `Content/Art/StyleTest/` klasöründe.
- Ekran görüntüleri `docs/img/stil_test/` klasöründe.

| Aday | Ne yapıldı | Görüntü |
| :--- | :--- | :--- |
| **A — Mevcut** | Nesnelerin şu anki malzemeleri | [sıra](img/stil_test/style_row_A.png) · [yakın](img/stil_test/style_detail_A.png) |
| **B — Stilize low-poly** (önerilen) | Her malzeme yuvasına paletten tek renk ve hafif yukarıdan aşağı gradyan (`M_StyleTest_Flat`). Doku ve normal haritası yok. | [sıra](img/stil_test/style_row_B.png) · [yakın](img/stil_test/style_detail_B.png) |
| **C — Palete çekilmiş doku** | Mevcut BaseColor dokusu kalıyor; doku soldurulup palet rengine boyanıyor, normal haritası kapalı (`M_StyleTest_Toned`). | [sıra](img/stil_test/style_row_C.png) · [yakın](img/stil_test/style_detail_C.png) |

**Gözlemler**
- **B:** Sahne tek parça görünüyor. Mahkûm turuncusu ve gardiyan lacivert uzaktan seçiliyor. Kaya ve ağaç gibi AI modellerinin kırık yüzeyleri, düz renkte bilinçli "low-poly" görünüme dönüşüyor. Kayıp: kasanın üstündeki şişeler gibi ince ayrıntılar.
- **C:** A'dan daha uyumlu, ama dokulardaki işlenmiş ışık hâlâ duruyor. Mahkûm üniforması soldurulunca turuncu kayboldu ve beyaza döndü. Her doku için ayrı ayar gerekiyor.
- **A:** Kaya, mısır ve mahkûm koyu ve kirli. Palmiye ve kum çok parlak ve düz. Bu fark sahnenin en büyük sorunu.

**Öneri: B.** Sebepleri:
1. Mevcut AI modelleri yeniden modellenmeden tutarlı hâle geliyor.
2. Doku belleği ve indirme boyutu ciddi düşüyor.
3. Yeni nesne eklemek kolaylaşıyor: modeli yap, paletten renk ver.

İnce ayrıntı gereken birkaç kahraman nesne için (roket, gemiler, karakter yüzü) B'nin üstüne **küçük bir palet atlası** eklenebilir. Bu, 256 px'lik tek bir doku ve UV'leri renk karelerine oturtmak demek.

> **Karar (3 kişi, 2026-12-15):** ☐ A · ☑ **B** · ☐ C — Kişi 1, 2 ve 3 onayladı (PR #49). Kahraman nesneler için 256 px palet atlası da kabul edildi.

## 3. Renk paleti
Doğal renkler mevcut dokulardan ölçüldü: baskın renk, k-means ile. "Önerilen" diye işaretlenenler ölçülmedi, seçildi. `build_style_test_map.py` içindeki `PALETTE` ile aynı.

| Ad | Hex | Nereden | Kullanım |
| :--- | :--- | :--- | :--- |
| deniz | `#126AA5` | ölçüldü (`T_Ocean_Stylized`) | deniz, su |
| deniz sığ | `#1284C1` | ölçüldü | kıyı suyu |
| köpük | `#B7FFFF` | ölçüldü | dalga köpüğü |
| kum | `#E1C589` | ölçüldü (`T_Sand_Stylized`) | plaj, yol |
| çimen | `#449336` | ölçüldü (`T_Grass_Stylized`) | çimen |
| çimen açık | `#51A63D` | ölçüldü | çimen vurgusu |
| yaprak | `#267A2E` | ölçüldü (`T_Foliage_Detailed`) | ağaç, çalı |
| kabuk | `#573723` | ölçüldü (`T_TreeBark_Detailed`) | ağaç gövdesi |
| tahta | `#84502C` | ölçüldü (`T_Wood_Planks`) | iskele, kasa, tabela |
| kaya | `#6B7175` | ölçüldü, biraz açıldı (`T_Rock_Detailed` ortalaması `#656B6F`) | kaya, maden |
| toprak | `#553822` | ölçüldü (`T_Farm_SoilFurrow`) | tarla, toprak |
| mısır | `#D8A82A` | ölçüldü (`T_Farm_CornGold`) | mısır, saman |
| metal | `#7C8790` | önerilen | sac, makine |
| koyu metal | `#34383C` | önerilen (F1-15) | alet gövdesi, siyah plastik |
| pas | `#9A5B34` | önerilen | eski metal, varil |
| mahkûm turuncu | `#E0662A` | önerilen | mahkûm üniforması (oyuncu her yerde seçilsin) |
| gardiyan lacivert | `#2F4B71` | ölçüldü (`T_SK_Guard_V3`) | gardiyan, gardiyan gemisi |
| ten | `#C6906E` | ölçüldü (`T_SK_Prisoner_V3`'ün açık tonu) | ten |
| beyaz | `#E9E4D8` | önerilen | roket gövdesi, tabela yazısı |
| kırmızı | `#B8322A` | önerilen | alarm, roket şeridi, tehlike |

**Kurallar**
- Oynanışı anlatan renkler başka bir yerde kullanılmaz: mahkûm turuncu, gardiyan lacivert ve alarm kırmızı. Örneğin turuncu bir varil, oyuncuyla karışır.
- Gece gemilerinin ve Kara Borsa'nın ışık renkleri (pembe, mor, altın) yalnızca ışıkta ve emissive'de kullanılır, yüzey renginde kullanılmaz.
- Yeni bir renk gerekiyorsa önce bu tabloya eklenir.

## 4. Doku çözünürlükleri

| Tür | En çok | Not |
| :--- | :--- | :--- |
| Karakter (mahkûm, gardiyan, NPC) | 2048 | yüz ve el için tek atlas |
| Prop (el boyu ile mobilya arası) | 1024 | küçük prop için 512 yeterli |
| Büyük yapı, gemi, roket | 2048 | |
| Tiling zemin dokusu | 1024 | 512 yeterliyse 512 |
| **4096** | **yasak** | |

**Şu anki durum (ölçüldü):** İçe aktarılmış 4096 px doku sayısı 16. Bunlar roket, iki roket aşaması, tuvalet sandalyesi, Kara Borsa teknesi, StripClub teknesi ve gardiyan gemisi dokuları; hepsi F7'de 2048'e indirilecek. Kaynak PNG dağılımı: 512 px'te 39, 1024'te 123, 2048'te 44, 4096'da 13.

B tarzında çoğu nesnenin dokusu olmaz. Doku sadece palet atlası (256 px) ve gerekirse normal haritası olur.

## 5. Üçgen bütçeleri (LOD0)

| Tür | Bütçe | Şu an (ortanca / en büyük) |
| :--- | :--- | :--- |
| Karakter | ≤ 20 000 | ölçülmedi |
| Alet (1. şahıs) | ≤ 5 000 | 2 124 / 4 604 ✅ |
| Küçük prop | ≤ 2 000 | |
| Orta prop (varil, sandalye, kasa) | ≤ 5 000 | prop ortancası 528; en büyükleri bitki kümeleri (aşağıda) |
| Bitki (tek ağaç ya da çalı) | ≤ 3 000 | |
| Bitki kümesi (tarla, mısır) | ≤ 10 000, instanced | `SM_Farm_Weed_*` 50 000, `SM_Farm_CornFieldCrops` 25 360 ❌ |
| Gemi | ≤ 30 000 | ortanca 24 000, `SM_Boat_StripClub_Hull` 49 984 ❌ |
| Bina ve yapı | ≤ 15 000 | ortanca 1 308 |
| Arazi parçası | ≤ 60 000 | `SM_MainIsland_V2` 52 182 ✅ |
| Roket | ≤ 35 000 | `SM_Rocket_Full` 35 000 ✅ |

Bütçeyi aşan bir nesne için PR'da gerekçe yazılır.

## 6. Çarpışma
- **Varsayılan:** basit şekiller (kutu, kapsül, küre, en çok 8 convex). Collision Complexity = "Default" ya da "Simple as complex".
- **"Complex as simple" yalnızca** yürünen zeminde: arazi, plaj, iskele, köprü, rampa, merdiven.
- Yürünmeyen ama çarpılması gereken her nesnenin en az bir basit çarpışma şekli olur. Şekli olmayan nesnenin içinden geçilir.
- Küçük ve önemsiz nesnelerin (şişe, para destesi, ot) çarpışması kapalı olur: `NoCollision` ya da sadece `Visibility`.

**Şu anki durum (ölçüldü):** 196 static mesh'in 80'i "complex as simple". Bunların arasında yürünmeyen nesneler de var: `SM_TradeCrate`, `SM_QuotaBin`, `SM_WashedBarrel`, `SM_CashWad`, `SM_RocketConsole`, `SM_ArmWrestleTable` ve diğerleri. 36 mesh'te hiç basit çarpışma şekli yok. Liste F7'de düzeltilecek; F1-16 ve F4-04'teki "içinden geçme ve takılma" sorunlarıyla ilgili.

### Bilinçli olarak çarpışmasız modeller (F1-16, 2026-12-15)
`Tools/UE5/audit_collision.py` hiç basit şekli olmayan ve "complex as simple" de olmayan modelleri listeler. F1-16'da bu listedeki 36 modelin ikisine çarpışma eklendi: `SM_Farm_Scarecrow` (6 convex) ve `SM_Farm_HayAndCart` (8 convex). Haritadaki bileşenleri de `BlockAll` yapıldı. Kalan 34 model **bilerek** çarpışmasız:

| Grup | Modeller | Neden |
| :--- | :--- | :--- |
| Ekinler | `SM_Farm_DenseCornCluster`, `SM_Farm_DroopingCornCob`, `SM_Farm_OrganicCornCrops`, `SM_Farm_CornFieldCrops`, `SM_Farm_Weed_Gold/Green/Purple`, `SM_Farm_ExoticPlant_Detailed`, `SM_Farm_PumpkinPatch` | Oyuncu tarlanın içinde yürür ve hasat eder. Tarla kodu bileşenleri `NoCollision` kurar (`FarmCropPlot.cpp`). Vurma için ayrı bir küre kullanılır. |
| Elde ya da arayüzde | `SM_Prisoner_V3_FPArm`, `SM_Prisoner_V3_FPArm_Flash`, `SM_FishingRod_Reel`, `SM_Upg_*` (16 alet yükseltmesi) | Karakterin elindeki aletler ve yükseltme önizlemesi. Çarpışırlarsa oyuncuyu iter. Kod kapatır (`CH_Prisoner.cpp`, `ItemUpgradePreviewStage.cpp`). |
| Ana gövdesi çarpışan parçalar | `SM_DormBridgeGate_Chains`, `SM_XRay_FuseLever`, `SM_MineTimber_Lamp` | Kapı ve çerçeve, sigorta kutusu ve maden duvarı zaten çarpışıyor. Kod bu parçaları bilerek kapatır (`DormBridgeGate.cpp`, `XRayFuseBox.cpp`, `VoxelMineGrid.cpp`). |
| Görsel | `SM_Boat_StripClub_DiscoBall`, `SM_Sky_StarDome`, `SM_Farm_OrganicSoilField` | Disko topu zeminden 185 cm yukarıda dönen bir görsel (`DiscoBallActor.cpp`). Yıldız kubbesi gökyüzü. Tarla toprağı görüntüden ibaret; oyuncu altındaki arazide yürür. |

Yeni bir model bu listeye ancak bir nedenle girer ve neden bu tabloya yazılır.

## 7. LOD
- LOD0'ı 2 000 üçgenden fazla olan her mesh'in en az 3 LOD'u olur. Önerilen azaltma: %50, %25, %12.
- Ekran boyutu eşikleri: 1,0 / 0,5 / 0,25 / 0,1. Gemi ve yapılarda son LOD 500 üçgenin altında olur.
- Bitki kümeleri Foliage ya da HISM ile yerleştirilir ve uzakta kaybolur (cull distance).
- **Şu anki durum (ölçüldü):** 196 mesh'in 154'ünün tek LOD'u var.

## 8. Adlandırma ve klasörler

| Ön ek | Tür | Örnek |
| :--- | :--- | :--- |
| `SM_` | Static mesh | `SM_Dorm_WoodPier` |
| `SK_` | Skeletal mesh | `SK_Prisoner_V3_Clean` |
| `T_` | Doku; son ek türü söyler: `_BaseColor`, `_Normal`, `_ORM`, `_Mask` | `T_SM_Rocket_BaseColor` |
| `M_` | Ana malzeme (master). Az sayıda olur | `M_Prop_Flat` |
| `MI_` | Malzeme örneği. Nesnelerde bu kullanılır | `MI_Prop_Flat_Tahta` |
| `Anim_` | Animasyon (projede yerleşik kullanım) | `Anim_Prisoner_V3_Run` |
| `BP_`, `WBP_`, `DT_` | Blueprint, widget, veri tablosu | GEMINI.md'deki tablo |

- **Klasör:** `Content/Art/<Bölge ya da Tür>/<Nesne>/`. Bir nesnenin mesh'i, dokuları ve MI'ları aynı klasörde durur.
- **Şu anki durum (ölçüldü):** 205 `M_` ve 31 `MI_` var. Neredeyse her nesnenin kendi ana malzemesi var. B kararıyla bunlar birkaç ana malzemeye ve onların MI'larına indirilir. `texture_` ön ekli 4 doku yeniden adlandırılacak.

## 9. AI ile üretilen modeli oyuna sokmadan önce
Hunyuan3D, Meshy ve benzeri araçlardan gelen her model bu listeden geçer. PR'da hangi adımların yapıldığı işaretlenir.

1. **Ölçek ve yön:** 1 birim = 1 cm. Mahkûm 180 cm. Pivot tabanın ortasında, ön yüz +X'e bakıyor.
2. **Temizlik:** içeride kalan ve görünmeyen yüzleri sil. Üst üste binen vertex'leri birleştir. Kopuk küçük parçaları sil. Normalleri düzelt ("auto smooth" ya da düz gölgeleme).
3. **Üçgen sayısı:** bölüm 5'teki bütçeye indir (Decimate ya da remesh). Siluet korunsun.
4. **Doku:** B tarzında dokuyu kaldır, paletten renk ver. Doku kalacaksa:
   - içine işlenmiş ışığı, gölgeyi ve AO'yu temizle (de-light);
   - parlama lekelerini sil;
   - bölüm 4'teki boyuta indir;
   - renkleri palete çek.
5. **Malzeme:** yeni `M_` açma. Mevcut ana malzemeden `MI_` yap. En çok 2 malzeme yuvası.
6. **Çarpışma:** bölüm 6'ya göre basit şekil ekle.
7. **LOD:** bölüm 7'ye göre üret.
8. **Ad ve klasör:** bölüm 8'e göre.
9. **Kontrol:** nesneyi `Map_StyleTest` haritasına A, B ve C sıralarının yanına koy. Uyumsuz görünüyorsa düzelt.
10. **Kaynak notu:** PR'a hangi araçla üretildiğini ve hangi referanstan geldiğini yaz.

## 10. Onay
Üç kişi PR #49'da **B**'yi onayladı. Bu rehber artık bağlayıcı: F7'deki sanat maddeleri ve yeni eklenen her nesne bu kurallara göre yapılır. Kural değişikliği yeni bir PR ve 3 kişinin onayıyla olur.
