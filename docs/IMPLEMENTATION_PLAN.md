# ROCKET YARD — 3 Kişilik Uygulama Planı (Implementation Plan)

## Roller
- **Kişi 1 (Sistem & Multiplayer / C++):** `GM_PrisonIsland`, `GS_IslandState`, Steam Lobi, `COMP_PrisonerStash`, `AI_GuardPatrol`, RPC & Replication.
- **Kişi 2 (Gameplay, Blueprint & UI):** `BP_FishingSpot` ve diğer iş istasyonları, `WBP_MainHUD`, `WBP_PirateHaggle`, `WBP_BlackMarket`, ses efektleri.
- **Kişi 3 (Dünya, 3D Asset & Atmosfer):** `Map_Island_Main.umap`, stilize/low-poly modeller, ışıklandırma, gece-gündüz atmosferi, temel animasyonlar.

---

## Başlangıç Hazırlığı (Gün 1–3)
1. **Motor & IDE:** 3 kişi aynı UE5 alt sürümünü (ör. `UE 5.4.4` veya `UE 5.5.x`) ve Visual Studio 2022 (*Game development with C++*) kurar.
2. **Proje & GitHub:** Kişi 1, UE5 C++ First Person projesini oluşturur; `.gitignore`, `.gitattributes` (Git LFS) ve `GEMINI.md` dosyalarını kök dizine koyup `main` dalına ilk commit'i atar.
3. **Steam Test ID:** `OnlineSubsystemSteam` ve `Advanced Sessions` ile ücretsiz Steam test AppID (`480` Spacewar) bağlanır.
4. **Discord Kanalları:** `#dosya-kilidi`, `#bug-rapor`, `#haftalik-test`.

---

## Adım Adım Geliştirme Takvimi

### Hafta 1 (Adım 0): 10 Kişilik Lobi & Proximity Voice Chat
- **Kişi 1:** Steam Listen Server (Max 10 oyuncu) kurma/katılma ve Proximity Voice Chat bağlantısı.
- **Kişi 2:** Ana Menü (Oda Kur / Katıl) ve Lobi oyuncu listesi UI'ı.
- **Kişi 3:** Boş test adası + temel mahkum karakter placeholder'ı.
- **Test Kriteri:** 3 kişi farklı bilgisayarlardan Steam üzerinden bağlanıp yaklaştıkça birbirini duyabilmeli.

### Hafta 2 (Adım 1): Greybox Ada & Gün-Gece Döngüsü
- **Kişi 1:** `GM_PrisonIsland` (Server-only faz zamanlayıcı: `Day 5dk -> EveningRollCall 2dk -> Night 3dk -> LateNight 2dk`) ve `GS_IslandState` (Replicated saat/faz/kota/kasa).
- **Kişi 2:** `WBP_MainHUD` (gün, saat, faz, günlük kota barı).
- **Kişi 3:** *Schedule 1* boyutunda (~400x400m) Greybox ada (Avlu/Koğuş, İskele, Gece Koyu, Gizli Mağara).
- **Test Kriteri:** Saat ve faz geçişleri tüm bağlı clientlarda birebir aynı akmalı.

### Hafta 3–4 (Adım 2): Çift Katmanlı Envanter & Balıkçılık
- **Kişi 1:** `COMP_PrisonerStash` (Yasal Sepet vs. Gizli Zula + Kara Borsa Jetonu) ve `BP_WorkNode_Base` C++ sınıfı.
- **Kişi 2:** `BP_FishingSpot`, 3 sn'lik zamanlama barı mini oyunu ve `WBP_ChoicePrompt` (`[E] Gardiyana Teslim Et` vs `[F] Zulaya Sakla`).
- **Kişi 3:** İskele detayları, olta/balık/altın modelleri ve su sesleri.
- **Test Kriteri:** Oyuncu A balıktan çıkan altını kotaya teslim ederken, Oyuncu B zulasına saklayabilmeli.

### Hafta 5–6 (Adım 3): Gardiyan AI, Akşam Sayımı & İspiyonlama
- **Kişi 1:** `AI_GuardPatrol` (Spline devriyesi + görüş konisi), akşam sayımında şüphe/arama kontrolü, 60 sn hücre cezası ve `[G] İhbar Et` (*Snitch*) etkileşimi.
- **Kişi 2:** Şüphe barı UI'ı, hücre geri sayımı ve gardiyan siren/düdük sesleri.
- **Kişi 3:** Gardiyan modeli, el feneri/spot ışığı efekti, avlu duvarları ve hücre odası.
- **Test Kriteri:** Zulalı oyuncu aramada yakalanınca malı silinmeli ve hücreye ışınlanmalı.

### Hafta 7–8 (Adım 4): Gece Korsan Pazarlığı & Gemi Altı Kara Borsa (MVP Tamamlanır)
- **Kişi 1:** `BP_PirateBoat` (Night fazında spawn + Server RPC pazarlık doğrulaması) ve `BP_BlackMarketShip` (günde 1 kez liman + alt güverte dükkanı).
- **Kişi 2:** `WBP_PirateHaggle` (*Schedule 1* tarzı teklif/sabır barı) ve `WBP_BlackMarket` (roket parçaları, zula çantası, sahte alarm).
- **Kişi 3:** Korsan teknesi, ikmal gemisi ve su seviyesindeki gizli alt güverte dükkanı.
- **Test Kriteri:** Balıktan altın sakla -> Aramadan kaç -> Gece korsana sat -> Gemi altından 1 roket parçası al.

### Hafta 9–12 (Adım 5): Roket İnşası, Diğer 3 İş Kolu & Sosyal Kaos
- **Kişi 1 & Kişi 2:** `BP_RocketSite` (5 aşamalı inşa + kalkış alarmı), `BP_WorkNode_Base`'den türetilen Maden/Orman/Tarım istasyonları, koğuşta *Liar's Bar* tarzı zar/blöf mini oyunu.
- **Kişi 3:** Maden, orman, tarım alanları, 5 aşamalı roket modelleri ve kalkış efektleri.

### Hafta 13–16 (Adım 6): Görsel Cila, Stres Testi & Steam Playtest
- Greybox blokların stilize/low-poly assetlerle değişimi, 10 kişilik ağ/FPS optimizasyonu ve ücretsiz Steam Playtest.
