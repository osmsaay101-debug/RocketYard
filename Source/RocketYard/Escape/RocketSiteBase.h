#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "Core/RocketYardTypes.h"
#include "RocketSiteBase.generated.h"

class APC_PrisonerController;
class APlayerState;

UCLASS(Blueprintable)
class ROCKETYARD_API ARocketSiteBase : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ARocketSiteBase();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Escape")
	ERocketStage CurrentStage = ERocketStage::Stage0_Empty;

	UPROPERTY(Replicated, EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Escape")
	int32 MaxSeatCapacity = 4;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Escape")
	TArray<TObjectPtr<APlayerState>> SeatedPrisoners;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Escape")
	bool bLaunchCountdownActive = false;

	UPROPERTY(Replicated, EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Escape")
	float LaunchCountdownRemaining = 30.f;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Escape")
	bool DeliverRocketPart(APC_PrisonerController* Player, FName PartId);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Escape")
	void UpgradeSeatCapacity(int32 NewCapacity);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Escape")
	bool BoardRocket(APC_PrisonerController* Player);

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
};
