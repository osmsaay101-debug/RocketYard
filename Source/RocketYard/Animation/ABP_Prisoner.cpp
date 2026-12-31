#include "Animation/ABP_Prisoner.h"
#include "Activities/Instrument.h"

#include "Activities/ClubStage.h"
#include "Activities/DormCanteen.h"
#include "Activities/GymStation.h"
#include "Activities/SeatedGameTable.h"
#include "Activities/SlotMachine.h"
#include "Props/GymWeight.h"
#include "Animation/AnimSequence.h"
#include "Animation/SeatGrips.h"
#include "WorkStations/RollingLog.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerCarry.h"
#include "Player/COMP_ChainSaw.h"
#include "Player/COMP_PrisonerTools.h"
#include "Player/COMP_Smoking.h"
#include "Player/COMP_SoilVacuum.h"
#include "Sports/HoopFlight.h"
#include "UObject/ConstructorHelpers.h"
#include "WorkStations/BrakeCart.h"
#include "Components/SkeletalMeshComponent.h"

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
	// G-58: his arms are longer than the ones the clips were made on; getting up and falling would push the hands into the floor
	GroundedHandBones = { TEXT("LeftHand"), TEXT("RightHand") };

	static ConstructorHelpers::FObjectFinder<URYLocomotionBlendSet> LocomotionFinder(TEXT("/Game/Art/Characters/Animation/BS_Prisoner_Locomotion.BS_Prisoner_Locomotion"));
	if (LocomotionFinder.Succeeded())
	{
		Locomotion = LocomotionFinder.Object;
	}

	UAnimSequence* Jump = RY_PRISONER_CLIP("Anim_Prisoner_V3_Jump");
	UAnimSequence* GetUp = RY_PRISONER_CLIP("Anim_Prisoner_V3_Tased_GetUp");

	// The jump clip tucks the legs in place: its first 0.3 s is the take-off
	JumpStart = MakeClip(Jump, 0.f, 0.30f);
	// F3-04 clips: arms up and legs paddling while falling, an absorbing squat on landing
	InAir = MakeClip(RY_PRISONER_CLIP("Anim_Prisoner_V3_FallLoop"), 0.f, -1.f, true);
	Land = MakeClip(RY_PRISONER_CLIP("Anim_Prisoner_V3_Land"));
	// F3-09
	CrouchIdle = RY_PRISONER_CLIP("Anim_Prisoner_V3_Crouch_Idle");
	CrouchWalk = RY_PRISONER_CLIP("Anim_Prisoner_V3_Crouch_Walk");

	KnockFall = MakeClip(RY_PRISONER_CLIP("Anim_Prisoner_V3_Tased_Fall"));
	KnockLying = MakeClip(RY_PRISONER_CLIP("Anim_Prisoner_V3_Tased_Loop"), 0.f, -1.f, true);
	KnockGetUp = MakeClip(GetUp);
	HandsUp = MakeClip(RY_PRISONER_CLIP("Anim_Prisoner_V3_HandsUp"), 0.f, -1.f, true);
	Swim = MakeClip(RY_PRISONER_CLIP("Anim_Prisoner_V3_Swim"), 0.f, -1.f, true);
	// F5-05
	SitRocket = MakeClip(RY_PRISONER_CLIP("Anim_Prisoner_V3_Sit_Rocket"), 0.f, -1.f, true);
	SitBoat = MakeClip(RY_PRISONER_CLIP("Anim_Prisoner_V3_Sit_Boat"), 0.f, -1.f, true);
	SitStool = MakeClip(RY_PRISONER_CLIP("Anim_Prisoner_V3_Sit_ArmWrestle"), 0.f, -1.f, true);
	SitToilet = MakeClip(RY_PRISONER_CLIP("Anim_Prisoner_V3_Sit_Toilet"), 0.f, -1.f, true); // G-47
	LieBed = MakeClip(RY_PRISONER_CLIP("Anim_Prisoner_V3_Lie_Bed"), 0.f, -1.f, true);
	SitCards = MakeClip(RY_PRISONER_CLIP("Anim_Prisoner_V3_Sit_Cards"), 0.f, -1.f, true); // G-08
	SitSofa = MakeClip(RY_PRISONER_CLIP("Anim_Prisoner_V3_Sit_Sofa"), 0.f, -1.f, true); // G-100
	SitBar = MakeClip(RY_PRISONER_CLIP("Anim_Prisoner_V3_Sit_Bar"), 0.f, -1.f, true);
	SitDrive = MakeClip(RY_PRISONER_CLIP("Anim_Prisoner_V3_Sit_Drive"), 0.f, -1.f, true); // G-102
	SitRideFront = MakeClip(RY_PRISONER_CLIP("Anim_Prisoner_V3_Sit_RideFront"), 0.f, -1.f, true);
	SitRideBack = MakeClip(RY_PRISONER_CLIP("Anim_Prisoner_V3_Sit_RideBack"), 0.f, -1.f, true);
	SitOkey = MakeClip(RY_PRISONER_CLIP("Anim_Prisoner_V3_Sit_Okey"), 0.f, -1.f, true); // G-109
	GymPullUp = MakeClip(RY_PRISONER_CLIP("Anim_Prisoner_V3_Gym_PullUp")); // G-124
	GymDips = MakeClip(RY_PRISONER_CLIP("Anim_Prisoner_V3_Gym_Dips"));
	GymBench = MakeClip(RY_PRISONER_CLIP("Anim_Prisoner_V3_Gym_Bench"));

	// G-73
	PushWalk = RY_PRISONER_CLIP("Anim_Prisoner_V3_Push_Walk");
	PushBrace = MakeClip(RY_PRISONER_CLIP("Anim_Prisoner_V3_Push_Brace"), 0.f, -1.f, true);
	PushHandBones = { TEXT("LeftHand"), TEXT("RightHand") };

	OverlayAnims[static_cast<int32>(ERYAnimOverlay::ToolHold)] = RY_PRISONER_CLIP("Anim_Prisoner_V3_Idle_Hold");
	OverlayAnims[static_cast<int32>(ERYAnimOverlay::Flashlight)] = RY_PRISONER_CLIP("Anim_Prisoner_V3_Idle_Flash");
	OverlayAnims[static_cast<int32>(ERYAnimOverlay::Carry)] = RY_PRISONER_CLIP("Anim_Prisoner_V3_Carry");
	OverlayAnims[static_cast<int32>(ERYAnimOverlay::VacuumHold)] = RY_PRISONER_CLIP("Anim_Prisoner_V3_Vacuum_Hold");
	OverlayAnims[static_cast<int32>(ERYAnimOverlay::VacuumSuck)] = RY_PRISONER_CLIP("Anim_Prisoner_V3_Vacuum_Suck");
	OverlayAnims[static_cast<int32>(ERYAnimOverlay::SawHold)] = RY_PRISONER_CLIP("Anim_Prisoner_V3_Saw_Hold");
	OverlayAnims[static_cast<int32>(ERYAnimOverlay::SawCut)] = RY_PRISONER_CLIP("Anim_Prisoner_V3_Saw_Cut");
	OverlayAnims[static_cast<int32>(ERYAnimOverlay::DrinkHold)] = RY_PRISONER_CLIP("Anim_Prisoner_V3_Drink_Hold");
	OverlayAnims[static_cast<int32>(ERYAnimOverlay::SmokeHold)] = RY_PRISONER_CLIP("Anim_Prisoner_V3_Smoke_Hold");
	OverlayAnims[static_cast<int32>(ERYAnimOverlay::SmokeDraw)] = RY_PRISONER_CLIP("Anim_Prisoner_V3_Smoke_Draw");
	OverlayAnims[static_cast<int32>(ERYAnimOverlay::SmokeArm)] = RY_PRISONER_CLIP("Anim_Prisoner_V3_Sit_Okey");
	OverlayAnims[static_cast<int32>(ERYAnimOverlay::SmokeTable)] = RY_PRISONER_CLIP("Anim_Prisoner_V3_Smoke_Hold"); // G-142
	OverlayAnims[static_cast<int32>(ERYAnimOverlay::WeightHold)] = RY_PRISONER_CLIP("Anim_Prisoner_V3_Gym_DumbbellHold");
}

void UABP_Prisoner::NativeInitializeAnimation()
{
	// G-126: where the lips are depends on the body
	const ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(TryGetPawnOwner());
	if (const UCOMP_Smoking* Smoking = Prisoner ? Prisoner->GetSmokingComponent() : nullptr)
	{
		if (UAnimSequence* Draw = Smoking->DrawClipOf(GetSkelMeshComponent()->GetSkeletalMeshAsset()))
		{
			OverlayAnims[static_cast<int32>(ERYAnimOverlay::SmokeDraw)] = Draw;
		}
	}
	Super::NativeInitializeAnimation();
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
	Out.bSwimming = Move && Move->IsSwimming();
	Out.bCrouched = Prisoner->bIsCrouched;
	Out.bKnockedDown = Prisoner->IsTased();
	Out.bGettingUp = Prisoner->IsGettingUp();
	Out.bHandsUp = Prisoner->IsHandsUp();
	Out.SeatPose = static_cast<uint8>(Prisoner->GetSeatPose());
	if (const AGymStation* Gym = AGymStation::SatOn(Prisoner))
	{
		Out.SeatScrub = Gym->Phase(); // G-124
	}
	Out.AimPitch = FRotator::NormalizeAxis(Prisoner->GetBaseAimRotation().Pitch);
	if (const ARollingLog* Log = ARollingLog::RiddenBy(Prisoner)) // G-361
	{
		Out.SeatPose = static_cast<uint8>(ERYSeatPose::Stand); // the ordinary walk, as fast as the log turns
		Out.LocalVelocity = FVector(Log->GetFeetSpeed(), 0.0, 0.0);
		Out.bInAir = false;
		Out.bArmsOut = true;
		FVector Upper[2], Fore[2];
		Log->GetArms(Prisoner, Upper, Fore);
		const FTransform& Body = GetSkelMeshComponent()->GetComponentTransform();
		for (int32 H = 0; H < 2; ++H)
		{
			Out.ArmWay[H] = Body.InverseTransformVectorNoScale(Upper[H]);
			Out.ForearmWay[H] = Body.InverseTransformVectorNoScale(Fore[H]);
		}
	}

	// G-73: turned further away than this he only happens to stand there
	FRYPushHold Hold;
	if (ABrakeCart::GetPushHold(Prisoner, Hold) && (Hold.Into | Prisoner->GetActorForwardVector()) > 0.17)
	{
		const FTransform& Body = GetSkelMeshComponent()->GetComponentTransform();
		Out.bPushing = true;
		Out.PushRim[0] = Body.InverseTransformPosition(Hold.Rim[0]);
		Out.PushRim[1] = Body.InverseTransformPosition(Hold.Rim[1]);
		Out.PushInto = Body.InverseTransformVectorNoScale(Hold.Into);
		Out.PushEffort = Hold.Effort;
	}

	// G-102: the steering wheel, the handle, the rail
	if (FRYSeatGrips Grips; FRYSeatGrips::Find(Prisoner, Grips))
	{
		const FTransform& Body = GetSkelMeshComponent()->GetComponentTransform();
		for (int32 H = 0; H < 2; ++H)
		{
			Out.bGrip[H] = Grips.bOn[H];
			Out.GripAt[H] = Body.InverseTransformPosition(Grips.At[H]);
			Out.GripThumb[H] = Body.InverseTransformVectorNoScale(Grips.Thumb[H]);
		}
		Out.GripSlide = Grips.Slide;
		Out.Steer = Grips.Steer;
	}

	FVector PullAt, PullThumb;
	if (const ASlotMachine* Slot = ASlotMachine::SatOn(Prisoner); Slot && Slot->GetPull(PullAt, PullThumb)) // G-365
	{
		const FTransform& Body = GetSkelMeshComponent()->GetComponentTransform();
		Out.bGrip[1] = Out.bPulls = true;
		Out.GripAt[1] = Body.InverseTransformPosition(PullAt);
		Out.GripThumb[1] = Body.InverseTransformVectorNoScale(PullThumb);
	}

	if (const ARYInstrument* Played = ARYInstrument::PlayedBy(Prisoner)) // G-353
	{
		Out.bPlays = Played->FillHands(GetSkelMeshComponent()->GetComponentTransform(), false, Out.PlayAt);
		if (Out.bPlays && Played->GetKind() == ERYInstrument::Baglama)
		{
			Out.AimPitch = FMath::Clamp(Out.AimPitch * 0.3f, -12.f, 4.f); // it hangs before his chest: the back stays where it is
			Out.HeadYaw = -14.f; // his eyes are on the neck
		}
	}

	const int32 Slot = Prisoner->GetEquippedToolSlot();
	const bool bHold = Prisoner->GetCarryComponent()->FillBodyHold(Out); // G-61
	if (const AHoopFlight* Flight = AHoopFlight::Of(Prisoner))
	{
		Out.Mood = Flight->GetMood(); // G-179: the whole body plays its clip, the ball in it too
	}
	else if (AGymWeight::DumbbellOf(Prisoner)) // G-124
	{
		Out.Overlay = ERYAnimOverlay::WeightHold;
	}
	else if (bHold || Prisoner->GetCarriedActor())
	{
		Out.Overlay = ERYAnimOverlay::Carry;
	}
	else if (AClubStage::DrinkOf(Prisoner) || ADormCanteen::TreatOf(Prisoner)) // G-100, G-115
	{
		Out.Overlay = ERYAnimOverlay::DrinkHold;
	}
	else if (UCOMP_Smoking::Smokes(Prisoner)) // G-126
	{
		Out.Overlay = Prisoner->GetSmokingComponent()->IsDrawing() ? ERYAnimOverlay::SmokeDraw
			: ASeatedGameTable::SatOn(Prisoner) ? ERYAnimOverlay::SmokeTable : ERYAnimOverlay::SmokeHold;
	}
	else if (Slot == 4)
	{
		Out.Overlay = ERYAnimOverlay::Flashlight;
	}
	else if (Slot == UCOMP_SoilVacuum::ToolSlot && !Prisoner->GetHeldFloppingFish())
	{
		Out.Overlay = Prisoner->GetSoilVacuum()->IsOn() ? ERYAnimOverlay::VacuumSuck : ERYAnimOverlay::VacuumHold;
	}
	else if (Slot == UCOMP_ChainSaw::ToolSlot && !Prisoner->GetHeldFloppingFish())
	{
		const UCOMP_ChainSaw* Saw = Prisoner->GetChainSaw();
		Out.Overlay = Saw->IsOn() ? ERYAnimOverlay::SawCut : ERYAnimOverlay::SawHold;
		FTransform Place;
		if (Saw->GetPlaceInCut(Place))
		{
			Out.bToolPlaced = true;
			Out.ToolPlace = Place.GetRelativeTransform(GetSkelMeshComponent()->GetComponentTransform());
			Out.ToolInHand = Prisoner->GetToolsComponent()->GetToolInBodyHand();
		}
	}
	else if (Slot > 0 && !Prisoner->GetHeldFloppingFish())
	{
		Out.Overlay = ERYAnimOverlay::ToolHold;
	}
}
