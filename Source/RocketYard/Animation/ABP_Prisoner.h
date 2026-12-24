// Rocket Yard — prisoner animation graph (F3-01). Native class shown in the editor as "ABP_Prisoner".

#pragma once

#include "CoreMinimal.h"
#include "Animation/RYCharacterAnimInstance.h"
#include "ABP_Prisoner.generated.h"

UCLASS(Transient, NotBlueprintable)
class ROCKETYARD_API UABP_Prisoner : public URYCharacterAnimInstance
{
	GENERATED_BODY()

public:
	UABP_Prisoner();

protected:
	virtual void NativeInitializeAnimation() override;
	virtual void GatherInputs(FRYAnimInputs& Out) const override;
};
