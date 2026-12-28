#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameStateBase.h"
#include "Core/RY_PersistTypes.h"
#include "Core/RocketYardTypes.h"
#include "GS_IslandState.generated.h"

class UCOMP_PreGame;

DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FOnIslandPhaseChanged, EDayPhase, NewPhase);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FOnDailyQuotaUpdated, int32, CurrentQuota, int32, TargetQuota);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FOnDailyQuotasUpdated, const TArray<FResourceQuotaEntry>&, Quotas);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FOnNightBoatChanged, FName, BoatId, const FText&, BoatDisplayName);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FOnSharedVaultUpdated, int32, NewVaultCoins);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FOnRocketProgressUpdated, int32, PartsBuilt, float, NewPercent);

UCLASS()
class ROCKETYARD_API AGS_IslandState : public AGameStateBase
{
	GENERATED_BODY()

public:
	AGS_IslandState();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|State")
	int32 CurrentDay = 1;

	UPROPERTY(ReplicatedUsing = OnRep_CurrentPhase, BlueprintReadOnly, Category = "RocketYard|State")
	EDayPhase CurrentPhase = EDayPhase::Day;

	/** F6-04: Replicated server timestamp when the current phase ends (replaces per-tick PhaseTimeRemaining replication). */
	UPROPERTY(ReplicatedUsing = OnRep_PhaseTimer, BlueprintReadOnly, Category = "RocketYard|State")
	double PhaseEndServerTime = 0.0;

	UPROPERTY(ReplicatedUsing = OnRep_PhaseTimer, BlueprintReadOnly, Category = "RocketYard|State")
	bool bPhaseTimerFrozen = false;

	/** G-170: the preparation before the first day, in which the players say that they are ready */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|State")
	TObjectPtr<UCOMP_PreGame> PreGame;

	/** G-170: the first day has not begun: the clock, the guard ship, the bridge and the quota wait */
	UFUNCTION(BlueprintPure, Category = "RocketYard|State")
	bool IsPreGame() const;

	UPROPERTY(ReplicatedUsing = OnRep_PhaseTimer, BlueprintReadOnly, Category = "RocketYard|State")
	float FrozenPhaseRemaining = 2160.f;

	/** F6-04: Client-side OnRep counter for verifying phase timer is not replicated per tick. */
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|State")
	int32 PhaseTimerRepCount = 0;

	UFUNCTION(BlueprintPure, Category = "RocketYard|State")
	float GetPhaseTimeRemaining() const;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|State")
	void SetPhaseTimeRemaining(float NewRemainingSeconds);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|State")
	void SetPhaseTimerFrozen(bool bFreeze);

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|State")
	float DayDuration = 2160.f;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|State")
	float EveningBridgeDuration = 60.f;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|State")
	float NightDuration = 840.f;

	UPROPERTY(ReplicatedUsing = OnRep_DailyQuota, BlueprintReadOnly, Category = "RocketYard|State")
	int32 DailyQuotaCurrent = 0;

	UPROPERTY(ReplicatedUsing = OnRep_DailyQuota, BlueprintReadOnly, Category = "RocketYard|State")
	int32 DailyQuotaTarget = 100;

	UPROPERTY(ReplicatedUsing = OnRep_DailyQuotas, BlueprintReadOnly, Category = "RocketYard|State")
	TArray<FResourceQuotaEntry> DailyQuotas;

	UPROPERTY(ReplicatedUsing = OnRep_ActiveNightBoat, BlueprintReadOnly, Category = "RocketYard|State")
	FName ActiveNightBoatId = NAME_None;

	UPROPERTY(ReplicatedUsing = OnRep_ActiveNightBoat, BlueprintReadOnly, Category = "RocketYard|State")
	FText ActiveNightBoatName;

	/** G-02: every boat at the pier tonight (traders' BoatIds and BlackMarketBoatId), picked when the night starts and
	 *  emptied in the morning. ActiveNightBoatId keeps the first trader; ActiveNightBoatName names them all. */
	UPROPERTY(ReplicatedUsing = OnRep_ActiveNightBoat, BlueprintReadOnly, Category = "RocketYard|State")
	TArray<FName> ActiveNightBoatIds;

	/** G-02: nights in a row the black market has not come (saved; it comes for sure once this reaches the game
	 *  mode's MaxNightsWithoutBlackMarket). A new game starts at 1, so the first night has it. */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|State")
	int32 NightsSinceBlackMarket = 1;

	/** G-107: nights in a row the casino ship has not come (server only, saved). A new game starts high, so it comes on the
	 *  second night: the first one belongs to the black market. */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|State")
	int32 NightsSinceCasino = 1000;

	/** G-02: the black market's id in ActiveNightBoatIds */
	static FName BlackMarketBoatId() { return FName(TEXT("BlackMarket")); }

	/** G-09: the casino ship's id in ActiveNightBoatIds */
	static FName CasinoBoatId() { return FName(TEXT("Casino")); }

	UFUNCTION(BlueprintPure, Category = "RocketYard|State")
	bool IsBoatTonight(FName BoatId) const { return !BoatId.IsNone() && ActiveNightBoatIds.Contains(BoatId); }

	UPROPERTY(ReplicatedUsing = OnRep_SharedVaultCoins, BlueprintReadOnly, Category = "RocketYard|State")
	int32 SharedVaultCoins = 0;

	/** G-53: parts fitted to the rocket, 0..12 (ARocketSiteBase keeps it) */
	UPROPERTY(ReplicatedUsing = OnRep_RocketProgress, BlueprintReadOnly, Category = "RocketYard|State")
	int32 RocketPartsBuilt = 0;

	UPROPERTY(ReplicatedUsing = OnRep_RocketProgress, BlueprintReadOnly, Category = "RocketYard|State")
	float RocketProgressPercent = 0.f;

	/** G-172: the most prisoners that were here at once since the island began (saved). The rocket's prices and the quota go by it, so
	 *  a team can not buy cheaply alone and then call its friends */
	UPROPERTY(ReplicatedUsing = OnRep_PeakPlayers, BlueprintReadOnly, Category = "RocketYard|State")
	int32 PeakPlayers = 1;

	/** Server: it only goes up; true when it did */
	bool RaisePeakPlayers(int32 Players);

	/** G-217: rocket parts that are paid for and come with the helicopter in the night of their day */
	UPROPERTY(ReplicatedUsing = OnRep_RocketProgress, BlueprintReadOnly, Category = "RocketYard|State")
	TArray<FRocketOrder> RocketPartsOrdered;

	/** Server: what the smuggler sold; it comes in the night after this one */
	void OrderRocketPart(FName PartId);

	/** G-239: rocket parts the team has ordered this night. Every machine */
	int32 CountPartsOrderedTonight() const;

	/** F5-04: rocket parts that were delivered and are not on the rocket yet. They belong to the rocket, not to a prisoner,
	 *  so no search or quota bin can take them. */
	UPROPERTY(ReplicatedUsing = OnRep_RocketProgress, BlueprintReadOnly, Category = "RocketYard|State")
	TArray<FName> RocketPartsOwned;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|State")
	bool bBlackMarketShipDocked = false;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|State")
	bool bPirateBoatPresent = false;

	/** G-127: enough has been delivered for today */
	bool IsQuotaComplete() const { return DailyQuotaCurrent >= DailyQuotaTarget; }

	/** G-127, server only: the quota was complete when night fell. Tonight only the bridge is shut: the dorm stays open and nobody
	 *  keeps watch in its yard. False by day */
	bool bYardFree = false;

	/** F6-02: days in a row the quota was missed (0 after a completed day) */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Quota")
	int32 QuotaFailStreak = 0;

	/** F6-02: what the night boats pay tonight (below 1 while the quota reward is cut) */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Quota")
	float NightBoatPayMultiplier = 1.f;

	/** F6-02: the island has been lost; the end screen is up */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|State")
	bool bMatchLost = false;

	UPROPERTY(BlueprintAssignable, Category = "RocketYard|Events")
	FOnIslandPhaseChanged OnPhaseChanged;

	UPROPERTY(BlueprintAssignable, Category = "RocketYard|Events")
	FOnDailyQuotaUpdated OnQuotaUpdated;

	UPROPERTY(BlueprintAssignable, Category = "RocketYard|Events")
	FOnDailyQuotasUpdated OnDailyQuotasUpdated;

	UPROPERTY(BlueprintAssignable, Category = "RocketYard|Events")
	FOnNightBoatChanged OnNightBoatChanged;

	UPROPERTY(BlueprintAssignable, Category = "RocketYard|Events")
	FOnSharedVaultUpdated OnVaultUpdated;

	UPROPERTY(BlueprintAssignable, Category = "RocketYard|Events")
	FOnRocketProgressUpdated OnRocketProgressUpdated;

protected:
	UFUNCTION()
	void OnRep_CurrentPhase();

	UFUNCTION()
	void OnRep_PhaseTimer();

	UFUNCTION()
	void OnRep_DailyQuota();

	UFUNCTION()
	void OnRep_DailyQuotas();

	UFUNCTION()
	void OnRep_ActiveNightBoat();

	UFUNCTION()
	void OnRep_SharedVaultCoins();

	UFUNCTION()
	void OnRep_RocketProgress();

	UFUNCTION()
	void OnRep_PeakPlayers();
};
