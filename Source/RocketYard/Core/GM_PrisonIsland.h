#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "Core/RocketYardTypes.h"
#include "GM_PrisonIsland.generated.h"

class ACH_Prisoner;
class ASolitaryCell;
class UDataTable;

UCLASS()
class ROCKETYARD_API AGM_PrisonIsland : public AGameModeBase
{
	GENERATED_BODY()

public:
	AGM_PrisonIsland();

	virtual void BeginPlay() override;
	virtual void PostLogin(APlayerController* NewPlayer) override;
	virtual void Tick(float DeltaSeconds) override;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Schedule")
	float DayDuration = 720.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Schedule")
	float EveningBridgeDuration = 60.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Schedule")
	float NightDuration = 420.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Schedule")
	float SuspicionInspectionThreshold = 50.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|DataTables")
	TObjectPtr<UDataTable> DailyQuotasTable;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|DataTables")
	TObjectPtr<UDataTable> NightBoatsTable;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Schedule")
	void AdvancePhase();

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Schedule")
	void StartNewDay();

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Scaling")
	void ApplyPlayerCountScaling();

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Economy")
	void InitializeDailyQuotas();

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Economy")
	void AddResourceToQuota(FName ResourceId, int32 Amount);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Economy")
	void AddDailyQuotaProgress(int32 Amount);

	/** How much of a delivered item today's quota still needs (0 for items it does not ask for) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Economy")
	int32 GetRemainingQuota(FName ItemId) const;

	/** Paid to every prisoner when the daily quota is complete at nightfall */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Economy")
	int32 QuotaRewardCash = 150;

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

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Schedule")
	void SelectNightBoat();

	/** F5-02 test: picks the night boat Nights times with the same weighted roll SelectNightBoat uses, changing nothing.
	 *  Returns the picked BoatIds (NAME_None = no boat that night). */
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

	/** The 4-digit inmate number printed on a player's chest card: picked once per player, unique in the session */
	int32 GetPrisonerNumber(const APlayerState* PlayerState);

private:
	/** Inmate number per PlayerState player id, kept across respawns */
	TMap<int32, int32> PrisonerNumbers;

	UPROPERTY(Transient)
	TObjectPtr<ASolitaryCell> SolitaryCell;

	/** Places the traders and mini-game spots that the map does not contain */
	void SetupIslandActivities();
	void SpawnWashedBarrel();
	void RefreshTraders(EDayPhase Phase);
	void EvaluateDailyQuota();
	void RunNightRollCall();
	void RecountQuota();
	void TellEveryone(const FString& Message, ENotifySeverity Severity = ENotifySeverity::Info) const;

	float GetDurationForPhase(EDayPhase Phase) const;

	/** F5-02: weighted pick of a DT_NightBoats row by SpawnWeight; false when the table has no row with weight > 0 */
	bool PickNightBoat(FName& OutBoatId, FText& OutBoatName);
	FRandomStream NightBoatRng;
	void ApplyPhaseState(EDayPhase NewPhase);
};
