#pragma once

#include "CoreMinimal.h"
#include "UObject/Interface.h"
#include "InteractableInterface.generated.h"

UINTERFACE(MinimalAPI, Blueprintable)
class UInteractableInterface : public UInterface
{
	GENERATED_BODY()
};

class ROCKETYARD_API IInteractableInterface
{
	GENERATED_BODY()

public:
	UFUNCTION(BlueprintNativeEvent, BlueprintCallable, Category = "RocketYard|Interaction")
	void Interact(AController* Interactor);

	UFUNCTION(BlueprintNativeEvent, BlueprintCallable, Category = "RocketYard|Interaction")
	FText GetInteractPrompt() const;
};
