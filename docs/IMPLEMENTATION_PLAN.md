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
| **Kişi 1 (Sistem, Multiplayer & C++)** | Ağ, zaman döngüsü, ekonomi, sunucu doğrulaması | `GM_PrisonIsland`, `GS_IslandState` (20 dk döngü: 12dk/8dk), `COMP_PrisonerStash` (çoklu kota, ortak/cep para, melee vurunca para düşürme), `CH_Prisoner` (su altı nefes/yüzme + melee itme), `PirateBoatBase` (`DT_NightBoats` dinamik tekne & fiyatlama), `BlackMarketShipBase` (su altı giriş & satın alma RPC), `RocketSiteBase` (ayarlanabilir koltuk & kaçış) |
| **Kişi 2 (Gameplay, Mini-Oyunlar & UI)** | Etkileşim, mini-oyunlar, Blueprint alt sınıfları, HUD/Widgetlar | `BP_WorkNode_Base` ve 4 iş istasyonu (`BP_WoodNode`, `BP_MineRock`, `BP_FarmPlot`, `BP_FishingSpot`), Değerli buluntu seçim UI'ı (`Gardiyana Ver` / `Çal`), *Schedule 1* tarzı **Dedektör Yeşil-Spot** mini-oyunu UI, Su altı nefes barı UI, Gece teknesi satış UI (`Mafya/Dansöz/Esrarkeş/Alkolik`), Kara Borsa market UI, *Schedule 1* tarzı Roket montaj mini-oyunları, `WBP_MainHUD` |
| **Kişi 3 (Dünya, 3D Asset & Atmosfer)** | Harita, binalar, tekneler, ışıklandırma, ses/efekt | `Map_Island_Main.umap`: Ana Ada + **Köprü + Mini Koğuş Adası** (küçük ahşap evler + ortada kamp ateşi), Dedektör kapısı, **Gardiyan Gemisi** + su altı gizli giriş tüneli + gemi altı Kara Borsa içi, 4 temalı gece teknesi modelleri, Roket hangarı/rampası + koltuk modülleri, 12dk Gündüz / 8dk Gece ışık & atmosfer geçişleri |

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

### Faz 4: Gardiyan Gemisi Altı Su Altı Gizli Kara Borsa (Hafta 8–9)
- **Kişi 1 (`feat/k1-underwater-blackmarket`):** Su altı yüzme + nefes/oksijen barı (`Replicated`), geminin arkasından yakalanmadan giriş kontrolü ve Kara Borsa satın alma doğrulaması.
- **Kişi 2 (`feat/k2-oxygen-and-market-ui`):** Su altı nefes barı UI'ı ve `DT_BlackMarket` tabanlı Kara Borsa alışveriş arayüzü.
- **Kişi 3 (`feat/k3-guard-ship-underwater`):** Gardiyan gemisi dış/iç tasarımı, su altı gizli giriş tüneli ve gemi altı Kara Borsa dükkanı.
- **PR & Test Kriteri:** Oyuncu nefesini tutarak su altından gemi arkasına yüzüp gardiyana yakalanmadan Kara Borsa'dan ortak parayla roket parçası alabilmeli.

### Faz 5: Roket Montaj Mini-Mekanikleri, Koltuk Kaosu & Cila (Hafta 10–12)
- **Kişi 1 (`feat/k1-rocket-seats-escape`):** `DT_RocketParts` aşamaları, ayarlanabilir koltuk sayısı (`MaxSeatCapacity`: ör. 8 kişide 4 koltuk) ve ilk oturanların kaçıp kalanların adada mahsur kalması.
- **Kişi 2 (`feat/k2-rocket-assembly-minigames`):** *Schedule 1* tarzı roket parçası birleştirme mini-mekanikleri ve kalkış geri sayım UI'ı.
- **Kişi 3 (`feat/k3-rocket-and-polish`):** Roket aşama modelleri, koltuk modülleri, kalkış sinematiği/efektleri ve ses/performans optimizasyonu.
- **PR & Test Kriteri:** Kara Borsa'dan alınan parçalar mini-oyunla monte edilip 4 koltuklu roket ateşlendiğinde ilk oturan 4 kişi kaçabilmeli.
