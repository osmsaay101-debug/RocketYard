#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "Core/RocketYardTypes.h"
#include "WorkNodeBase.generated.h"

class APC_PrisonerController;

UCLASS(Blueprintable)
class ROCKETYARD_API AWorkNodeBase : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	AWorkNodeBase();

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|WorkNode")
	EWorkJobType JobType = EWorkJobType::Fishing;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|WorkNode")
	FInventoryItemData NormalDrop;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|WorkNode")
	TArray<FInventoryItemData> ContrabandDrops;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|WorkNode")
	float BaseContrabandChance = 0.2f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|WorkNode")
	float CoopBonusChance = 0.2f;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|WorkNode")
	void CompleteWorkMiniGame(APC_PrisonerController* Worker, bool bIsCoopAssisted);

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

	UFUNCTION(BlueprintImplementableEvent, Category = "RocketYard|WorkNode")
	void BP_StartWorkMiniGame(APC_PrisonerController* Worker);
};
