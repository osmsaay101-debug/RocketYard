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

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Cave")
	ECaveVeinMode VeinMode = ECaveVeinMode::WeakSpotCrack;

	UPROPERTY(EditInstanceOnly, BlueprintReadWrite, Category = "RocketYard|Cave")
	TObjectPtr<ACaveNoiseManager> LinkedNoiseManager;

	UPROPERTY(EditInstanceOnly, BlueprintReadWrite, Category = "RocketYard|Cave")
	TObjectPtr<ACaveMinecart> LinkedMinecart;

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
};
