#include "Animation/ABP_Prisoner.h"

#include "Animation/AnimSequence.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Player/CH_Prisoner.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	// Constructor-time asset lookup (one static finder per clip)
	#define RY_PRISONER_CLIP(Name) []() -> UAnimSequence* { \
		static ConstructorHelpers::FObjectFinder<UAnimSequence> Finder(TEXT("/Game/Art/Characters/Rigged/" Name "." Name)); \
		return Finder.Succeeded() ? Finder.Object : nullptr; }()

	FRYClip MakeClip(UAnimSequence* Anim, float Start = 0.f, float End = -1.f, bool bLoop = false, bool bPingPong = false, float Rate = 1.f)
	{
		FRYClip Clip;
		Clip.Anim = Anim;
		Clip.StartTime = Start;
		Clip.EndTime = End;
		Clip.bLoop = bLoop;
		Clip.bPingPong = bPingPong;
		Clip.PlayRate = Rate;
		return Clip;
	}
}

UABP_Prisoner::UABP_Prisoner()
{
	static ConstructorHelpers::FObjectFinder<URYLocomotionBlendSet> LocomotionFinder(TEXT("/Game/Art/Characters/Animation/BS_Prisoner_Locomotion.BS_Prisoner_Locomotion"));
	if (LocomotionFinder.Succeeded())
	{
		Locomotion = LocomotionFinder.Object;
	}

	UAnimSequence* Jump = RY_PRISONER_CLIP("Anim_Prisoner_V3_Jump");
	UAnimSequence* GetUp = RY_PRISONER_CLIP("Anim_Prisoner_V3_Tased_GetUp");

	// The jump clip tucks the legs in place: its first 0.3 s is the take-off, the tucked top is held while airborne
	JumpStart = MakeClip(Jump, 0.f, 0.30f);
	InAir = MakeClip(Jump, 0.42f, 0.62f, true, true, 0.6f);
	// Landing absorbs into the crouch at the end of the get-up and rises out of it
	Land = MakeClip(GetUp, 1.0f, -1.f, false, false, 1.1f);

	KnockFall = MakeClip(RY_PRISONER_CLIP("Anim_Prisoner_V3_Tased_Fall"));
	KnockLying = MakeClip(RY_PRISONER_CLIP("Anim_Prisoner_V3_Tased_Loop"), 0.f, -1.f, true);
	KnockGetUp = MakeClip(GetUp);
	HandsUp = MakeClip(RY_PRISONER_CLIP("Anim_Prisoner_V3_HandsUp"), 0.f, -1.f, true);

	OverlayAnims[static_cast<int32>(ERYAnimOverlay::ToolHold)] = RY_PRISONER_CLIP("Anim_Prisoner_V3_Idle_Hold");
	OverlayAnims[static_cast<int32>(ERYAnimOverlay::Flashlight)] = RY_PRISONER_CLIP("Anim_Prisoner_V3_Idle_Flash");
	OverlayAnims[static_cast<int32>(ERYAnimOverlay::Carry)] = RY_PRISONER_CLIP("Anim_Prisoner_V3_Carry");
}

void UABP_Prisoner::GatherInputs(FRYAnimInputs& Out) const
{
	const ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(TryGetPawnOwner());
	if (!Prisoner)
	{
		return;
	}

	Out.LocalVelocity = Prisoner->GetActorRotation().UnrotateVector(Prisoner->GetVelocity());
	const UCharacterMovementComponent* Move = Prisoner->GetCharacterMovement();
	Out.bInAir = Move && Move->IsFalling();
	Out.bKnockedDown = Prisoner->IsTased();
	Out.bGettingUp = Prisoner->IsGettingUp();
	Out.bHandsUp = Prisoner->IsHandsUp();
	Out.AimPitch = FRotator::NormalizeAxis(Prisoner->GetBaseAimRotation().Pitch);

	const int32 Slot = Prisoner->GetEquippedToolSlot();
	if (Prisoner->GetCarriedActor())
	{
		Out.Overlay = ERYAnimOverlay::Carry;
	}
	else if (Slot == 4)
	{
		Out.Overlay = ERYAnimOverlay::Flashlight;
	}
	else if (Slot > 0 && !Prisoner->GetHeldFloppingFish())
	{
		Out.Overlay = ERYAnimOverlay::ToolHold;
	}
}
