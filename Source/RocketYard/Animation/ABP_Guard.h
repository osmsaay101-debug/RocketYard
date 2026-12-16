// Rocket Yard — guard animation graph (F3-02). Native class shown in the editor as "ABP_Guard".

#pragma once

#include "CoreMinimal.h"
#include "Animation/RYCharacterAnimInstance.h"
#include "ABP_Guard.generated.h"

UCLASS(Transient, NotBlueprintable)
class ROCKETYARD_API UABP_Guard : public URYCharacterAnimInstance
{
	GENERATED_BODY()

public:
	UABP_Guard();

	/** Seconds the shortened stand-up takes; AAI_GuardPatrol keeps the guard down for exactly this long. */
	static float GetStandUpSeconds();

protected:
	virtual void GatherInputs(FRYAnimInputs& Out) const override;
};
