#pragma once

#include "CoreMinimal.h"
#include "EnhancedPlayerInput.h"
#include "RYPlayerInput.generated.h"

/** G-246: turns the key the player pressed into the one the game means by it (RYKeys), before any binding sees it. Set in DefaultInput.ini */
UCLASS(config = Input, transient)
class ROCKETYARD_API URYPlayerInput : public UEnhancedPlayerInput
{
	GENERATED_BODY()

public:
	virtual bool InputKey(const FInputKeyEventArgs& Params) override;
};
