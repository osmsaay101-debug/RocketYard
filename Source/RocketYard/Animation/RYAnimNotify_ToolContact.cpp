#include "Animation/RYAnimNotify_ToolContact.h"
#include "Animation/AnimSequenceBase.h"
#include "Components/SkeletalMeshComponent.h"
#include "Player/CH_Prisoner.h"

void URYAnimNotify_ToolContact::Notify(USkeletalMeshComponent* MeshComp, UAnimSequenceBase* Animation, const FAnimNotifyEventReference& EventReference)
{
	Super::Notify(MeshComp, Animation, EventReference);
	if (ACH_Prisoner* Prisoner = MeshComp ? Cast<ACH_Prisoner>(MeshComp->GetOwner()) : nullptr)
	{
		if (UCOMP_PrisonerTools* Tools = Prisoner->GetToolsComponent())
		{
			Tools->OnToolContactNotify();
		}
	}
}

float URYAnimNotify_ToolContact::FindContactTime(const UAnimSequenceBase* Anim, float Fallback)
{
	if (Anim)
	{
		for (const FAnimNotifyEvent& Event : Anim->Notifies)
		{
			if (Event.Notify && Event.Notify->IsA<URYAnimNotify_ToolContact>())
			{
				return Event.GetTriggerTime();
			}
		}
	}
	return Fallback;
}
