#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "Core/RocketYardTypes.h"
#include "GM_PrisonIsland.generated.h"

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
	float NightDuration = 480.f;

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

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Economy")
	void ContributeToSharedVault(int32 Amount);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Schedule")
	void SelectNightBoat();

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Security")
	void TriggerEveningInspection();

	UFUNCTION(BlueprintImplementableEvent, Category = "RocketYard|Events")
	void BP_OnPhaseStarted(EDayPhase NewPhase);

	UFUNCTION(BlueprintImplementableEvent, Category = "RocketYard|Events")
	void BP_OnEveningInspectionTriggered();

private:
	float GetDurationForPhase(EDayPhase Phase) const;
	void ApplyPhaseState(EDayPhase NewPhase);
};
