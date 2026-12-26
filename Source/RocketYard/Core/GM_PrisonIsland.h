#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "Core/RocketYardTypes.h"
#include "Core/RY_PersistTypes.h"
#include "GM_PrisonIsland.generated.h"

class ACH_Prisoner;
class ASolitaryCell;
class UDataTable;
class APS_Prisoner;
class URY_SaveGame;

UCLASS()
class ROCKETYARD_API AGM_PrisonIsland : public AGameModeBase
{
	GENERATED_BODY()

public:
	AGM_PrisonIsland();

	virtual void InitGame(const FString& MapName, const FString& Options, FString& ErrorMessage) override;
	virtual void BeginPlay() override;
	virtual void PostLogin(APlayerController* NewPlayer) override;
	virtual void Logout(AController* Exiting) override;
	virtual void Tick(float DeltaSeconds) override;

	/** G-172: InitGame reads the three of them from DT_Economy */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Schedule")
	float DayDuration = 2160.f;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Schedule")
	float EveningBridgeDuration = 60.f;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Schedule")
	float NightDuration = 840.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Schedule")
	float SuspicionInspectionThreshold = 50.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|DataTables")
	TObjectPtr<UDataTable> DailyQuotasTable;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|DataTables")
	TObjectPtr<UDataTable> NightBoatsTable;

	/** G-02: boats that come to the dorm pier every night (traders from DT_NightBoats and the black market) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|NightBoats", meta = (ClampMin = "1", ClampMax = "5"))
	int32 BoatsPerNight = 2;

	/** G-02: the black market's weight next to the DT_NightBoats SpawnWeights, on a night it is not forced */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|NightBoats", meta = (ClampMin = "0"))
	float BlackMarketSpawnWeight = 100.f;

	/** G-09: the casino ship's weight next to the DT_NightBoats SpawnWeights. It never comes with the black market (one boat
	 *  a night always buys goods) or the club (both need the same side of the pier). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|NightBoats", meta = (ClampMin = "0"))
	float CasinoSpawnWeight = 40.f;

	/** G-02: at most this many nights in a row pass without the black market; the next night it is one of the boats */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|NightBoats", meta = (ClampMin = "0"))
	int32 MaxNightsWithoutBlackMarket = 1;

	/** G-107: after this many nights without the casino ship it is one of the boats for sure, on the first night the black
	 *  market does not have to come (so one night later at the latest) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|NightBoats", meta = (ClampMin = "0"))
	int32 MaxNightsWithoutCasino = 2;

	/** F6-02: what a missed quota costs (row "Default", FQuotaPenaltyRow) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|DataTables")
	TObjectPtr<UDataTable> QuotaPenaltyTable;

	/** G-119: how the quota grows from day to day (row "Default", FQuotaDayScalingRow) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|DataTables")
	TObjectPtr<UDataTable> QuotaDayScalingTable;

	/** F6-01: a player coming back to the island gets what they had (called when their new pawn is possessed) */
	void RestorePrisoner(ACH_Prisoner* Prisoner);

	/** G-175, server: his body is leaving him (a broken connection too). What is open is settled while his stash can still take it. Returns the
	 *  seconds in the solitary cell that wait for him */
	float SettleBeforeLeaving(ACH_Prisoner* Prisoner);

	/** F6-01 test: records of players who left, by player key */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Test")
	TArray<FRYPrisonerRecord> GetOfflineRecords() const;

	/** F6-02: writes the island to the save slot now (done every morning) */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Save")
	bool SaveIslandNow();

	/** F6-02: true when this island was opened from the save */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Save")
	bool WasLoadedFromSave() const { return bLoadedFromSave; }

	/** F6-02: the island is lost: every player gets the end screen and the save is deleted */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Lose")
	void EndMatchLost(const FText& Reason);

	/** F6-02: the penalty values in use */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Quota")
	FQuotaPenaltyRow GetQuotaPenalty() const;

	/** G-119: the growth values in use */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Quota")
	FQuotaDayScalingRow GetQuotaDayScaling() const;

	/** F6-02 test: the missing amounts that today's targets carry from yesterday */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Test")
	TMap<FName, int32> GetCarriedDeficit() const { return CarriedDeficit; }

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Schedule")
	void AdvancePhase();

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Schedule")
	void StartNewDay();

	/** G-170: the preparation is over (UCOMP_PreGame::StartGame): the morning comes and the clock runs */
	void StartFirstDay();

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Scaling")
	void ApplyPlayerCountScaling();

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Economy")
	void InitializeDailyQuotas();

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Economy")
	void AddResourceToQuota(FName ResourceId, int32 Amount);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Economy")
	void AddDailyQuotaProgress(int32 Amount);

	/** How much of a delivered item today's quota still needs (0 for items it does not ask for).
	 *  G-80: 0 at night too, the day has been counted: what comes now waits for tomorrow's quota */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Economy")
	int32 GetRemainingQuota(FName ItemId) const;

	/** G-131, admin menu: everything that is asked for today counts as delivered. False at night, when it has been counted already */
	bool AdminCompleteQuota();

	/** G-80: the quota asks for this item at all, full or not */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Economy")
	bool IsQuotaItem(FName ItemId) const;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Economy")
	void ContributeToSharedVault(int32 Amount);

	/** Locks a prisoner into the solitary cell of the dorm */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Security")
	void SendToSolitary(ACH_Prisoner* Prisoner);

	/** Free spot in the dorm corridor where a fainted prisoner wakes up */
	FVector GetDormWakeLocation() const;

	/** The dorm buildings, where a prisoner is allowed to be at night */
	static bool IsInsideCellblock(const FVector& Location);

	/** The whole dorm island with its yard and pier */
	static bool IsOnDormIsland(const FVector& Location);

	/** G-127, server: a place in the yard on a night when it is free (AGS_IslandState::bYardFree) */
	static bool IsInFreeYard(const UWorld* World, const FVector& Location);

	/** G-106: the dorm pier and moored boats area (safe zone at night) */
	static bool IsOnDormPier(const FVector& Location);

	/** G-106: true when fishing is allowed here (near the fishing pier on the main map, or on non-island test maps) */
	static bool IsNearFishingPier(const UWorld* World, const FVector& Location);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Schedule")
	void SelectNightBoat();

	/** F5-02 / G-02 test: picks the night's boats Nights times with the same roll SelectNightBoat uses, carrying the
	 *  black-market count from night to night but changing nothing in the game. Returns BoatsPerNight BoatIds per
	 *  night, one night after the other. */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Test")
	TArray<FName> Debug_SimulateNightBoats(int32 Nights);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Security")
	void TriggerEveningInspection();

	/** Admin panel: stops the day/night clock until switched back on */
	UPROPERTY(BlueprintReadWrite, Category = "RocketYard|Admin")
	bool bPhaseTimerFrozen = false;

	UFUNCTION(BlueprintImplementableEvent, Category = "RocketYard|Events")
	void BP_OnPhaseStarted(EDayPhase NewPhase);

	UFUNCTION(BlueprintImplementableEvent, Category = "RocketYard|Events")
	void BP_OnEveningInspectionTriggered();

	/** The 4-digit inmate number printed on a player's chest card: picked once per player, kept on rejoin (F6-01) */
	int32 GetPrisonerNumber(const APlayerState* PlayerState);

	/** G-67: whoever is here first is this prisoner, also with an older save (0 = Koca, 1 = Zargana: rows Prisoner_1.. of DT_CharacterLooks) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Player")
	int32 FirstPlayerLook = 1;

	/** G-50: the player's body out of NumLooks: kept once given, else the one the fewest players here wear; the first one here is FirstPlayerLook */
	int32 GetPrisonerLook(const APlayerState* PlayerState, int32 NumLooks);

private:
	/** F6-01: players who left, by player key; given back when they join again (and written to the save) */
	UPROPERTY()
	TMap<FString, FRYPrisonerRecord> OfflineRecords;

	/** F6-02: the save read in InitGame, applied in BeginPlay */
	UPROPERTY()
	TObjectPtr<URY_SaveGame> PendingLoad;

	bool bLoadedFromSave = false;
	int32 NextJoinSlot = 0;
	float SolitaryCheckTimer = 0.f;

	/** F6-02: missing amounts from the last missed day, added to the next day's targets */
	TMap<FName, int32> CarriedDeficit;

	/** G-119: what today's quota is multiplied by for the team's tools. Taken in the morning, so an upgrade counts from the next day */
	float QuotaToolMultiplier = 1.f;
	float MeasureToolQuota() const;

	void AttachRecord(APS_Prisoner* PS);

	/** G-175: he is back before the server has given up his broken connection: that one ends now, and Out is what he had there */
	bool TakeOverBrokenConnection(APS_Prisoner* PS, FRYPrisonerRecord& Out);

	/** G-175: for so long a free prisoner who lost his connection keeps the game from being lost with everybody else in the cell (s) */
	static constexpr double RejoinGrace = 120.0;
	int32 PickFreePrisonerNumber() const;
	void ApplyLoadedSave();
	void ApplyEnergyCut();
	void CheckAllInSolitary();

	UPROPERTY(Transient)
	TObjectPtr<ASolitaryCell> SolitaryCell;

	/** Places the traders and mini-game spots that the map does not contain */
	void SetupIslandActivities();
	void SpawnWashedBarrel();
	void RefreshTraders(EDayPhase Phase);
	/** G-28: gives tonight's boats the two sides of the dorm pier */
	void AssignBerths();
	void EvaluateDailyQuota();
	void RunNightRollCall();
	void RecountQuota();
	void TellEveryone(const FString& Message, ENotifySeverity Severity = ENotifySeverity::Info) const;

	float GetDurationForPhase(EDayPhase Phase) const;

	/** G-02: the night's boats: BoatsPerNight different ones, weighted (DT_NightBoats SpawnWeight, the black market
	 *  BlackMarketSpawnWeight); the black market for sure after MaxNightsWithoutBlackMarket nights without it, the casino
	 *  ship after MaxNightsWithoutCasino.
	 *  Traders come first, the black market last. */
	void PickNightBoats(int32 NightsSinceBlackMarket, int32 NightsSinceCasino, TArray<FName>& OutIds, TArray<FText>& OutNames);
	FRandomStream NightBoatRng;
	void ApplyPhaseState(EDayPhase NewPhase);
};
