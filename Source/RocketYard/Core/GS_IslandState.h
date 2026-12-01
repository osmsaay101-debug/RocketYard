#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameStateBase.h"
#include "Core/RocketYardTypes.h"
#include "GS_IslandState.generated.h"

DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FOnIslandPhaseChanged, EDayPhase, NewPhase);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FOnDailyQuotaUpdated, int32, CurrentQuota, int32, TargetQuota);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FOnSharedVaultUpdated, int32, NewVaultCoins);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FOnRocketProgressUpdated, ERocketStage, NewStage, float, NewPercent);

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

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|State")
	float PhaseTimeRemaining = 300.f;

	UPROPERTY(ReplicatedUsing = OnRep_DailyQuota, BlueprintReadOnly, Category = "RocketYard|State")
	int32 DailyQuotaCurrent = 0;

	UPROPERTY(ReplicatedUsing = OnRep_DailyQuota, BlueprintReadOnly, Category = "RocketYard|State")
	int32 DailyQuotaTarget = 30;

	UPROPERTY(ReplicatedUsing = OnRep_SharedVaultCoins, BlueprintReadOnly, Category = "RocketYard|State")
	int32 SharedVaultCoins = 0;

	UPROPERTY(ReplicatedUsing = OnRep_RocketProgress, BlueprintReadOnly, Category = "RocketYard|State")
	ERocketStage RocketStage = ERocketStage::Stage0_Empty;

	UPROPERTY(ReplicatedUsing = OnRep_RocketProgress, BlueprintReadOnly, Category = "RocketYard|State")
	float RocketProgressPercent = 0.f;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|State")
	bool bBlackMarketShipDocked = false;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|State")
	bool bPirateBoatPresent = false;

	UPROPERTY(BlueprintAssignable, Category = "RocketYard|Events")
	FOnIslandPhaseChanged OnPhaseChanged;

	UPROPERTY(BlueprintAssignable, Category = "RocketYard|Events")
	FOnDailyQuotaUpdated OnQuotaUpdated;

	UPROPERTY(BlueprintAssignable, Category = "RocketYard|Events")
	FOnSharedVaultUpdated OnVaultUpdated;

	UPROPERTY(BlueprintAssignable, Category = "RocketYard|Events")
	FOnRocketProgressUpdated OnRocketProgressUpdated;

protected:
	UFUNCTION()
	void OnRep_CurrentPhase();

	UFUNCTION()
	void OnRep_DailyQuota();

	UFUNCTION()
	void OnRep_SharedVaultCoins();

	UFUNCTION()
	void OnRep_RocketProgress();
};
