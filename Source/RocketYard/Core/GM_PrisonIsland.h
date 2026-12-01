#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "Core/RocketYardTypes.h"
#include "GM_PrisonIsland.generated.h"

UCLASS()
class ROCKETYARD_API AGM_PrisonIsland : public AGameModeBase
{
	GENERATED_BODY()

public:
	AGM_PrisonIsland();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Schedule")
	float DayDuration = 300.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Schedule")
	float EveningDuration = 120.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Schedule")
	float NightDuration = 180.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Schedule")
	float LateNightDuration = 120.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Schedule")
	float SuspicionInspectionThreshold = 50.f;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Schedule")
	void AdvancePhase();

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Schedule")
	void StartNewDay();

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Economy")
	void AddDailyQuotaProgress(int32 Amount);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Economy")
	void ContributeToSharedVault(int32 Amount);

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
