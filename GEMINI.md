# Rocket Yard — Proje ve Antigravity Ortak Kuralları

## Proje Özeti
- **Motor:** Unreal Engine 5 (C++ Base + Blueprint Child mimarisi)
- **Tür:** 1–8 Kişilik Co-op Mahkum Adası, Kaçakçılık ve Roketle Kaçış Oyunu
- **Ağ Mimarisi:** Listen Server (Steam P2P). Tüm oynanış mantığı **Server-Authoritative** olmalıdır.
- **Kamera:** 1st Person (diğer oyuncular 3. şahıs karakter animasyonuyla görünür).

## Zorunlu Kodlama Kuralları (Tüm Geliştiriciler İçin)
1. **Multiplayer Önceliği:** Yazılan her envanter, zamanlayıcı, ekonomi, pazarlık ve etkileşim kodu `Replicated` ve `Server RPC` kurallarına uygun olmalıdır. Sadece Singleplayer çalışan kod yazma.
2. **İsimlendirme Standardı:**
   - **C++ Sınıfları (UE5 Ön Ekli) -> Blueprint Alt Sınıf Eşleşmeleri:**
     - `AGM_PrisonIsland` -> `GM_PrisonIsland` (GameMode)
     - `AGS_IslandState` -> `GS_IslandState` (GameState)
     - `APC_PrisonerController` -> `PC_PrisonerController` (PlayerController)
     - `ACH_Prisoner` -> `CH_Prisoner` (Character)
     - `UCOMP_PrisonerStash` -> `COMP_PrisonerStash` (ActorComponent)
     - `IInteractableInterface` -> `UInteractableInterface` (Etkileşim arayüzü)
     - `AWorkNodeBase` -> `BP_WorkNode_Base` -> `BP_FishingSpot`, `BP_MineRock`, `BP_TreeNode`, `BP_FarmPlot`
     - `AAI_GuardPatrol` -> `AI_GuardPatrol`
     - `APirateBoatBase` -> `BP_PirateBoat`
     - `ABlackMarketShipBase` -> `BP_BlackMarketShip`
     - `ARocketSiteBase` -> `BP_RocketSite`
   - **Widgetlar (UI):** `WBP_MainHUD`, `WBP_PirateHaggle`, `WBP_BlackMarket`, `WBP_ChoicePrompt`
3. **Sahiplik Sınırları:**
   - Başka bir geliştiricinin üzerinde çalıştığı C++ sınıfının public imzasını bozacak değişiklik yapma; gerekirse arayüz (`UInterface`) kullan.
   - `Map_Island_Main.umap` dosyasına sadece **Kişi 3 (Dünya/Sanat sorumlusu)** dokunur. Kişi 1 ve Kişi 2 kendi test haritalarında (`Content/Maps/TestMaps/`) çalışır.
4. **Hafif Fizik:** Araçlar ve taşınan kutular için tam fizik simülasyonu yerine `AttachToComponent` (Snap) kullan.
5. **Git Branch Kuralı:** `main` dalına doğrudan push atılmaz. Herkes kendi feature branch'inde (`feat/k1-...`, `feat/k2-...`, `feat/k3-...`) çalışır ve Pull Request (PR) ile birleştirir.
6. **Veri Odaklı & Modüler Tasarım:** `12 dk` gündüz / `8 dk` gece döngüsü, çoklu kaynak kotaları, gece teknesi fiyatları, Kara Borsa ürünleri ve roket koltuk parametreleri C++/Blueprint içine sabit gömülmez; `DataTable` / `DataAsset` (`DT_*`) üzerinden okunur.

## Yapay Zeka Ajanları: Yapılacaklar Listesi, Faz Kilidi ve Push Kuralı
Tam metin `AGENTS.md` içinde; her işten önce o dosyayı ve `docs/YAPILACAKLAR.md` dosyasını oku. Özeti:
7. **Tek kaynak:** Yapılacak her iş `docs/YAPILACAKLAR.md` içinde numaralı bir madde (`F1-03` gibi). Listede olmayan iş önce maddeye dönüştürülür.
8. **Faz kilidi:** Sadece **aktif fazın** (tüm maddeleri `[x]` olmayan ilk faz; ⏸ ERTELENDİ olan faz atlanır) maddelerine başlanır. 2026-12-17'den beri aktif bölüm "G — Sürekli güncellemeler", F8 ertelendi. Sonraki fazın maddesi kullanıcı istese bile başlatılmaz. Tek istisna derlemeyi bozan veya oyunu çökerten hatadır; o da önce aktif faza `Fn-Hm` maddesi olarak eklenir.
9. **İşaretleme:** Başlarken madde satırına `— 🚧 Kişi N · tarih · branch` eklenip yalnızca o satır main'e push'lanır (main'e doğrudan push yasağının tek istisnası). Bitince, "Bitti sayılır" kutucuklarının hepsi gerçekten doğrulandıktan sonra `[x]` yapılır ve `— ✅ tarih · Kişi N · commit · PR #n` yazılır. Doğrulanmayan şey işaretlenmez.
10. **Her değişiklikten sonra push:** Her anlamlı adımdan sonra commit ve kendi feature branch'ine `git push`. Oturum push'lanmamış değişiklikle bitirilmez. Derlenmeyen ara durum `wip` türüyle push'lanır, merge edilmez.
