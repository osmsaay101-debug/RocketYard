#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "PC_MainMenuController_K2.generated.h"

class UWBP_MainMenuBase;

UCLASS(Blueprintable)
class ROCKETYARD_API APC_MainMenuController_K2 : public APlayerController
{
	GENERATED_BODY()

public:
	UPROPERTY(EditDefaultsOnly, BlueprintReadWrite, Category = "RocketYard|UI")
	TSubclassOf<UWBP_MainMenuBase> MainMenuClass;

protected:
	virtual void BeginPlay() override;

	UPROPERTY(Transient)
	TObjectPtr<UWBP_MainMenuBase> ActiveMainMenu;
};
