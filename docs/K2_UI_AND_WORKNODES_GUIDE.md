# Kişi 2 — UI, Mini-Oyunlar ve İş İstasyonları Entegrasyon Rehberi (Faz 0–5)

Bu rehber; `feat/k2-prototype-ui-minigames` dalında eklenen tüm Kişi 2 C++ taban sınıflarını (`Source/RocketYard/UI/`), DataTable CSV'lerini (`Content/Data/`) ve UE 5.8 Editor otomasyon scriptini (`Tools/K2_UE5_Setup.py`) özetler.

---

## 1. Otomatik UE 5.8 Kurulumu

`Tools/K2_UE5_Setup.py` scripti UE 5.8'de çalıştırıldığında şunları **tek seferde otomatik üretir**:
1. `/Game/Data/` altında 4 DataTable (`DT_DailyQuotas`, `DT_NightBoats`, `DT_BlackMarket`, `DT_RocketParts`)
2. `/Game/UI/` altında 9 Widget Blueprint (`WBP_MainMenu`, `WBP_MainHUD`, `WBP_ChoicePrompt`, `WBP_DetectorMiniGame`, `WBP_WorkMiniGame`, `WBP_NightBoatTrade`, `WBP_BlackMarket`, `WBP_RocketAssembly`, `WBP_MatchEnd`)
3. `/Game/Blueprints/WorkStations/` altında `BP_WorkNode_Base` ve 4 iş istasyonu (`BP_WoodNode`, `BP_MineRock`, `BP_FarmPlot`, `BP_FishingSpot`)

---

## 2. Widget Blueprint Sınıfları ve `BindWidgetOptional` İsimleri

> Tüm bağlantılar `BindWidgetOptional` olduğu için eksik widget derlemeyi kırmaz; Designer tarafında aşağıdaki isimler verildiğinde C++ mantığı otomatik bağlanır.

### A) `WBP_MainMenu` → Parent: `UWBP_MainMenuBase` (Faz 0)
- `Btn_HostLobby` (`UButton`), `Btn_JoinLobby` (`UButton`), `Btn_LeaveLobby` (`UButton`), `Chk_LANMode` (`UCheckBox`), `Txt_LobbyStatus` (`UTextBlock`), `Txt_PlayerList` (`UTextBlock`)

### B) `WBP_MainHUD` → Parent: `UWBP_MainHUDBase` (Faz 1 + Faz 4 Oksijen)
- `Txt_DayNumber`, `Txt_PhaseName`, `Txt_PhaseTimer`, `Txt_QuotaSummary`, `Txt_SharedVault`, `Txt_PersonalCash`, `Txt_ActiveNightBoat`, `Txt_StatusToast` (`UTextBlock`)
- `Bar_Suspicion`, `Bar_Oxygen`, `Bar_RocketProgress` (`UProgressBar`) + `BP_OnQuotasRefreshed`

### C) `WBP_ChoicePrompt` → Parent: `UWBP_ChoicePromptBase` (Faz 2)
- `Txt_ItemName`, `Txt_ItemValue`, `Btn_HandOverToGuard` (`[E]`), `Btn_StealToStash` (`[F]`)

### D) `WBP_DetectorMiniGame` → Parent: `UWBP_DetectorMiniGameBase` (Faz 2 — Yeşil Spot)
- `Bar_Needle` (`UProgressBar`), `Txt_Instruction` (`UTextBlock`), `Btn_StopNeedle` (`UButton`, `[Space]`)
- Şüphe arttıkça `GreenZoneStart`–`GreenZoneEnd` aralığı otomatik daralır.

### E) `WBP_WorkMiniGame` → Parent: `UWBP_WorkMiniGameBase` (Faz 2 — 4 İş Kolu)
- `Bar_TimingNeedle` (`UProgressBar`), `Txt_JobTitle`, `Txt_HitsProgress` (`UTextBlock`), `Btn_ActionHit` (`UButton`, `[Space]`/`[E]`)

### F) `WBP_NightBoatTrade` → Parent: `UWBP_NightBoatTradeBase` (Faz 3 — Gece Teknesi & Kasa/Cep)
- `Txt_BoatName`, `Txt_PriceComparison`, `Txt_PersonalCash`, `Txt_SharedVault` (`UTextBlock`)
- `Btn_DepositHalfToVault`, `Btn_DepositAllToVault`, `Btn_Close` (`UButton`)
- `NightBoatsDataTable` özelliğine `DT_NightBoats` atanınca 4 teknenin fiyat karşılaştırmasını gösterir.

### G) `WBP_BlackMarket` → Parent: `UWBP_BlackMarketBase` (Faz 4 — Bağımsız Kara Borsa Teknesi)
- `Txt_MarketHeader`, `Txt_CatalogSummary`, `Txt_Balances` (`UTextBlock`), `Btn_Close` (`UButton`)
- `BlackMarketDataTable` özelliğine `DT_BlackMarket` atanınca roket parçaları ve kaçak ekipmanları listeler (`BP_OnCatalogLoaded` event'ini tetikler).

### H) `WBP_RocketAssembly` → Parent: `UWBP_RocketAssemblyBase` (Faz 5 — Roket Montaj & Koltuklar)
- `Txt_StageTitle`, `Txt_SeatStatus`, `Txt_LaunchCountdown` (`UTextBlock`), `Bar_AssemblyProgress` (`UProgressBar`)
- `Btn_BoltStep` (`[Space]`/`[E]`), `Btn_InstallExtraSeat` (`Server_InstallRocketSeat`), `Btn_Close` (`UButton`)
- `InitWithRocketSite(RocketSite, 5)` çağrıldığında aşama ilerlemesini, koltuk doluluğunu (`SeatedPrisoners / MaxSeatCapacity`) ve kalkış geri sayımını canlı gösterir; tamamlanınca `Server_CompleteRocketAssembly` RPC'sini gönderir.

### I) `WBP_MatchEnd` → Parent: `UWBP_MatchEndBase` (Faz 5 — Kaçış / Mahsur Sonuç Ekranı)
- `Txt_ResultTitle`, `Txt_ResultReason` (`UTextBlock`), `Btn_ReturnToMenu` (`UButton`)
- `BP_OnMatchEnded(bEscaped, Reason)` üzerinden `InitMatchResult(bEscaped, Reason)` çağrılır.

---

## 3. `BP_PrisonerController_K2` Event Bağlantıları

`PC_PrisonerController_K2` alt sınıfı içinde şu event'ler ilgili `WBP_*` widget'larını açar:
1. `BP_OnOpenContrabandChoiceUI(FoundItem)` → `OpenChoicePrompt(FoundItem)`
2. `BP_OnOpenDetectorMiniGame()` → `OpenDetectorMiniGame()`
3. `BP_OnOpenPirateHaggleUI(PirateBoatActor, BaseOffer)` → `OpenNightBoatTrade(PirateBoatActor, BaseOffer)`
4. `BP_OnOpenBlackMarketUI(MarketShipActor)` → `OpenBlackMarket(MarketShipActor)`
5. `BP_OnShowStatusMessage(Message)` → `ShowHUDToast(Message)`
6. `BP_OnMatchEnded(bEscaped, Reason)` → `OpenMatchEndScreen(bEscaped, Reason)`
