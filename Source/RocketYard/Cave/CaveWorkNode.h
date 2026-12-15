#pragma once

#include "CoreMinimal.h"
#include "UI/WorkNode_K2.h"
#include "CaveWorkNode.generated.h"

class ACaveMinecart;
class ACaveNoiseManager;

UENUM(BlueprintType)
enum class ECaveVeinMode : uint8
{
	WeakSpotCrack		UMETA(DisplayName = "Catlak Vurusu (Normal Damar)"),
	PrecisionDiamond	UMETA(DisplayName = "Hassas Elmas Sokme (Derin Oda)")
};

UCLASS(Blueprintable)
class ROCKETYARD_API ACaveWorkNode : public AWorkNode_K2
{
	GENERATED_BODY()

public:
	ACaveWorkNode();

	virtual void BeginPlay() override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Cave")
	ECaveVeinMode VeinMode = ECaveVeinMode::WeakSpotCrack;

	UPROPERTY(EditInstanceOnly, BlueprintReadWrite, Category = "RocketYard|Cave")
	TObjectPtr<ACaveNoiseManager> LinkedNoiseManager;

	UPROPERTY(EditInstanceOnly, BlueprintReadWrite, Category = "RocketYard|Cave")
	TObjectPtr<ACaveMinecart> LinkedMinecart;

	/** Seconds before a depleted vein regenerates and can be mined again. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Cave")
	float RespawnCooldownSeconds = 18.f;

	/** Maximum interaction distance validated on the server. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Cave")
	float MaxMineDistance = 420.f;

	/** Minimum seconds required before a cave mining result is accepted by the server. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Cave")
	float MinMineDuration = 1.5f;

	double GetMineSessionStartTime() const { return MineSessionStartTime; }
	int32 GetActiveSessionId() const { return ActiveSessionId; }

	UPROPERTY(ReplicatedUsing = OnRep_VeinState, BlueprintReadOnly, Category = "RocketYard|Cave")
	bool bIsDepleted = false;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Cave")
	bool bIsBeingMined = false;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Cave")
	double CooldownEndServerTime = 0.0;

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Cave")
	bool IsActiveMiner(const AController* Controller) const;

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Cave")
	void FinishMiningSession(AController* Interactor, bool bDepleteNode);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Cave")
	void CancelMiningSession(AController* Interactor);

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

protected:
	UFUNCTION()
	void OnRep_VeinState();

private:
	void ApplyVeinVisuals();
	void HandleRespawnTimer();
	void RefreshStaleLock();
	double GetCurrentWorldTime() const;

	TWeakObjectPtr<AController> ActiveMiner;
	int32 ActiveSessionId = 0;
	double MineSessionStartTime = 0.0;
	FVector BaseMeshScale = FVector::OneVector;
	FTimerHandle RespawnTimerHandle;
};
