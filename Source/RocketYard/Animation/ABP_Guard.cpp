#include "Animation/ABP_Guard.h"

#include "AI_And_Events/AI_GuardPatrol.h"
#include "AI_And_Events/XRaySearchMinigame.h"
#include "Animation/AnimSequence.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	#define RY_GUARD_CLIP(Name) []() -> UAnimSequence* { \
		static ConstructorHelpers::FObjectFinder<UAnimSequence> Finder(TEXT("/Game/Art/Characters/Avatar/Anim_Av_Guard_" Name ".Anim_Av_Guard_" Name)); \
		return Finder.Succeeded() ? Finder.Object : nullptr; }()

	FRYClip MakeGuardClip(UAnimSequence* Anim, float Start = 0.f, float End = -1.f, bool bLoop = false, float Rate = 1.f)
	{
		FRYClip Clip;
		Clip.Anim = Anim;
		Clip.StartTime = Start;
		Clip.EndTime = End;
		Clip.bLoop = bLoop;
		Clip.PlayRate = Rate;
		return Clip;
	}

	// StandUp is 11.4 s, most of it lying still: the guard pushes up from 5.6 s and is upright by 8.6 s
	constexpr float StandUpStart = 5.6f;
	constexpr float StandUpEnd = 8.6f;
	constexpr float StandUpRate = 1.25f;
}

float UABP_Guard::GetStandUpSeconds()
{
	return (StandUpEnd - StandUpStart) / StandUpRate;
}

UABP_Guard::UABP_Guard()
{
	static ConstructorHelpers::FObjectFinder<URYLocomotionBlendSet> LocomotionFinder(TEXT("/Game/Art/Characters/Animation/BS_Av_Guard_Locomotion.BS_Av_Guard_Locomotion"));
	if (LocomotionFinder.Succeeded())
	{
		Locomotion = LocomotionFinder.Object;
	}

	GroundedHandBones = { TEXT("LeftHand"), TEXT("RightHand") }; // the shared body: the arms stay out of a big belly
	Trip = MakeGuardClip(RY_GUARD_CLIP("Trip"));
	StandUp = MakeGuardClip(RY_GUARD_CLIP("StandUp"), StandUpStart, StandUpEnd, false, StandUpRate);

	// EGuardAct order without None: Watch, Point, Search, Inspect, Whistle, YellowCard, RedCard, Scan, Pass, Take
	Acts = {
		MakeGuardClip(RY_GUARD_CLIP("Watch"), 0.f, -1.f, true),
		MakeGuardClip(RY_GUARD_CLIP("Point"), 0.f, -1.f, true),
		MakeGuardClip(RY_GUARD_CLIP("Search"), 0.f, -1.f, true),
		MakeGuardClip(RY_GUARD_CLIP("Inspect"), 0.f, -1.f, true),
		MakeGuardClip(RY_GUARD_CLIP("Whistle")),
		MakeGuardClip(RY_GUARD_CLIP("Card")),
		MakeGuardClip(RY_GUARD_CLIP("Card")),
		MakeGuardClip(RY_GUARD_CLIP("Scan"), 0.f, -1.f, true),
		MakeGuardClip(RY_GUARD_CLIP("Pass")),
		MakeGuardClip(RY_GUARD_CLIP("Take")),
	};
}

void UABP_Guard::GatherInputs(FRYAnimInputs& Out) const
{
	const AAI_GuardPatrol* Guard = Cast<AAI_GuardPatrol>(TryGetPawnOwner());
	if (!Guard)
	{
		return;
	}
	Out.LocalVelocity = Guard->GetActorRotation().UnrotateVector(Guard->GetVelocity());
	const UCharacterMovementComponent* Move = Guard->GetCharacterMovement();
	Out.bInAir = Move && Move->IsFalling();
	Out.DownPhase = Guard->GetDownPhase();
	Out.ActIndex = static_cast<int32>(Guard->GetAct()) - 1;
	if (const AXRaySearch* Search = Guard->ShownSearch.Get(); Search && GetSkelMeshComponent())
	{
		FTransform Place;
		if (Search->GetDetectorPlace(Place)) // G-206
		{
			Out.bToolPlaced = Out.bToolOneHand = true;
			Out.ToolPlace = Place.GetRelativeTransform(GetSkelMeshComponent()->GetComponentTransform());
			Out.ToolInHand = AXRaySearch::DetectorInHand();
		}
	}
	Out.HeadYaw = Guard->GetHeadYaw(); // G-337
	Out.Mood = Guard->bIsAlerted ? ERYAvatarMood::Angry : ERYAvatarMood::Calm; // G-167
}
