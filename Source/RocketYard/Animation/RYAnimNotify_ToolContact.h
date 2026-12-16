// Rocket Yard - F3-10: the moment a swung tool touches what it hits. Placed in Anim_Prisoner_V3_ToolSwing
// (Tools/UE5/add_tool_contact_notify.py). The server times the hit from this notify, so the hit sound, effect
// and damage come when the body animation lands the blow on every machine.
#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimNotifies/AnimNotify.h"
#include "RYAnimNotify_ToolContact.generated.h"

UCLASS(meta = (DisplayName = "RY Tool Contact"))
class ROCKETYARD_API URYAnimNotify_ToolContact : public UAnimNotify
{
	GENERATED_BODY()

public:
	virtual void Notify(USkeletalMeshComponent* MeshComp, UAnimSequenceBase* Animation, const FAnimNotifyEventReference& EventReference) override;
	virtual FString GetNotifyName_Implementation() const override { return TEXT("ToolContact"); }

	/** Seconds into Anim at which its tool-contact notify fires, or Fallback if it has none. */
	static float FindContactTime(const UAnimSequenceBase* Anim, float Fallback);
};
