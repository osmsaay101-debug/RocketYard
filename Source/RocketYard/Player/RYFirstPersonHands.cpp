#include "Player/RYFirstPersonHands.h"

#include "Camera/CameraComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Misc/PackageName.h"
#include "Player/CH_Prisoner.h"
#include "Player/RYHandPoses.h"
#include "Tactile/RYTactileComponent.h"
#include "WorkStations/CaughtSeaActor.h"

namespace RYHandsLocal
{
	/** The body faces +Y in its own space, the camera looks along +X */
	const FQuat BodyInView(FVector::UpVector, -UE_HALF_PI);

	struct FGestureShape
	{
		float Reach; // s until the hand is there
		float Hold;  // s it stays
		float Back;  // s for the way back
		ERYHandPose Open; // fingers on the way
		ERYHandPose Shut; // fingers from the touch on
		FVector Pull;     // what the hand does while it stays: along the way (x), to the right (y), up (z)
		float Roll;       // degrees it turns meanwhile
	};

	/** 0.25 to 0.45 s from the key press to the hand being home again */
	const FGestureShape& ShapeOf(ERYHandGesture Gesture)
	{
		static const FGestureShape Shapes[] = {
			{ 0.13f, 0.06f, 0.20f, ERYHandPose::Claw,    ERYHandPose::Fist,  FVector(-9.0, 0.0, 1.0),   0.f },  // Grab
			{ 0.12f, 0.06f, 0.15f, ERYHandPose::Press,   ERYHandPose::Press, FVector(2.5, 0.0, 0.0),    0.f },  // Press
			{ 0.13f, 0.15f, 0.16f, ERYHandPose::Claw,    ERYHandPose::Hook,  FVector(-11.0, 0.0, -7.0), 0.f },  // Pull
			{ 0.13f, 0.10f, 0.17f, ERYHandPose::Flat,    ERYHandPose::Flat,  FVector(6.0, 0.0, 0.0),    0.f },  // Push
			{ 0.13f, 0.17f, 0.15f, ERYHandPose::Claw,    ERYHandPose::Pinch, FVector(0.0, 0.0, 0.0),    48.f }, // Turn
			{ 0.15f, 0.13f, 0.17f, ERYHandPose::Cup,     ERYHandPose::Cup,   FVector(3.0, 0.0, 1.0),    0.f },  // Give
			{ 0.08f, 0.06f, 0.22f, ERYHandPose::Cup,     ERYHandPose::Open,  FVector(5.0, 0.0, 2.0),    0.f },  // Throw
		};
		return Shapes[FMath::Clamp(static_cast<int32>(Gesture), 0, static_cast<int32>(UE_ARRAY_COUNT(Shapes)) - 1)];
	}

	/** An exact step of a critically damped spring back to zero */
	void Settle(FVector& X, FVector& Speed, float Rate, float DeltaSeconds)
	{
		const FVector C = Speed + X * Rate;
		const double E = FMath::Exp(-Rate * DeltaSeconds);
		X = (X + C * DeltaSeconds) * E;
		Speed = (Speed - C * (Rate * DeltaSeconds)) * E;
	}

	float EaseOut(float T)
	{
		return 1.f - FMath::Cube(1.f - FMath::Clamp(T, 0.f, 1.f));
	}

	FVector ShortestTurn(const FQuat& From, const FQuat& To)
	{
		FQuat D = From * To.Inverse();
		D.EnforceShortestArcWith(FQuat::Identity);
		return D.ToRotationVector();
	}

	/** +1 right hand, -1 left hand */
	double Sign(int32 Side)
	{
		return Side == FRYHandRig::Right ? 1.0 : -1.0;
	}

	FVector Mirror(const FVector& V, int32 Side)
	{
		return FVector(V.X, V.Y * Sign(Side), V.Z);
	}
}

using namespace RYHandsLocal;

URYFirstPersonHands::URYFirstPersonHands(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer)
{
	PrimaryComponentTick.bCanEverTick = false; // UpdateHands is called by the tools component
	PrimaryComponentTick.bStartWithTickEnabled = false;
	SetCollisionEnabled(ECollisionEnabled::NoCollision);
	SetGenerateOverlapEvents(false);
	SetCanEverAffectNavigation(false);
	SetCastShadow(false);
	SetOnlyOwnerSee(true);
	SetVisibility(false);
	bReceivesDecals = false;
	SetRelativeRotation(FRotator(0.f, -90.f, 0.f));

	// Not a plain FObjectFinder: until the mesh is imported the old static arms stay, without a warning at every start
	static USkeletalMesh* ArmsMesh = FPackageName::DoesPackageExist(TEXT("/Game/Art/Characters/G50/SK_Koca_FPArms"))
		? LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Art/Characters/G50/SK_Koca_FPArms.SK_Koca_FPArms")) : nullptr;
	SetHandMesh(ArmsMesh);

	for (FHand& Hand : Hands)
	{
		for (int32 i = 0; i < FRYHandRig::NumTurns; ++i)
		{
			Hand.From[i] = Hand.Now[i] = FQuat::Identity;
		}
	}
}

void URYFirstPersonHands::SetHandMesh(USkeletalMesh* Mesh)
{
	if (Mesh && Mesh == GetSkinnedAsset() && Rig.IsValid())
	{
		return; // the look comes again with every possession and replication
	}
	Rig = FRYHandRig();
	if (Mesh && Rig.Init(Mesh->GetRefSkeleton()))
	{
		SetSkinnedAssetAndUpdate(Mesh);
		Bones = Rig.Ref;
	}
}

ACH_Prisoner* URYFirstPersonHands::Prisoner() const
{
	return Cast<ACH_Prisoner>(GetOwner());
}

FTransform URYFirstPersonHands::View() const
{
	const ACH_Prisoner* P = Prisoner();
	FVector Eye = FVector::ZeroVector, End = FVector::ForwardVector;
	P->GetInteractionTrace(Eye, End);
	return FTransform((End - Eye).Rotation(), Eye);
}

FBoxSphereBounds URYFirstPersonHands::CalcBounds(const FTransform& LocalToWorld) const
{
	// The mesh's own bounds are those of a body standing under the camera; the arms are always within reach of the eye
	return FBoxSphereBounds(FSphere(LocalToWorld.GetLocation(), 130.0 * FMath::Max(0.1, LocalToWorld.GetMaximumAxisScale())));
}

void URYFirstPersonHands::Hide()
{
	if (IsVisible())
	{
		SetVisibility(false);
	}
	for (FHand& Hand : Hands)
	{
		Hand.Mode = EMode::Hidden;
		Hand.Gesture = ERYHandGesture::None;
	}
}

void URYFirstPersonHands::SetHandScale(float Scale)
{
	if (!FMath::IsNearlyEqual(HandScale, Scale, 0.0005f) || !FMath::IsNearlyEqual(static_cast<float>(GetRelativeScale3D().X), Scale, 0.0005f))
	{
		HandScale = Scale;
		SetRelativeScale3D(FVector(Scale));
	}
}

void URYFirstPersonHands::HoldBetweenHands(const FTransform& InView, const FVector& HalfSize)
{
	HeldInView = InView;
	HeldHalf = HalfSize;
	HeldFrame = GFrameCounter;
}

void URYFirstPersonHands::PlayGesture(ERYHandGesture Gesture, FVector WorldTarget)
{
	const ACH_Prisoner* P = Prisoner();
	if (!IsUsable() || !P || Gesture == ERYHandGesture::None || WorldTarget.ContainsNaN() || !IsVisible())
	{
		return;
	}
	const bool bBusy = Hands[FRYHandRig::Right].Mode == EMode::Between;
	const bool bBoth = Gesture == ERYHandGesture::Throw && bBusy;
	if (bBusy && !bBoth)
	{
		return; // both hands are full
	}
	const bool bRightFree = Hands[FRYHandRig::Right].Mode != EMode::Tool && Hands[FRYHandRig::Right].Mode != EMode::Prop;
	for (int32 s = 0; s < 2; ++s)
	{
		if (!bBoth && s != (bRightFree ? FRYHandRig::Right : FRYHandRig::Left))
		{
			continue;
		}
		FHand& Hand = Hands[s];
		if (Hand.Gesture != ERYHandGesture::None)
		{
			const FGestureShape& Old = ShapeOf(Hand.Gesture);
			if (Hand.GestureTime < Old.Reach + Old.Hold)
			{
				continue; // hammering the key: the hand finishes what it is doing
			}
			Hand.bFromHere = true;
		}
		Hand.Gesture = Gesture;
		Hand.GestureTime = 0.f;
		Hand.GestureTarget = WorldTarget;
	}
}

// =====================================================================================================================
// Goals
// =====================================================================================================================

URYFirstPersonHands::FGoal URYFirstPersonHands::ToolGoal(int32 Side, const FRYToolHold& Tool) const
{
	FGoal Goal;
	Goal.Mode = EMode::Tool;
	const double Size = FMath::Max(0.05f, Tool.HandScale);
	Goal.Anchor = Mirror(Tool.Elbow, Side) / Size;
	const bool bOther = Side == FRYHandRig::Left;
	const FVector At = (bOther ? Tool.OtherGrip : Tool.Grip) / Size;
	const FVector Shaft = (bOther ? Tool.OtherAxis : Tool.Shaft).GetSafeNormal();
	Goal.Pose = bOther && Tool.bOtherOnCrank ? ERYHandPose::Pinch : ERYHandPose::Grip;
	Goal.Turn = Rig.TurnOnShaft(Side, Goal.Pose, Shaft, (At - Goal.Anchor).GetSafeNormal());
	Goal.Wrist = At - Goal.Turn.RotateVector(FRYHandRig::HoldCentre(Side, Goal.Pose));
	return Goal;
}

URYFirstPersonHands::FGoal URYFirstPersonHands::BetweenGoal(int32 Side, const FVector& Middle, const FVector& Half) const
{
	FGoal Goal;
	Goal.Mode = EMode::Between;
	Goal.Pose = ERYHandPose::Cup;
	Goal.Anchor = Mirror(ShoulderAnchor, Side);
	const double S = Sign(Side);
	FVector Touch, Palm, Fingers;
	if (Half.Y <= WidestGrip)
	{
		// The palms on its sides, a little below the middle
		Palm = FVector(0.0, -S * 0.92, 0.39);
		Fingers = FVector(0.93, 0.0, 0.36);
		Touch = Middle + FVector(-0.1 * Half.X, S * 0.92 * FMath::Max(4.0, Half.Y), -0.39 * Half.Z);
	}
	else
	{
		// Too wide to clasp: carried on both hands from below
		Palm = FVector(0.0, -S * 0.25, 0.97);
		Fingers = FVector(0.98, -S * 0.15, 0.1);
		Touch = Middle + FVector(-0.35 * Half.X, S * WidestGrip * 0.85, -Half.Z);
	}
	Goal.Turn = Rig.TurnByPalm(Side, Palm, Fingers);
	// The middle of the palm lies against it
	Goal.Wrist = Touch - Goal.Turn.RotateVector(FRYHandRig::HoldCentre(Side, ERYHandPose::Flat));
	return Goal;
}

URYFirstPersonHands::FGoal URYFirstPersonHands::PropGoal(const USceneComponent* Prop) const
{
	FGoal Goal;
	Goal.Mode = EMode::Prop;
	Goal.Pose = ERYHandPose::Grip;
	Goal.Anchor = ShoulderAnchor;
	const FTransform Rel = Prop->GetRelativeTransform(); // it hangs on the camera
	const FVector At = Rel.GetLocation();
	Goal.Turn = Rig.TurnOnShaft(FRYHandRig::Right, Goal.Pose, Rel.GetUnitAxis(EAxis::Z), (At - Goal.Anchor).GetSafeNormal());
	Goal.Wrist = At - Goal.Turn.RotateVector(FRYHandRig::HoldCentre(FRYHandRig::Right, Goal.Pose));
	return Goal;
}

URYFirstPersonHands::FGoal URYFirstPersonHands::EmptyGoal(int32 Side) const
{
	FGoal Goal;
	Goal.Mode = EMode::Empty;
	Goal.Pose = Run > 0.6f ? ERYHandPose::Fist : ERYHandPose::Relaxed;
	Goal.Anchor = Mirror(ShoulderAnchor, Side);
	const double S = Sign(Side);
	const double Swing = FMath::Sin(StridePhase) * S; // the arms swing against each other
	const double Bounce = FMath::Cos(StridePhase * 2.f);
	const FVector Size = FMath::Lerp(WalkSwing * Walk, RunSwing, static_cast<double>(Run));
	FVector At = RestWrist + FMath::Lerp(WalkLift * Walk, RunLift, static_cast<double>(Run));
	At += FVector(Size.X * Swing, -Size.Y * FMath::Max(0.0, Swing), Size.Z * (0.6 * Swing + 0.4 * Bounce));
	// Breathing: the two hands a little apart in time, so they do not move like one piece
	At.Z += BreathSize * FMath::Sin(Clock * 1.5f + (Side == FRYHandRig::Left ? 0.35f : 0.f)) * (1.f - 0.7f * Run);
	At.Z -= FMath::Clamp(FallSpeed * 0.006f, -3.f, 3.f);
	Goal.Wrist = Mirror(At, Side) + Dip + Lag;
	const FVector Fingers(0.93, -S * 0.28, 0.10 + 0.35 * Run + 0.12 * Swing * (0.3 + Run));
	const FVector Palm(0.0, -S * FMath::Lerp(0.45, 0.95, static_cast<double>(Run)), -FMath::Lerp(0.89, 0.3, static_cast<double>(Run)));
	Goal.Turn = Rig.TurnByFingers(Side, Fingers, Palm);
	return Goal;
}

URYFirstPersonHands::FGoal URYFirstPersonHands::SwimGoal(int32 Side) const
{
	FGoal Goal;
	Goal.Mode = EMode::Swim;
	Goal.Pose = ERYHandPose::Flat;
	Goal.Anchor = Mirror(ShoulderAnchor, Side);
	const double S = Sign(Side);
	// One arm reaches forward and pulls down and back while the other comes forward
	const double Phase = Clock * FMath::Lerp(1.6f, 4.2f, Walk) + (Side == FRYHandRig::Left ? UE_PI : 0.f);
	const double Forward = FMath::Cos(Phase), Up = FMath::Sin(Phase);
	Goal.Wrist = FVector(42.0 + 11.0 * Forward, S * (22.0 - 6.0 * Forward), -27.0 - 7.0 * Up) + Lag;
	Goal.Turn = Rig.TurnByFingers(Side, FVector(0.95, -S * 0.15, 0.25 * Forward), FVector(-0.35, S * 0.3, -0.9));
	return Goal;
}

bool URYFirstPersonHands::FindHeldThing(FVector& OutMiddle, FVector& OutHalf)
{
	if (HeldFrame != 0 && GFrameCounter - HeldFrame <= 1)
	{
		const FBox Box = FBox(-HeldHalf, HeldHalf).TransformBy(HeldInView);
		OutMiddle = HeldInView.GetLocation();
		OutHalf = Box.GetExtent();
		return !OutMiddle.ContainsNaN() && !OutHalf.ContainsNaN();
	}
	const ACH_Prisoner* P = Prisoner();
	AActor* Thing = P->GetHeldFloppingFish();
	if (!Thing)
	{
		Thing = P->GetCarriedActor();
	}
	if (!IsValid(Thing) || !GetAttachParent())
	{
		MeasuredActor.Reset();
		return false;
	}
	if (MeasuredActor.Get() != Thing)
	{
		MeasuredActor = Thing;
		MeasuredBox = Thing->CalculateComponentsBoundingBoxInLocalSpace(true);
	}
	if (!MeasuredBox.IsValid)
	{
		return false;
	}
	const FBox Box = MeasuredBox.TransformBy(Thing->GetActorTransform().GetRelativeTransform(GetAttachParent()->GetComponentTransform()));
	OutMiddle = Box.GetCenter();
	OutHalf = Box.GetExtent();
	return !OutMiddle.ContainsNaN() && !OutHalf.ContainsNaN();
}

// =====================================================================================================================
// Every frame
// =====================================================================================================================

void URYFirstPersonHands::UpdateHands(float DeltaSeconds, bool bOwnView, const FRYToolHold* Tool)
{
	const ACH_Prisoner* P = Prisoner();
	if (!bOwnView || !IsUsable() || !P || BoneSpaceTransforms.Num() != Bones.Num())
	{
		if (IsVisible() || Hands[0].Mode != EMode::Hidden)
		{
			Hide();
		}
		return;
	}
	const float Dt = FMath::Clamp(DeltaSeconds, 0.f, 0.05f);

	const URYTactileComponent* Tactile = P->GetTactileComponent();
	const UStaticMeshComponent* Prop = Tactile && Tactile->IsHoldingProp() ? Tactile->GetHeldProp() : nullptr;
	// A tool that is drawn is always held; everything else ends with a seat, a knockdown, a search or a station's own hands
	const bool bNoHands = P->IsSeated() || P->IsTased() || P->IsGettingUp() || P->IsHandsUp() || P->IsAdminSpectating()
		|| (Tactile && Tactile->GetActiveStation() && !Prop);
	FVector Middle, Half;
	FGoal Goals[2];
	float Scale = EmptyHandScale;
	if (Tool)
	{
		UpdateBody(Dt);
		Goals[0] = ToolGoal(0, *Tool);
		Goals[1] = ToolGoal(1, *Tool);
		Scale = Tool->HandScale;
	}
	else if (bNoHands)
	{
		Hide();
		return;
	}
	else
	{
		UpdateBody(Dt);
		if (FindHeldThing(Middle, Half))
		{
			Goals[0] = BetweenGoal(0, Middle, Half);
			Goals[1] = BetweenGoal(1, Middle, Half);
			Scale = 1.f;
		}
		else
		{
			const UCharacterMovementComponent* Move = P->GetCharacterMovement();
			const bool bSwim = Move && Move->IsSwimming();
			for (int32 s = 0; s < 2; ++s)
			{
				Goals[s] = bSwim ? SwimGoal(s) : EmptyGoal(s);
			}
			if (Prop)
			{
				Goals[FRYHandRig::Right] = PropGoal(Prop);
				Scale = 1.f;
			}
		}
	}

	SetHandScale(Scale);
	FVector Anchors[2];
	for (int32 s = 0; s < 2; ++s)
	{
		ApplyGoal(s, Goals[s], Dt);
		SetPose(Hands[s], ApplyGesture(s, Goals[s].Pose, Dt));
		BlendFingers(s, Dt);
		// The arm of a reaching hand comes from further back: seen along the forearm, with the fingers beyond it instead of behind it
		Anchors[s] = FMath::Lerp(Goals[s].Anchor, Mirror(GestureAnchor, s), static_cast<double>(Hands[s].GestureWeight));
	}
	WriteBones(Anchors);
	if (!IsVisible())
	{
		SetVisibility(true);
	}
}

void URYFirstPersonHands::UpdateBody(float DeltaSeconds)
{
	const ACH_Prisoner* P = Prisoner();
	const UCharacterMovementComponent* Move = P->GetCharacterMovement();
	const FVector Velocity = P->GetVelocity();
	const float Speed = static_cast<float>(Velocity.Size2D());
	const bool bInAir = Move && Move->IsFalling();
	const float Slow = static_cast<float>(FMath::Max(1.0, WalkRunSpeed.X));
	const float WantedWalk = bInAir ? 0.f : FMath::Clamp(Speed / Slow, 0.f, 1.f);
	const float WantedRun = FMath::Clamp((Speed - Slow * 1.2f) / FMath::Max(1.f, static_cast<float>(WalkRunSpeed.Y) - Slow * 1.2f), 0.f, 1.f);
	Walk = FMath::FInterpTo(Walk, WantedWalk, DeltaSeconds, 8.f);
	Run = FMath::FInterpTo(Run, WantedRun, DeltaSeconds, 7.f);
	Clock = FMath::Fmod(Clock + DeltaSeconds, 1000.f * UE_TWO_PI);
	if (!bInAir)
	{
		StridePhase = FMath::Fmod(StridePhase + Speed * DeltaSeconds * UE_TWO_PI / FMath::Max(20.f, StrideLength * (1.f + 0.6f * Run)), UE_TWO_PI);
	}
	if (bWasInAir && !bInAir && FallSpeed < -60.f)
	{
		DipSpeed.Z += FMath::Max(-90.f, FallSpeed * LandingDip * 1.8f);
	}
	bWasInAir = bInAir;
	FallSpeed = bInAir ? static_cast<float>(Velocity.Z) : 0.f;
	Settle(Dip, DipSpeed, 11.f, DeltaSeconds);

	const FRotator Look = P->GetControlRotation();
	if (DeltaSeconds > UE_KINDA_SMALL_NUMBER)
	{
		const FRotator Turned = (Look - LastLook).GetNormalized();
		const FVector Wanted(0.0, FMath::Clamp(-Turned.Yaw * LookLag.X, -LookLag.Y, LookLag.Y), FMath::Clamp(-Turned.Pitch * LookLag.X, -LookLag.Y, LookLag.Y));
		Lag = FMath::VInterpTo(Lag, Wanted, DeltaSeconds, 9.f);
	}
	LastLook = Look;
}

void URYFirstPersonHands::ApplyGoal(int32 Side, const FGoal& Goal, float DeltaSeconds)
{
	FHand& Hand = Hands[Side];
	if (Hand.Mode == EMode::Hidden)
	{
		// Comes up from below
		Hand.OffPos = FVector(-6.0, 0.0, -24.0);
		Hand.OffPosSpeed = Hand.OffTurn = Hand.OffTurnSpeed = FVector::ZeroVector;
		Hand.Pose = Goal.Pose;
		Hand.PoseTime = 10.f;
		for (int32 i = 0; i < FRYHandRig::NumTurns; ++i)
		{
			Hand.From[i] = Hand.Now[i] = FRYHandRig::PoseTurn(Side, Goal.Pose, i);
		}
	}
	else if (Hand.Mode != Goal.Mode || Hand.bFromHere)
	{
		Hand.OffPos = (Hand.bFromHere ? Hand.Pos : Hand.BasePos) - Goal.Wrist;
		Hand.OffTurn = ShortestTurn(Hand.bFromHere ? Hand.Turn : Hand.BaseTurn, Goal.Turn);
		Hand.OffPosSpeed = Hand.OffTurnSpeed = FVector::ZeroVector;
	}
	Hand.bFromHere = false;
	Hand.Mode = Goal.Mode;
	Settle(Hand.OffPos, Hand.OffPosSpeed, SettleRate, DeltaSeconds);
	Settle(Hand.OffTurn, Hand.OffTurnSpeed, SettleRate, DeltaSeconds);
	Hand.BasePos = Goal.Wrist + Hand.OffPos;
	Hand.BaseTurn = (FQuat::MakeFromRotationVector(Hand.OffTurn) * Goal.Turn).GetNormalized();
	Hand.Pos = Hand.BasePos;
	Hand.Turn = Hand.BaseTurn;
}

ERYHandPose URYFirstPersonHands::ApplyGesture(int32 Side, ERYHandPose Pose, float DeltaSeconds)
{
	FHand& Hand = Hands[Side];
	Hand.GestureWeight = 0.f;
	if (Hand.Gesture == ERYHandGesture::None)
	{
		return Pose;
	}
	const FGestureShape& Shape = ShapeOf(Hand.Gesture);
	Hand.GestureTime += DeltaSeconds;
	const float T = Hand.GestureTime;
	if (T >= Shape.Reach + Shape.Hold + Shape.Back)
	{
		Hand.Gesture = ERYHandGesture::None;
		return Pose;
	}

	const double S = Sign(Side);
	FVector Target = View().InverseTransformPosition(Hand.GestureTarget);
	FVector Way = Target.GetSafeNormal();
	if (Way.X < 0.15)
	{
		Way = FVector(1.0, 0.0, -0.2).GetSafeNormal(); // turned away meanwhile: straight on
	}
	if (Hand.Gesture == ERYHandGesture::Throw)
	{
		Way = FVector(0.97, S * 0.18, 0.0).GetSafeNormal();
		Target = Way * GestureReach.Y;
	}
	Target = Way * FMath::Clamp(Target.Size(), GestureReach.X, GestureReach.Y);

	// The wrist stays below the thing: the back of the hand and the fingers are seen, and the thing itself is not covered
	const FVector Rising = (Way + FVector(0.0, 0.0, GestureRise)).GetSafeNormal();
	FQuat Turn;
	ERYHandPose Touching = Shape.Shut;
	switch (Hand.Gesture)
	{
	case ERYHandGesture::Push:
		Turn = Rig.TurnByPalm(Side, Way, FVector(0.0, -S * 0.25, 0.97));
		break;
	case ERYHandGesture::Give:
		Turn = Rig.TurnByFingers(Side, Way, FVector(0.0, -S * 0.25, 0.97));
		break;
	case ERYHandGesture::Throw:
		Turn = Rig.TurnByFingers(Side, FVector(0.75, 0.0, 0.66), FVector(0.6, -S * 0.5, -0.6));
		break;
	case ERYHandGesture::Turn:
		Turn = Rig.TurnByFingers(Side, Rising, FVector(0.0, -S * 0.75, -0.66));
		break;
	case ERYHandGesture::Pull:
		Turn = Rig.TurnByFingers(Side, Rising, FVector(0.0, -S * 0.45, -0.89));
		break;
	default:
		Turn = Rig.TurnByFingers(Side, Rising, FVector(0.0, -S * 0.72, -0.69));
		break;
	}

	const float Touch = FMath::Clamp((T - Shape.Reach) / FMath::Max(0.01f, Shape.Hold), 0.f, 1.f); // 0..1 while it stays
	const float Work = FMath::SmoothStep(0.f, 1.f, Touch);
	if (Shape.Roll != 0.f)
	{
		Turn = FQuat(Way, FMath::DegreesToRadians(Shape.Roll * (Work - 0.4f))) * Turn;
	}
	const FVector Wrist = Target - Turn.RotateVector(FRYHandRig::HoldCentre(Side, Touching))
		+ Way * (Shape.Pull.X * Work) + FVector(0.0, S * Shape.Pull.Y, Shape.Pull.Z) * Work;

	const float Weight = T < Shape.Reach + Shape.Hold
		? EaseOut(T / FMath::Max(0.01f, Shape.Reach))
		: 1.f - FMath::SmoothStep(0.f, 1.f, (T - Shape.Reach - Shape.Hold) / FMath::Max(0.01f, Shape.Back));
	Hand.GestureWeight = Weight;
	Hand.Pos = FMath::Lerp(Hand.BasePos, Wrist, static_cast<double>(Weight));
	Hand.Turn = FQuat::Slerp(Hand.BaseTurn, Turn, Weight).GetNormalized();

	if (T < Shape.Reach * 0.85f)
	{
		return Shape.Open;
	}
	return T < Shape.Reach + Shape.Hold + Shape.Back * 0.45f ? Shape.Shut : Pose;
}

void URYFirstPersonHands::SetPose(FHand& Hand, ERYHandPose Pose)
{
	if (Hand.Pose != Pose)
	{
		Hand.Pose = Pose;
		Hand.PoseTime = 0.f;
		for (int32 i = 0; i < FRYHandRig::NumTurns; ++i)
		{
			Hand.From[i] = Hand.Now[i];
		}
	}
}

void URYFirstPersonHands::BlendFingers(int32 Side, float DeltaSeconds)
{
	FHand& Hand = Hands[Side];
	Hand.PoseTime = FMath::Min(10.f, Hand.PoseTime + DeltaSeconds);
	// The little finger closes first, the thumb comes last over the others
	static constexpr float Order[FRYHandRig::NumFingers] = { 4.f, 3.f, 2.f, 1.f, 0.f };
	for (int32 f = 0; f < FRYHandRig::NumFingers; ++f)
	{
		const float T = FMath::Max(0.f, Hand.PoseTime - Order[f] * FingerDelay) * FingerRate;
		const float Alpha = 1.f - (1.f + T) * FMath::Exp(-T); // a critically damped spring from rest
		for (int32 i = f * 3; i < f * 3 + 3; ++i)
		{
			Hand.Now[i] = Alpha > 0.999f ? FRYHandRig::PoseTurn(Side, Hand.Pose, i)
				: FQuat::Slerp(Hand.From[i], FRYHandRig::PoseTurn(Side, Hand.Pose, i), Alpha).GetNormalized();
		}
	}
}

void URYFirstPersonHands::WriteBones(const FVector (&Anchors)[2])
{
	const FQuat ToBody = BodyInView.Inverse();
	for (int32 s = 0; s < 2; ++s)
	{
		const FHand& Hand = Hands[s];
		const FVector Shoulder = FRYHandRig::PlaceShoulder(Anchors[s], Hand.Pos, Rig.Reach(s), ViewEdge, ShoulderMargin);
		const FQuat Turn = ToBody * Hand.Turn;
		const FVector Reached = Rig.PoseArm(s, ToBody.RotateVector(Shoulder), ToBody.RotateVector(Hand.Pos),
			ToBody.RotateVector(Mirror(ElbowPole, s)), Turn, MaxArmStretch, Bones);
		Rig.PoseHand(s, Hand.Now, Turn, Reached, Bones);

		// Only the bones of the arm move; each one is stored against its parent
		const FRYHandRig::FSide& Side = Rig.Sides[s];
		auto Store = [this](int32 Bone)
		{
			if (Bone != INDEX_NONE)
			{
				const int32 Up = Rig.Parent[Bone];
				BoneSpaceTransforms[Bone] = Up == INDEX_NONE ? Bones[Bone] : Bones[Bone].GetRelativeTransform(Bones[Up]);
			}
		};
		Store(Side.Shoulder);
		Store(Side.Arm);
		Store(Side.ForeArm);
		Store(Side.Hand);
		for (int32 f = 0; f < FRYHandRig::NumFingers; ++f)
		{
			for (int32 i = 0; i < 4; ++i)
			{
				Store(Side.Finger[f][i]);
			}
		}
	}
	MarkRefreshTransformDirty();
	RefreshBoneTransforms();
}
