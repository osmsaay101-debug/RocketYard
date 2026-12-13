# ROCKET YARD — GitHub 3 Kişilik Modüler Geliştirme Planı (v2.0)

Bu plan; 3 geliştiricinin GitHub üzerinde birbirini bloklamadan paralel çalışabilmesi ve oyuna sonradan **yeni tekne, yeni iş kolu, yeni eşya veya süre/kota değişikliği** eklendiğinde mevcut sistemlerin bozulmaması için tasarlanmıştır.

---

## 1. Modülerlik ve GitHub Çalışma Kuralları
1. **Veri Odaklı Tasarım (Hardcode Yasağı):**
   - `12 dk` gündüz / `8 dk` gece süreleri, çoklu kaynak kotaları (`50 odun, 20 taş, 30 saman`), tekne alış fiyatları (`Mafya $300`, `Dansöz $500`), roket parça maliyetleri ve koltuk sayısı **asla C++ veya Blueprint içine sabit yazılmaz**; `DataTable` / `DataAsset` (`DT_DailyQuotas`, `DT_NightBoats`, `DT_BlackMarket`, `DT_RocketParts`) üzerinden okunur.
2. **Arayüz (`UInterface`) & Event İzolasyonu:**
   - Yeni bir tekne, iş istasyonu veya mini-oyun eklendiğinde diğer geliştiricinin sınıfına doğrudan bağımlılık kurulmaz; `IInteractableInterface` ve `GS_IslandState` event'leri üzerinden haberleşilir.
3. **GitHub Branch & Dosya Kilidi Kuralları:**
   - `main` dalına doğrudan push atılmaz. Her görev kendi branch'inde geliştirilir ve **Pull Request (PR)** ile birleştirilir:
     - **Kişi 1:** `feat/k1-<gorev>`
     - **Kişi 2:** `feat/k2-<gorev>`
     - **Kişi 3:** `feat/k3-<gorev>`
   - `Content/Maps/Main/Map_Island_Main.umap` dosyasına **sadece Kişi 3** dokunur. Kişi 1 ve Kişi 2 `Content/Maps/TestMaps/` altındaki kendi test haritalarında çalışır.
   - Ortak bir `.uasset` düzenlenmeden önce Discord `#dosya-kilidi` kanalına yazılır.

---

## 2. 3 Kişilik Net Görev ve Sahiplik Tablosu

| Geliştirici | Sorumluluk Alanı | Sahip Olduğu Dosyalar / Sistemler |
| :--- | :--- | :--- |
| **Kişi 1 (Sistem, Multiplayer & C++)** | Ağ, zaman döngüsü, ekonomi, sunucu doğrulaması | `GM_PrisonIsland`, `GS_IslandState` (20 dk döngü: 12dk/8dk), `COMP_PrisonerStash` (çoklu kota, ortak/cep para, melee vurunca para düşürme), `CH_Prisoner` (hareket + melee itme), `PirateBoatBase` (`DT_NightBoats` dinamik tekne & fiyatlama), `BlackMarketShipBase` (bağımsız Kara Borsa Teknesi etkileşim & satın alma RPC), `RocketSiteBase` (ayarlanabilir koltuk & kaçış) |
| **Kişi 2 (Gameplay, Mini-Oyunlar & UI)** | Etkileşim, mini-oyunlar, Blueprint alt sınıfları, HUD/Widgetlar | `BP_WorkNode_Base` ve 4 iş istasyonu (`BP_WoodNode`, `BP_MineRock`, `BP_FarmPlot`, `BP_FishingSpot`), Değerli buluntu seçim UI'ı (`Gardiyana Ver` / `Çal`), *Schedule 1* tarzı **Dedektör Yeşil-Spot** mini-oyunu UI, Gece teknesi satış UI (`Mafya/Dansöz/Esrarkeş/Alkolik`), Kara Borsa Teknesi market UI, *Schedule 1* tarzı Roket montaj mini-oyunları, `WBP_MainHUD` |
| **Kişi 3 (Dünya, 3D Asset & Atmosfer)** | Harita, binalar, tekneler, ışıklandırma, ses/efekt | `Map_Island_Main.umap`: Ana Ada + **Köprü + Mini Koğuş Adası**, Gardiyan X-Ray kontrol binası, **Gardiyan Gemisi**, Gardiyan Gemisinden bağımsız **Kara Borsa Teknesi** modeli, 4+ temalı gece teknesi modelleri, Roket hangarı/rampası + koltuk modülleri, 12dk Gündüz / 8dk Gece ışık & atmosfer geçişleri |

---

## 3. GitHub Sprint & Milestone Takvimi

### Faz 0: Kurulum, Steam Lobi & Test Haritası (Hafta 1)
- **Kişi 1 (`feat/k1-steam-lobby`):** 1–10 kişilik Steam Listen Server (`AppID 480`) kurma/katılma ve Proximity Voice Chat.
- **Kişi 2 (`feat/k2-main-menu`):** Ana Menü (Oda Kur / Katıl), Lobi oyuncu listesi ve temel HUD iskeleti.
- **Kişi 3 (`feat/k3-test-island`):** Temel mahkum placeholder karakteri ve boş ada test sahnesi.
- **PR & Test Kriteri:** 3 kişi farklı bilgisayarlardan Steam üzerinden bağlanıp yaklaştıkça birbirini duyabilmeli.

### Faz 1: 20 Dakikalık Döngü, İki Adalı Greybox & Çoklu Kota (Hafta 2–3)
- **Kişi 1 (`feat/k1-20m-cycle-quota`):** `12 dk Gündüz / 8 dk Gece` sunucu zamanlayıcısı + `DT_DailyQuotas` çoklu kaynak kotası (odun, taş, saman, balık).
- **Kişi 2 (`feat/k2-hud-quota`):** `WBP_MainHUD` üzerinde 20 dk gün/gece saati ve çoklu kaynak kota takip barları.
- **Kişi 3 (`feat/k3-greybox-two-islands`):** Ana Ada + Köprü + **Mini Koğuş Adası** (küçük ahşap evler + ortada ateş) Greybox yerleşimi + sabah gelen Gardiyan Gemisi placeholder'ı.
- **PR & Test Kriteri:** Tüm clientlarda saat 12dk/8dk olarak senkron akmalı; köprüden Mini Koğuş Adası'na geçilebilmeli.

### Faz 2: 4 İş Kolu, Değerli Buluntu & Dedektör Yeşil-Spot Mini-Oyunu (Hafta 4–5)
- **Kişi 1 (`feat/k1-stash-detector`):** `COMP_PrisonerStash` çoklu kaynak + kaçak zula + şüphe barı (gardiyana verince şüphe düşmesi) ve dedektör sonucu sunucu doğrulaması.
- **Kişi 2 (`feat/k2-jobs-and-detector-ui`):** 4 iş kolu mini mekanikleri + değerli buluntu seçim ekranı + *Schedule 1* tarzı hareketli **Yeşil-Spot Dedektör** mini-oyunu.
- **Kişi 3 (`feat/k3-workzones-detector`):** 4 çalışma bölgesi (orman, maden, tarla, iskele) ve köprü başındaki Dedektör kontrol noktası modeli.
- **PR & Test Kriteri:** Odundan altın kesesi / madenden elmas çıkmalı; teslim edince şüphe düşmeli, çalınırsa akşam dedektör yeşil-spot oyunuyla geçirilebilmeli.

### Faz 3: Temalı Gece Tekneleri, Ortak Kasa vs. Cep & Para Düşürme (Hafta 6–7)
- **Kişi 1 (`feat/k1-boats-and-drop-money`):** `DT_NightBoats` tabanlı her gece farklı tekne spawn sistemi, sunucu satış doğrulaması, Ortak Kasa vs. Kişisel Cep ayrımı ve **takım arkadaşına vurunca (melee) yerdeki fiziksel para düşürme**.
- **Kişi 2 (`feat/k2-boat-trade-ui`):** Gece teknesi satış/fiyat karşılaştırma UI'ı ve Ortak Kasa / Cep aktarım arayüzü.
- **Kişi 3 (`feat/k3-themed-boats`):** Mafya, Dansöz, Esrarkeş ve Alkolik teknesi modelleri + gece iskele ışıkları.
- **PR & Test Kriteri:** Her gece farklı tekne gelmeli; aynı elmas farklı teknede farklı fiyata satılmalı; cebinde para olan arkadaşa vurulunca yere para düşmeli.

### Faz 4: Bağımsız Kara Borsa Teknesi (Hafta 8–9)
- **Kişi 1 (`feat/k1-blackmarket-boat`):** Gardiyan gemisinden bağımsız `BlackMarketShipBase` tekne spawn/etkileşim kontrolü ve Kara Borsa satın alma sunucu doğrulaması (`Replicated`).
- **Kişi 2 (`feat/k2-blackmarket-boat-ui`):** `DT_BlackMarket` tabanlı Kara Borsa Teknesi alışveriş arayüzü ve etkileşim entegrasyonu.
- **Kişi 3 (`feat/k3-blackmarket-boat`):** Gardiyan gemisi dış tasarımı + Gardiyan gemisinden bağımsız **Kara Borsa Teknesi** 3D modeli, yanaşma noktası ve ışıklandırması.
- **PR & Test Kriteri:** Oyuncu bağımsız Kara Borsa Teknesi'ne ulaşıp Ortak Kasa (veya kişisel para) ile roket parçası ve koltuk yükseltmesi satın alabilmeli.

### Faz 5: Roket Montaj Mini-Mekanikleri, Koltuk Kaosu & Cila (Hafta 10–12)
- **Kişi 1 (`feat/k1-rocket-seats-escape`):** `DT_RocketParts` aşamaları, ayarlanabilir koltuk sayısı (`MaxSeatCapacity`: ör. 8 kişide 4 koltuk) ve ilk oturanların kaçıp kalanların adada mahsur kalması.
- **Kişi 2 (`feat/k2-rocket-assembly-minigames`):** *Schedule 1* tarzı roket parçası birleştirme mini-mekanikleri ve kalkış geri sayım UI'ı.
- **Kişi 3 (`feat/k3-rocket-and-polish`):** Roket aşama modelleri, koltuk modülleri, kalkış sinematiği/efektleri ve ses/performans optimizasyonu.
- **PR & Test Kriteri:** Kara Borsa'dan alınan parçalar mini-oyunla monte edilip 4 koltuklu roket ateşlendiğinde ilk oturan 4 kişi kaçabilmeli.

---

## 4. Güncel İlerleme Özeti (`main` — PR #32 itibarıyla)

> **Not:** Tüm PR'lar `main` dalına birleştirilmiştir (`0` açık PR). Ekip arkadaşları `git pull origin main` yaptıktan sonra doğrudan `Map_Island_Main.umap` içinde oynanabilir sürümü test edebilir.

### Tamamlananlar
- **Kişi 3 — Dünya, 3D Asset, Atmosfer & Performans (%100 Tamamlandı):**
  - `Map_Island_Main.umap`: Ana Ada, Köprü + Mini Koğuş Adası, Volkanik Krater Roket Alanı, 2 odalı Maden + gizli roket geçidi, Tarla/Bahçe, Balıkçı İskelesi, Orman & Odunculuk Kampı, Gardiyan Gemisi, Bağımsız Kara Borsa Teknesi ve 4 Temalı Gece Teknesi (Mafya, Dansöz, Esrarkeş, Alkolik).
  - 20 dakikalık dinamik Gündüz/Akşam/Gece atmosferi, gerçek Güneş/Ay yörüngesi, akşam sireni ve ada çevresel sesleri.
  - Roket fırlatma efektleri (`RocketLaunchFXController`) + `SM_Rocket_LaunchPad` / `SM_Rocket_Flyer` ayrımı (roket rampadan bağımsız yükselir).
  - 4 stilize 2K PBR el aleti (`SM_Tool_PickAxe`, `SM_Tool_Hoe`, `SM_Tool_FishingRod`, `SM_Tool_Flashlight`) + Gardiyan Elektroşok Cihazı (`SM_Tool_Taser`).
  - Otomatik LOD + Draw Distance + gece feneri gölge optimizasyonu (%89.4 uzak üçgen azaltımı).
- **Karakterler & Animasyonlar (PR #25, #32):**
  - **Mahkum (`SK_Prisoner_AccuRIG`):** 118 kemikli AccuRIG UE5 iskeleti + özel `Idle / Walk / Run / Jump / Carry / Shove` animasyonları.
  - **Gardiyan (`SK_Guard_AccuRIG` — PR #32):** 118 kemikli AccuRIG UE5 iskeleti + `M_SK_Guard_V2` materyali + özel `Idle / Walk / Run` animasyonları, zemine otomatik oturan devriye (`SnapToGroundSafe`), durak noktası beklemesi ve takılma kurtarma.
  - **Gardiyan Kızdırma & Elektroşok (PR #32):** Aletle vurulan gardiyan sinirlenip sağ elinde mavi kıvılcımlı elektroşok (`SM_Tool_Taser` + `SFX_Guard_Taser`) ile koşarak kovalar; yakalarsa oyuncuya **3.5 sn elektroşok** verir (kamera yere yatar + titrer, hareket kilitlenir).
  - Köprü / bina / iskele / tarla çarpışma (`ComplexAsSimple` + gereksiz convex hull temizliği) ve görünmez duvar düzeltmeleri.
- **Kişi 1 & Kişi 2 Entegrasyonu + Fiziksel İş Mekanikleri (PR #25–#31):**
  - Tüm `DataTable` bağlantıları (`DT_DailyQuotas`, `DT_NightBoats`, `DT_RocketParts`, `DT_BlackMarket`) ve `BP_GM_PrisonIsland_MVP` / `BP_PrisonerController_K2` haritaya bağlandı.
  - Özel 9-slice **Hurda-Pop Perçinli Sac UI Teması** (`RocketYardUIBuilder.cpp` + `Content/UI/Theme/`) — Kişi 2'nin `WBP_*.uasset` Blueprint'lerine dokunmadan tüm 11 arayüze uygulandı; HUD'a nişangah, canlı `Sepet / Gizli Zula` sayacı ve el aleti hotbar'ı eklendi.
  - **Fiziksel Odunculuk (`AChoppableTree` / `AFallenLogPickup` — PR #28):** Haritada **160 kesilebilir ağaç**, 12 vuruş dayanıklılık, gövdeye yapışık mat Hurda-Pop hedef işareti (**2× kritik**), fiziksel devrilme + oyuncuya çarpma, kesilince kalan ağaç kökü + `95 sn` sonra kökten yeniden büyüme, yerden toplanabilir kütükler.
  - **Çift Taraflı Kazma/Balta (`[R]` — PR #28):** `[1]` slotundayken **`R`** ile **BALTA** ↔ **KAZMA** çevirme animasyonu; sadece Balta tarafı ağaç keser.
  - **Fiziksel Balıkçılık (`AFishingBobber` — PR #30):** `[3]` Olta ile basılı tutup şarj ederek suya atma, görünür olta ipi, şamandıra + ısırma/çekme sistemi, büyük balık / kaçak ganimet (Altın Saat, Kaçakçı Sandığı) ve co-op'ta takım arkadaşını oltayla çekebilme; özel `SFX_Fish_Splash / Bite / Catch`.
  - **Fiziksel Tarla (`AFarmCropPlot` / `AHarvestBundlePickup` / `AFarmMole` — PR #31):** `[2]` Çapa ile **28 ekilebilir/biçilebilir tarla parseli** (3 vuruşta 2 Saman demeti + çapalama ile `48 sn`'de yeniden büyüme), %25 şansla çıkan **köstebek vurma** (+3 bonus Saman), kaçak eşya yok; tarla görünmez duvar/collision sorunu kalıcı olarak çözüldü; özel `SFX_Farm_Hoe / Mole_Pop / Mole_Whack`.

### Sıradaki Önerilen İşler
- **Fiziksel Madencilik:** 4 işten popup minigame'i kalan tek iş — Volkan madeninde `[1]` Kazma modu (`[R]` ile çevrilen uç) ile kırılabilir maden damarları.
- **Steam Co-op Çoklu Oyuncu Testi:** 2+ bilgisayar arasında Steam (`AppID 480`) lobi, sesli sohbet, fiziksel işler ve gardiyan elektroşok senkronizasyon testi.
