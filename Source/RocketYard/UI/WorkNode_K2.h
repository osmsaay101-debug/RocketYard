#pragma once

#include "CoreMinimal.h"
#include "WorkStations/WorkNodeBase.h"
#include "WorkNode_K2.generated.h"

class UStaticMeshComponent;

UCLASS(Blueprintable)
class ROCKETYARD_API AWorkNode_K2 : public AWorkNodeBase
{
	GENERATED_BODY()

public:
	AWorkNode_K2();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|WorkNode")
	TObjectPtr<UStaticMeshComponent> StationMesh;

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
};
