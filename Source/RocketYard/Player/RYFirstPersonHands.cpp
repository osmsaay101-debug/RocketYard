#include "Player/RYFirstPersonHands.h"

#include "Animation/RYCharacterAnimInstance.h"
#include "Animation/SeatGrips.h"
#include "AnimationRuntime.h"
#include "Camera/CameraComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameViewportClient.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Misc/PackageName.h"
#include "Player/CH_Prisoner.h"
#include "Player/RYHandPoses.h"
#include "Tactile/RYTactileComponent.h"
#include "UnrealClient.h"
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
			{ 0.10f, 0.05f, 0.22f, ERYHandPose::Fist,    ERYHandPose::Fist,  FVector(4.0, -3.0, 0.0),   0.f },  // Punch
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

	// ---- G-73: a hand on the edge of the mine cart. No pose of the modelling script bends the first joint that far, so the
	// fingers are bent here, about the axes of the fist; the numbers are fitted to the iron of SM_MineCart_Hopper and the
	// beam of SM_MineCart_Chassis with the skin of SK_Koca_FPArms.
	constexpr ERYHandPose OverEdge = ERYHandPose::Count;
	constexpr float PushReach = 0.24f; // s until the palm touches
	constexpr double PushYaw = 10.0;   // the fingers point a little towards each other

	struct FPushFit
	{
		double Tilt;            // degrees the fingers lean from straight up into the cart
		double Back, Down;      // the wrist from the edge, before any rolling
		float Bend[4][3];       // forefinger to little finger, degrees
		float Thumb[4];         // away from the fingers, towards the palm, middle joint, last joint
	};
	const FPushFit OnRim = { 22.0, 8.12, 10.6, { { 56.f, 36.f, 24.f }, { 64.f, 42.f, 24.f }, { 56.f, 36.f, 24.f }, { 32.f, 48.f, 24.f } }, { -20.f, -24.f, 0.f, 10.f } };
	const FPushFit OnBeam = { 35.0, 10.41, 9.5, { { 35.f, 0.f, 8.f }, { 40.f, 0.f, 0.f }, { 35.f, 0.f, 0.f }, { 15.f, 24.f, 8.f } }, { -6.f, -24.f, -4.f, -8.f } };
	constexpr float OpenBend[4][3] = { { 14.f, 14.f, 8.f }, { 12.f, 16.f, 9.f }, { 14.f, 16.f, 9.f }, { 16.f, 14.f, 8.f } };
	constexpr float OpenThumb[4] = { 16.f, -40.f, -6.f, 0.f };
	constexpr float FingerSpread[4] = { 5.f, 1.5f, -2.f, -6.f };
	constexpr float DigBend[3] = { 1.5f, 5.f, 7.f };

	/** The axis a finger bone bends about, taken from the fist */
	const FVector& BendAxis(int32 Side, int32 Index)
	{
		struct FAxes
		{
			FVector Axis[2][FRYHandRig::NumTurns];
			FAxes()
			{
				for (int32 s = 0; s < 2; ++s)
				{
					for (int32 i = 0; i < FRYHandRig::NumTurns; ++i)
					{
						Axis[s][i] = FRYHandRig::PoseTurn(s, ERYHandPose::Fist, i).GetRotationAxis();
					}
				}
			}
		};
		static const FAxes Axes;
		return Axes.Axis[Side][Index];
	}

	/** Morph targets by hand: a poseable mesh has no animation that would bring them */
	void ShapeMesh(UPoseableMeshComponent& On, const TMap<FName, float>& Shapes)
	{
		if (const USkeletalMesh* Mesh = Cast<USkeletalMesh>(On.GetSkinnedAsset()))
		{
			On.ActiveMorphTargets.Reset();
			On.MorphTargetWeights.Init(0.f, Mesh->GetMorphTargets().Num());
			FAnimationRuntime::AppendActiveMorphTargets(Mesh, Shapes, On.ActiveMorphTargets, On.MorphTargetWeights);
			On.MarkRenderDynamicDataDirty();
		}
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
		ShapeMesh(*this, Shapes);
	}
}

void URYFirstPersonHands::SetSleeve(USkeletalMesh* Mesh)
{
	if (!Mesh)
	{
		if (Sleeve)
		{
			Sleeve->DestroyComponent();
			Sleeve = nullptr;
		}
		return;
	}
	if (!Sleeve)
	{
		Sleeve = NewObject<URYFirstPersonSleeve>(GetOwner(), NAME_None, RF_Transient);
		Sleeve->SetupAttachment(this);
		Sleeve->RegisterComponent();
	}
	if (Sleeve->GetSkinnedAsset() != Mesh)
	{
		Sleeve->EmptyOverrideMaterials();
		Sleeve->SetSkinnedAssetAndUpdate(Mesh);
		ShapeMesh(*Sleeve, Shapes);
	}
	Sleeve->Follow(*this);
}

void URYFirstPersonHands::SetShapes(const TMap<FName, float>& InShapes)
{
	Shapes = InShapes;
	ShapeMesh(*this, Shapes);
	if (Sleeve)
	{
		ShapeMesh(*Sleeve, Shapes);
	}
}

URYFirstPersonSleeve::URYFirstPersonSleeve(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer)
{
	PrimaryComponentTick.bCanEverTick = false;
	PrimaryComponentTick.bStartWithTickEnabled = false;
	SetCollisionEnabled(ECollisionEnabled::NoCollision);
	SetGenerateOverlapEvents(false);
	SetCanEverAffectNavigation(false);
	SetCastShadow(false);
	SetOnlyOwnerSee(true);
	SetVisibility(false);
	bReceivesDecals = false;
}

void URYFirstPersonSleeve::Follow(const URYFirstPersonHands& Arms)
{
	if (GetVisibleFlag() != Arms.GetVisibleFlag())
	{
		SetVisibility(Arms.GetVisibleFlag());
	}
	if (bOnlyOwnerSee != Arms.bOnlyOwnerSee)
	{
		SetOnlyOwnerSee(Arms.bOnlyOwnerSee);
	}
	if (IsVisible() && BoneSpaceTransforms.Num() == Arms.BoneSpaceTransforms.Num()) // both come from the one skeleton with all its bones
	{
		BoneSpaceTransforms = Arms.BoneSpaceTransforms;
		MarkRefreshTransformDirty();
		RefreshBoneTransforms();
	}
}

FBoxSphereBounds URYFirstPersonSleeve::CalcBounds(const FTransform& LocalToWorld) const
{
	const USceneComponent* Arms = GetAttachParent();
	return Arms ? Arms->CalcBounds(LocalToWorld) : Super::CalcBounds(LocalToWorld);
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
	if (Sleeve)
	{
		Sleeve->Follow(*this);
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

void URYFirstPersonHands::HoldBetweenHands(const FTransform& InView, const FVector& HalfSize, float Size, bool bRound)
{
	HeldInView = InView;
	HeldHalf = HalfSize;
	HeldSize = Size;
	bHeldRound = bRound;
	HeldFrame = GFrameCounter;
}

void URYFirstPersonHands::HoldBounce(const FVector& At, const FVector& Palm, const FVector& Fingers)
{
	BounceAt = At;
	BouncePalm = Palm;
	BounceFingers = Fingers;
	BounceFrame = GFrameCounter;
}

void URYFirstPersonHands::PointAt(const FVector& At)
{
	if (PointFrame == 0 || GFrameCounter - PointFrame > 1)
	{
		PointNow = At; // the hand itself comes up softly
	}
	PointTarget = At;
	PointFrame = GFrameCounter;
}

void URYFirstPersonHands::LayPointer(const FRYHandRig& Arms, const FVector& Target, const FVector& Beside, double Far, FVector& OutWrist, FQuat& OutTurn)
{
	constexpr int32 R = FRYHandRig::Right;
	// The forefinger as the pose bends it, in reference axes
	const int32 (&Bone)[4] = Arms.Sides[R].Finger[1];
	const FVector Knuckle = Arms.Ref[Bone[0]].GetLocation();
	FVector Tip = Knuckle;
	FQuat Chain = FQuat::Identity;
	for (int32 i = 1; i < 4 && Bone[i] != INDEX_NONE; ++i)
	{
		Chain = Chain * FRYHandRig::PoseTurn(R, ERYHandPose::Point, 3 + i - 1);
		Tip += Chain.RotateVector(Arms.Ref[Bone[i]].GetLocation() - Arms.Ref[Bone[i - 1]].GetLocation());
	}

	FVector Way = Target.GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
	if (Way.X < 0.3)
	{
		Way = FVector::ForwardVector; // he has turned away meanwhile
	}
	const FVector TipAt = Way * FMath::Min(Far, 0.7 * FMath::Max(20.0, Target.Size())) + Beside;
	const FVector Aim = (Target - TipAt).GetSafeNormal(UE_SMALL_NUMBER, Way);
	const FQuat Hand = Arms.TurnByFingers(R, Aim, FVector(0.0, -0.55, -0.83));
	OutTurn = (FQuat::FindBetweenNormals(Hand.RotateVector((Tip - Knuckle).GetSafeNormal()), Aim) * Hand).GetNormalized();
	OutWrist = TipAt - OutTurn.RotateVector(Tip - Arms.Ref[Arms.Sides[R].Hand].GetLocation());
}

void URYFirstPersonHands::TickBeforeHandsOf(AActor& Thing, TWeakObjectPtr<ACH_Prisoner>& BeforeHandsOf, ACH_Prisoner* Prisoner)
{
	ACH_Prisoner* Old = BeforeHandsOf.Get();
	const ETickingGroup Group = Prisoner ? TG_DuringPhysics : TG_PostPhysics; // UCOMP_PrisonerTools poses the hands in the first
	if (Old == Prisoner && Thing.PrimaryActorTick.TickGroup == Group)
	{
		return;
	}
	if (Old)
	{
		Old->GetToolsComponent()->RemoveTickPrerequisiteActor(&Thing);
		Thing.RemoveTickPrerequisiteActor(Old);
	}
	if (Prisoner)
	{
		Thing.AddTickPrerequisiteActor(Prisoner);
		Prisoner->GetToolsComponent()->AddTickPrerequisiteActor(&Thing);
	}
	Thing.SetTickGroup(Group);
	BeforeHandsOf = Prisoner;
}

void URYFirstPersonHands::HoldCards(const FTransform& Fan, float Up, const FVector& Shoulder)
{
	CardsFan = FTransform(Fan.GetRotation(), Fan.TransformPositionNoScale(FVector(Up, 0.0, 0.0)));
	CardsShoulder = Shoulder;
	CardsFrame = GFrameCounter;
}

void URYFirstPersonHands::HoldInFist(const FTransform& InView, float Size, bool bSteady, float Radius)
{
	FistInView = InView;
	FistSize = Size;
	FistRadius = Radius;
	bFistSteady = bSteady;
	FistFrame = GFrameCounter;
}

void URYFirstPersonHands::HoldSmall(int32 Side, const FRYFingers& Fingers, const FTransform& InView, bool bAlone)
{
	Small[Side] = { InView, Fingers, GFrameCounter, bAlone };
}

void URYFirstPersonHands::HoldFish(const FRYFishGrip& Holds)
{
	FishGrip = Holds;
	FishFrame = GFrameCounter;
}

void URYFirstPersonHands::PlayGesture(ERYHandGesture Gesture, FVector WorldTarget, int32 OnlySide)
{
	const ACH_Prisoner* P = Prisoner();
	if (!IsUsable() || !P || Gesture == ERYHandGesture::None || WorldTarget.ContainsNaN() || !IsVisible())
	{
		return;
	}
	const bool bBusy = Hands[FRYHandRig::Right].Mode == EMode::Between || Hands[FRYHandRig::Right].Mode == EMode::Fish;
	const bool bBoth = Gesture == ERYHandGesture::Throw && bBusy;
	if (bBusy && !bBoth)
	{
		return; // both hands are full
	}
	const bool bRightFree = Hands[FRYHandRig::Right].Mode != EMode::Tool && Hands[FRYHandRig::Right].Mode != EMode::Prop;
	for (int32 s = 0; s < 2; ++s)
	{
		if (!bBoth && s != (OnlySide >= 0 ? OnlySide : bRightFree ? FRYHandRig::Right : FRYHandRig::Left))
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
	const bool bOther = Side == FRYHandRig::Left;
	Goal.Anchor = (bOther ? Tool.OtherElbow : Tool.Elbow) / Size;
	Goal.Fingers = bOther ? Tool.OtherFingers : Tool.Fingers;
	const FVector At = (bOther ? Tool.OtherGrip : Tool.Grip) / Size;
	const FVector Shaft = (bOther ? Tool.OtherAxis : Tool.Shaft).GetSafeNormal();
	const FQuat Roll(Shaft, FMath::DegreesToRadians(Sign(Side) * (bOther ? Tool.OtherRoll : Tool.Roll)));
	Goal.Turn = Rig.TurnOnShaft(Side, Goal.Fingers, Shaft, Roll.RotateVector(At - Goal.Anchor).GetSafeNormal());
	Goal.Wrist = At - Goal.Turn.RotateVector(FRYHandRig::HoldCentre(Side, Goal.Fingers));
	return Goal;
}

URYFirstPersonHands::FGoal URYFirstPersonHands::BetweenGoal(int32 Side, const FHeld& Thing) const
{
	FGoal Goal;
	Goal.Mode = EMode::Between;
	Goal.Anchor = Mirror(HeldAnchor, Side);
	const double S = Sign(Side);
	const FVector Middle = Thing.InView.GetLocation(), H = Thing.Half;
	auto Way = [&](const FVector& Right) { return Thing.InView.TransformVectorNoScale(FVector(Right.X, S * Right.Y, Right.Z)); }; // along the thing, for this hand
	FVector Touch, Palm, Fingers;
	// As far up its side as he needs to see his hands: from From to To (parts of Half), the place itself Ahead of the eye
	auto InSight = [&](double Ahead, double Half, double From, double To) { return FMath::Clamp((-0.47 * FMath::Max(1.0, Ahead) - Middle.Z) / Half, From, To); };
	if (H.GetMax() <= InPalms)
	{
		// Small: both hollow hands side by side under it
		Goal.Fingers = ERYHandPose::Cup;
		Palm = Mirror(FVector(0.0, -0.42, 0.91), Side);
		Fingers = Mirror(FVector(0.90, -0.24, 0.36), Side);
		const FVector T(-0.1, 4.6, -0.75);
		Touch = Middle + FVector(T.X * H.X, S * FMath::Max(T.Y, 0.6 * H.Y), T.Z * H.Z);
		Goal.Turn = Rig.TurnByPalm(Side, Palm, Fingers);
		Goal.Wrist = Touch - Goal.Turn.RotateVector(FRYHandRig::HoldCentre(Side, ERYHandPose::Flat));
		return Goal;
	}
	if (!Thing.bRound && (H.Y > WidestGrip || H.Y > 2.0 * FMath::Max(H.X, H.Z)))
	{
		// A log, a long fish: both hands over it, from the near side
		const double Radius = FMath::Min3(H.X, H.Z, 16.0);
		Goal.Fingers = FRYHandRig::RoundHandle(Radius);
		Goal.Turn = Rig.TurnOnShaft(Side, Goal.Fingers, Way(-FVector::RightVector), Way(FVector(0.72, 0.0, 0.69)));
		const FVector T(0.55, 9.0, 17.0);
		const FVector At = Middle + Way(FVector(Radius - H.X, FMath::Clamp(T.X * H.Y, T.Y, T.Z), H.Z - Radius));
		Goal.Wrist = At - Goal.Turn.RotateVector(FRYHandRig::HoldCentre(Side, Goal.Fingers));
		return Goal;
	}
	if (!Thing.bRound && H.Z <= FlatThing)
	{
		// A plate, a board: on the fingers, the thumbs over its edge
		Goal.Fingers = FRYHandRig::RoundBoard(2.0 * H.Z);
		Palm = Way(FVector::UpVector);
		Fingers = Way(FVector(0.95, -0.30, 0.0));
		const FVector T(-0.25, 0.97, 0.0);
		Touch = Middle + Way(FVector(T.X * H.X, T.Y * H.Y, -H.Z));
	}
	else if (Thing.bRound)
	{
		Goal.Fingers = FRYHandRig::OnBall(H.X);
		const FVector T(-0.25, 0.93, -0.28);
		const FVector Out = Mirror(FVector(T.X, T.Y, InSight(Middle.X + T.X * H.X, H.X, T.Z, 0.4)), Side).GetSafeNormal();
		Palm = -Out;
		Fingers = Mirror(FVector(0.86, 0.0, 0.50), Side);
		Touch = Middle + Out * H.X;
	}
	else
	{
		// The palms on its sides, nearly flat: it may be a box or something rounded
		Goal.Fingers = FRYHandRig::OnBall(55.0);
		Palm = Way(-FVector::RightVector);
		Fingers = Way(FVector(0.90, 0.0, 0.44));
		const FVector T(-0.25, 0.99, 0.15);
		Touch = Middle + Way(FVector(T.X * H.X, T.Y * H.Y, InSight(Middle.X + T.X * H.X, H.Z, T.Z, 0.7) * H.Z));
	}
	Goal.Turn = FRYHandRig::TurnLying(Side, Goal.Fingers, Palm, Fingers);
	Goal.Wrist = Touch - Goal.Turn.RotateVector(FRYHandRig::HoldCentre(Side, Goal.Fingers));
	return Goal;
}

URYFirstPersonHands::FGoal URYFirstPersonHands::FishGoal(int32 Side) const
{
	FGoal Goal;
	Goal.Mode = EMode::Fish;
	Goal.Anchor = Mirror(HeldAnchor, Side);
	Goal.Fingers = FRYHandRig::RoundHandle(FishGrip.Radius);
	Goal.Turn = Rig.TurnOnShaft(Side, Goal.Fingers, FishGrip.Along, Mirror(FVector(0.93, -0.30, 0.20), Side));
	const FVector At = FishGrip.Grip + FishGrip.Along * (4.6 * Sign(Side)) + Mirror(FVector(0.0, FishGrip.Apart, 0.0), Side); // the right hand above the left one
	Goal.Wrist = At - Goal.Turn.RotateVector(FRYHandRig::HoldCentre(Side, Goal.Fingers));
	return Goal;
}

FRYFingers URYFirstPersonHands::ApplySlap(int32 Side, const FRYFingers& Fingers)
{
	FHand& Hand = Hands[Side];
	if (Hand.Mode != EMode::Fish || FishGrip.SlapSide != Side || FishGrip.SlapWeight <= 0.f)
	{
		return Fingers;
	}
	const double Weight = FishGrip.SlapWeight;
	const FQuat Turn = Rig.TurnByPalm(Side, FishGrip.SlapPalm, FishGrip.SlapFingers);
	const FVector Wrist = FishGrip.SlapAt - Turn.RotateVector(FRYHandRig::HoldCentre(Side, ERYHandPose::Flat));
	Hand.GestureWeight = FishGrip.SlapWeight; // the arm comes from further back, as with every gesture
	Hand.Pos = FMath::Lerp(Hand.BasePos, Wrist, Weight);
	Hand.Turn = FQuat::Slerp(Hand.BaseTurn, Turn, Weight).GetNormalized();
	return Weight > 0.35 ? FRYFingers(ERYHandPose::Flat) : Fingers;
}

URYFirstPersonHands::FGoal URYFirstPersonHands::PropGoal(const FTransform& Rel, float Radius) const
{
	FGoal Goal;
	Goal.Mode = EMode::Prop;
	Goal.Fingers = FRYHandRig::RoundHandle(Radius);
	Goal.Anchor = ShoulderAnchor;
	const FVector At = Rel.GetLocation();
	Goal.Turn = Rig.TurnOnShaft(FRYHandRig::Right, Goal.Fingers, Rel.GetUnitAxis(EAxis::Z), (At - Goal.Anchor).GetSafeNormal());
	Goal.Wrist = At - Goal.Turn.RotateVector(FRYHandRig::HoldCentre(FRYHandRig::Right, Goal.Fingers));
	return Goal;
}

URYFirstPersonHands::FGoal URYFirstPersonHands::SmallGoal(int32 Side) const
{
	const FSmall& Its = Small[Side];
	FGoal Goal;
	Goal.Mode = EMode::Prop;
	Goal.Fingers = Its.Fingers;
	Goal.Anchor = Mirror(ShoulderAnchor, Side);
	const FVector At = Its.InView.GetLocation();
	Goal.Turn = FRYHandRig::TurnHolding(Side, Its.Fingers.Pose, Its.InView.GetRotation());
	Goal.Wrist = At - Goal.Turn.RotateVector(FRYHandRig::HoldCentre(Side, Goal.Fingers));
	return Goal;
}

URYFirstPersonHands::FGoal URYFirstPersonHands::EmptyGoal(int32 Side) const
{
	FGoal Goal;
	Goal.Mode = EMode::Empty;
	const double S = Sign(Side), R = FMath::SmoothStep(0.f, 1.f, Run), Moves = FMath::Max(Walk, Run), InAir = Air;
	Goal.Fingers = Air > 0.4f ? FRYFingers(ERYHandPose::Open) : FRYFingers(ERYHandPose::Relaxed, ERYHandPose::Bar1, static_cast<float>(R));
	Goal.Anchor = Mirror(RestAnchor, Side);
	// The arms swing against each other; a hand is highest a little after it is furthest ahead, and the wrist comes last
	const double Phase = SwingPhase(Side);
	const double Ahead = FMath::Sin(Phase), Up = FMath::Sin(Phase - 0.35), Late = FMath::Sin(Phase - 0.7);
	const FVector Size = FMath::Lerp(WalkSwing, RunSwing, R) * Moves;
	FVector At = FMath::Lerp(FMath::Lerp(RestWrist, WalkWrist, static_cast<double>(Walk)), RunWrist, R);
	At += FVector(Size.X * Ahead, -Size.Y * FMath::Max(0.0, Ahead), Size.Z * Up);
	At = FMath::Lerp(At, AirWrist, 0.9 * InAir);
	// Breathing: the two hands a little apart in time, so they do not move like one piece
	At.Z += BreathSize * FMath::Sin(Clock * 1.5f + (Side == FRYHandRig::Left ? 0.35f : 0.f)) * (1.f - 0.7f * Run);
	At.Z -= FMath::Clamp(FallSpeed * 0.006f, -3.f, 3.f);
	Goal.Wrist = Mirror(At, Side) + Dip + Lag;
	// Degrees the fingers point up, and towards the middle
	const FVector WalkTurn(2.0, 12.0, 14.0), RunTurn(30.0, 14.0, 20.0);
	const double Rise = FMath::DegreesToRadians(FMath::Lerp(FMath::Lerp(WalkTurn.X + WalkTurn.Y * Late * Moves, RunTurn.X + RunTurn.Y * Late, R), 14.0, InAir));
	const double Inward = FMath::DegreesToRadians(FMath::Lerp(FMath::Lerp(WalkTurn.Z, RunTurn.Z, R), -4.0, InAir));
	const FVector Fingers(FMath::Cos(Rise) * FMath::Cos(Inward), -S * FMath::Cos(Rise) * FMath::Sin(Inward), FMath::Sin(Rise));
	const FVector Palm = FMath::Lerp(FMath::Lerp(FVector(0.05, -0.72, -0.69), FVector(0.0, -0.97, -0.25), R), FVector(0.0, -0.35, -0.94), InAir);
	Goal.Turn = Rig.TurnByFingers(Side, Fingers, Mirror(Palm, Side));
	return Goal;
}

URYFirstPersonHands::FGoal URYFirstPersonHands::CardsGoal() const
{
	// The fingers lie flat behind the cards, across them, and the thumb on their faces
	FGoal Goal;
	Goal.Mode = EMode::Cards;
	Goal.Fingers = ERYHandPose::Cards;
	Goal.Anchor = CardsShoulder;
	Goal.Turn = FRYHandRig::TurnLying(FRYHandRig::Left, Goal.Fingers, CardsFan.GetUnitAxis(EAxis::Z), CardsFan.GetUnitAxis(EAxis::X) * 0.75 + CardsFan.GetUnitAxis(EAxis::Y) * 0.65);
	Goal.Wrist = CardsFan.GetLocation() - Goal.Turn.RotateVector(FRYHandRig::HoldCentre(FRYHandRig::Left, Goal.Fingers));
	return Goal;
}

URYFirstPersonHands::FGoal URYFirstPersonHands::SeatGoal(int32 Side, const FRYSeatGrips& Grips, const FTransform& Eye) const
{
	FGoal Goal;
	Goal.Mode = EMode::Seat;
	const double S = Sign(Side);
	const double Breath = Grips.bBody ? 0.0 : FMath::Sin(Clock * 1.55f + (Side == FRYHandRig::Left ? 0.35f : 0.f));
	auto Way = [&](const FVector& InSeat) { return Eye.InverseTransformVectorNoScale(Grips.Seat.TransformVectorNoScale(InSeat)); };
	// The body sits in its seat, wherever the eyes look; the shoulders go along with the wheel
	Goal.Anchor = Eye.InverseTransformPosition(Grips.Seat.TransformPosition(FVector(-24.0 - S * 9.0 * Grips.Steer, S * 20.0, 83.0 + 0.5 * Breath)));
	Goal.Pole = Way(FVector(-0.15, S * (0.55 + 0.04 * Breath), -0.8)).GetSafeNormal();
	if (Grips.bBody)
	{
		// G-124. G-148: nothing of these hands depends on where he looks: they hold on in the world, the view only turns past them
		Goal.Anchor = Way(Grips.Shoulder[Side]);
		Goal.Pole = Way(Grips.Pole[Side]).GetSafeNormal();
	}
	if (Grips.bArmsOut)
	{
		// G-361: open hands that feel for something to hold on to
		Goal.Fingers = ERYHandPose::Flat;
		Goal.Wrist = Eye.InverseTransformPosition(Grips.FreeAt[Side]);
		Goal.Turn = Rig.TurnByFingers(Side, Way(FVector(0.75, S * 0.62, 0.22)), Way(FVector(0.2, S * 0.1, -0.97)));
		return Goal;
	}
	if (!Grips.bOn[Side])
	{
		Goal.Fingers = ERYHandPose::Relaxed;
		Goal.Turn = Rig.TurnByFingers(Side, Way(FVector(0.95, -S * 0.2, -0.22)), Way(FVector(-0.2, 0.0, -0.97)));
		Goal.Wrist = Eye.InverseTransformPosition(Grips.Free) + Way(FVector(0.0, 0.0, 0.3 * Breath)) - Goal.Turn.RotateVector(FRYHandRig::HoldCentre(Side, ERYHandPose::Flat));
		return Goal;
	}
	Goal.Fingers = FRYHandRig::RoundHandle(Grips.Radius);
	const FVector At = Eye.InverseTransformPosition(Grips.At[Side]);
	const FVector Thumb = Eye.InverseTransformVectorNoScale(Grips.Thumb[Side]).GetSafeNormal();
	const FVector Forearm = Grips.bBody ? Way(Grips.Forearm[Side]) : At - ((Goal.Anchor + At) * 0.5 + Goal.Pole * 14.0);
	const FVector Knuckles = FQuat(Thumb, FMath::DegreesToRadians(1.5 * Breath)).RotateVector(FVector::VectorPlaneProject(Forearm, Thumb));
	Goal.Turn = Rig.TurnOnShaft(Side, Goal.Fingers, Thumb, Knuckles.GetSafeNormal());
	Goal.Wrist = At - Goal.Turn.RotateVector(FRYHandRig::HoldCentre(Side, Goal.Fingers));
	return Goal;
}

URYFirstPersonHands::FGoal URYFirstPersonHands::SwimGoal(int32 Side) const
{
	FGoal Goal;
	Goal.Mode = EMode::Swim;
	Goal.Fingers = ERYHandPose::Flat;
	Goal.Anchor = Mirror(FVector(-20.0, 30.0, -44.0), Side);
	const double S = Sign(Side);
	// One arm reaches forward and pulls down and back while the other comes forward
	const double Phase = Clock * FMath::Lerp(1.6f, 4.2f, Walk) + (Side == FRYHandRig::Left ? UE_PI : 0.f);
	const double Forward = FMath::Cos(Phase), Up = FMath::Sin(Phase);
	Goal.Wrist = FVector(42.0 + 11.0 * Forward, S * (22.0 - 6.0 * Forward), -27.0 - 7.0 * Up) + Lag;
	// The hand is an oar: in line with the forearm, the wrist only gives with the water
	const FVector Forearm = (Goal.Wrist - Goal.Anchor).GetSafeNormal();
	Goal.Turn = Rig.TurnByFingers(Side, Forearm + FVector(0.25, -S * 0.1, -0.30 - 0.22 * Up), FVector(-0.35, S * 0.3, -0.9));
	return Goal;
}

bool URYFirstPersonHands::LooksAwayFrom(const FVector& Into, const FTransform& Eye)
{
	const FVector Look = Eye.GetUnitAxis(EAxis::X).GetSafeNormal2D();
	const FVector Way = Into.GetSafeNormal2D();
	if (!Look.IsNearlyZero() && !Way.IsNearlyZero())
	{
		static const double Leave = FMath::Cos(FMath::DegreesToRadians(75.0));
		static const double Return = FMath::Cos(FMath::DegreesToRadians(65.0));
		bPushAway = FVector::DotProduct(Look, Way) < (bPushAway ? Return : Leave);
	}
	return bPushAway;
}

URYFirstPersonHands::FGoal URYFirstPersonHands::PushGoal(int32 Side, const FRYPushGrip& Push, const FTransform& Eye, float DeltaSeconds)
{
	FHand& Hand = Hands[Side];
	const double S = Sign(Side);
	FGoal Goal;
	Goal.Mode = EMode::Push;
	Goal.Fingers = OverEdge;

	const FVector Rel = Push.Edge[Side] - Eye.GetLocation();
	const bool bNew = Hand.Mode != EMode::Push;
	if (bNew || FVector::DistSquared(Rel, Hand.PushRel) > FMath::Square(7.0)) // the tub is lifted off, or put on again
	{
		Goal.bAgain = !bNew;
		Hand.PushTime = Side == FRYHandRig::Left ? 0.f : -0.045f;
		if (bNew)
		{
			Hand.PushBeam = Push.bTub ? 0.f : 1.f;
			Hand.PushDig = Hand.PushRock = 0.f;
			for (float& Close : Hand.PushClose)
			{
				Close = 0.f;
			}
		}
	}
	Hand.PushRel = Rel;
	Hand.PushTime = FMath::Min(10.f, Hand.PushTime + DeltaSeconds);
	Hand.PushBeam = FMath::FInterpTo(Hand.PushBeam, Push.bTub ? 0.f : 1.f, DeltaSeconds, 14.f);

	const double Ahead = 1.0 - FMath::SmoothStep(0.f, PushReach, Hand.PushTime); // still on the way to the edge
	const double Lift = Push.Lift[Side];
	// Every step presses the one wrist in and lets the other one give
	const float Step = FMath::Sin(Push.Phase + (Side == FRYHandRig::Left ? 0.f : UE_PI)) * Push.Pace * (0.35f + 0.65f * Push.Effort) * (1.f - 0.6f * Push.Loose);
	const float Hard = FMath::SmoothStep(0.6f, 1.f, Push.Effort) * (1.f - Push.Loose);
	const float Shiver = Hard * (FMath::Sin(Clock * 71.f + 2.f * Side) + 0.6f * FMath::Sin(Clock * 97.f + 0.7f * Side));
	Hand.PushDig = FMath::FInterpTo(Hand.PushDig, (1.f - Push.Loose) * FMath::Clamp(Push.Effort + 0.25f * Step, 0.f, 1.f), DeltaSeconds, 9.f);
	Hand.PushRock = -3.f * Step - 1.5f * Hand.PushDig + 0.22f * Shiver;

	for (int32 f = 0; f < FRYHandRig::NumFingers; ++f)
	{
		const float Order = f == 0 ? 5.f : 4.f - f; // the little finger first, the thumb last
		const float Wanted = Hand.PushTime < PushReach * 0.85f + Order * FingerDelay ? 0.f : 1.f - 0.3f * Push.Loose - 0.5f * Push.Lift[Side];
		Hand.PushClose[f] = FMath::FInterpTo(Hand.PushClose[f], Wanted, DeltaSeconds, 20.f);
	}

	const FVector Into = Push.Into.GetSafeNormal();
	const FVector Right = FVector::CrossProduct(FVector::UpVector, Into).GetSafeNormal();
	const FVector Up = FVector::CrossProduct(Into, Right);
	const double Beam = Hand.PushBeam;

	// The whole hand rolls over the edge, so the palm stays on it whatever the wrist does
	const double Rolled = FMath::DegreesToRadians(Hand.PushRock + 14.0 * Ahead + 9.0 * Lift);
	const double Tilt = FMath::DegreesToRadians(FMath::Lerp(OnRim.Tilt, OnBeam.Tilt, Beam)) + Rolled;
	const double Yaw = FMath::DegreesToRadians(PushYaw + 0.25 * Shiver);
	const double Back = -FMath::Lerp(OnRim.Back, OnBeam.Back, Beam), Down = -FMath::Lerp(OnRim.Down, OnBeam.Down, Beam);
	const double Cos = FMath::Cos(Rolled), Sin = FMath::Sin(Rolled);
	const FVector Wrist = Push.Edge[Side] + Into * (Back * Cos + Down * Sin - 5.0 * Ahead - 2.0 * Lift) + Up * (Down * Cos - Back * Sin + 4.5 * Ahead + 3.0 * Lift);
	const FVector Fingers = Into * (FMath::Sin(Tilt) * FMath::Cos(Yaw)) - Right * (S * FMath::Sin(Yaw)) + Up * FMath::Cos(Tilt);
	const FVector Palm = Into * FMath::Cos(Tilt) - Up * FMath::Sin(Tilt);
	Goal.Wrist = Eye.InverseTransformPosition(Wrist);
	Goal.Turn = Rig.TurnByFingers(Side, Eye.InverseTransformVectorNoScale(Fingers), Eye.InverseTransformVectorNoScale(Palm));

	// The body stands behind the cart, wherever the eyes look
	const FVector Shoulder = Into * (-4.0 + 1.5 * Step) + Right * (S * 20.0) - FVector(0.0, 0.0, 25.5 + 2.0 * Push.Effort);
	Goal.Anchor = Eye.InverseTransformVectorNoScale(Shoulder);
	Goal.Pole = Eye.InverseTransformVectorNoScale(Right * (S * 0.85) - Into * 0.1 - FVector(0.0, 0.0, 0.1 + 0.1 * Push.Effort));
	return Goal;
}

URYFirstPersonHands::FGoal URYFirstPersonHands::PointGoal(float DeltaSeconds)
{
	PointNow = FMath::VInterpTo(PointNow, PointTarget, DeltaSeconds, PointSpeed);
	FGoal Goal;
	Goal.Mode = EMode::Point;
	Goal.Fingers = ERYHandPose::Point;
	Goal.Anchor = GestureAnchor;
	// The hands are drawn this small and as much nearer; to them the thing is as much further away
	const FVector Target = View().InverseTransformPosition(PointNow) / FMath::Max(0.1f, EmptyHandScale);
	LayPointer(Rig, Target, PointBeside + FVector(0.0, 0.0, BreathSize * FMath::Sin(Clock * 1.5f)), PointReach, Goal.Wrist, Goal.Turn);
	return Goal;
}

FQuat URYFirstPersonHands::FingerGoal(int32 Side, int32 Index) const
{
	const FHand& Hand = Hands[Side];
	const int32 Finger = Index / 3, Joint = Index % 3;
	if (Hand.Fingers.Pose != OverEdge)
	{
		const FQuat Turn = FRYHandRig::PoseTurn(Side, Hand.Fingers, Index);
		if (Hand.Mode != EMode::Empty || Walk < 0.01f || Finger == 0)
		{
			return Turn;
		}
		// Loose fingers go along with the swinging arm, one after the other
		const double Play = 6.0 * Walk * (1.0 - 0.6 * Run) * FMath::Sin(SwingPhase(Side) - 1.0 - 0.2 * Finger);
		return Turn * FQuat(BendAxis(Side, Index), FMath::DegreesToRadians(Play));
	}
	const double S = Sign(Side);
	const float Close = Hand.PushClose[Finger];
	const FRYHandRig::FSide& Bones1 = Rig.Sides[Side];
	if (Finger == 0)
	{
		auto Thumb = [&](int32 i) { return FMath::DegreesToRadians(FMath::Lerp(OpenThumb[i], FMath::Lerp(OnRim.Thumb[i], OnBeam.Thumb[i], Hand.PushBeam), Close)); };
		return Joint == 0 ? FQuat(Bones1.Palm, S * Thumb(0)) * FQuat(Bones1.Fingers, S * Thumb(1)) : FQuat(BendAxis(Side, Index), Thumb(Joint + 1));
	}
	const int32 f = Finger - 1;
	float Bend = FMath::Lerp(OpenBend[f][Joint], FMath::Lerp(OnRim.Bend[f][Joint], OnBeam.Bend[f][Joint], Hand.PushBeam), Close);
	Bend += DigBend[Joint] * Hand.PushDig * Close * (1.f - Hand.PushBeam) - (Joint == 0 ? Hand.PushRock * Close : 0.f); // the fingers stay where they are while the hand rolls
	const FQuat Turn(BendAxis(Side, Index), FMath::DegreesToRadians(Bend));
	return Joint == 0 ? FQuat(Bones1.Palm, S * FMath::DegreesToRadians(FingerSpread[f])) * Turn : Turn;
}

bool URYFirstPersonHands::FindHeldThing(FHeld& Out)
{
	if (HeldFrame != 0 && GFrameCounter - HeldFrame <= 1)
	{
		Out.InView = HeldInView;
		Out.Half = HeldHalf;
		Out.bRound = bHeldRound;
	}
	else
	{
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
		const FTransform InView = Thing->GetActorTransform().GetRelativeTransform(GetAttachParent()->GetComponentTransform());
		Out.InView = FTransform(InView.GetRotation(), InView.TransformPosition(MeasuredBox.GetCenter()));
		Out.Half = MeasuredBox.GetExtent() * InView.GetScale3D().GetAbs();
		Out.bRound = false;
	}
	if (Out.InView.ContainsNaN() || Out.Half.ContainsNaN())
	{
		return false;
	}
	// Whichever of its axes point up and to the right now
	const FQuat Turn = Out.InView.GetRotation();
	const FVector Axis[3] = { Turn.GetAxisX(), Turn.GetAxisY(), Turn.GetAxisZ() };
	const int32 Up = FMath::Abs(Axis[0].Z) > FMath::Max(FMath::Abs(Axis[1].Z), FMath::Abs(Axis[2].Z)) ? 0 : FMath::Abs(Axis[1].Z) > FMath::Abs(Axis[2].Z) ? 1 : 2;
	int32 Across = (Up + 1) % 3, Ahead = (Up + 2) % 3;
	if (FMath::Abs(Axis[Across].Y) < FMath::Abs(Axis[Ahead].Y))
	{
		Swap(Across, Ahead);
	}
	Out.Half = FVector(Out.Half[Ahead], Out.Half[Across], Out.Half[Up]);
	Out.InView = FTransform(FRotationMatrix::MakeFromZY(Axis[Up] * (Axis[Up].Z < 0.0 ? -1.0 : 1.0), Axis[Across] * (Axis[Across].Y < 0.0 ? -1.0 : 1.0)).ToQuat(), Out.InView.GetLocation());
	return true;
}

// =====================================================================================================================
// Every frame
// =====================================================================================================================

void URYFirstPersonHands::UpdateHands(float DeltaSeconds, bool bOwnView, const FRYToolHold* Tool, const FRYPushGrip* Push, const FRYSeatGrips* Seat)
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
	const bool bCards = CardsFrame != 0 && GFrameCounter - CardsFrame <= 1;
	const bool bFist = !bCards && FistFrame != 0 && GFrameCounter - FistFrame <= 1; // G-100
	bool bSmall[2];
	for (int32 s = 0; s < 2; ++s)
	{
		bSmall[s] = !bCards && !bFist && Small[s].Frame != 0 && GFrameCounter - Small[s].Frame <= 1; // G-126
	}
	const bool bAlone = (bSmall[0] && Small[0].bAlone) || (bSmall[1] && Small[1].bAlone); // G-206
	const bool bNoHands = (P->IsSeated() && !bCards && !bFist && !bSmall[0] && !bSmall[1] && !Seat) || P->IsTased() || P->IsGettingUp() || (P->IsHandsUp() && !bAlone) || P->IsAdminSpectating()
		|| (Tactile && Tactile->GetActiveStation() && !Prop && !bCards && !bAlone);
	FHeld Thing;
	FGoal Goals[2];
	float Scale = EmptyHandScale;
	if (Tool)
	{
		UpdateBody(Dt);
		Goals[0] = ToolGoal(0, *Tool);
		Goals[1] = ToolGoal(1, *Tool);
		if (Tool->bOneHand)
		{
			Goals[FRYHandRig::Left] = EmptyGoal(FRYHandRig::Left);
		}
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
		if (bCards)
		{
			Goals[FRYHandRig::Left] = CardsGoal();
			Goals[FRYHandRig::Right] = EmptyGoal(FRYHandRig::Right);
			Scale = 1.f; // the real size: it touches them
		}
		else if (bFist)
		{
			Goals[FRYHandRig::Left] = EmptyGoal(FRYHandRig::Left);
			Goals[FRYHandRig::Right] = PropGoal(FistInView, FistRadius);
			Scale = FistSize;
			if (bFistSteady)
			{
				Goals[FRYHandRig::Left].Wrist -= Lag;
			}
		}
		else if (bSmall[0] || bSmall[1])
		{
			for (int32 s = 0; s < 2; ++s)
			{
				Goals[s] = bSmall[s] ? SmallGoal(s) : EmptyGoal(s);
				if (bAlone && !bSmall[s])
				{
					Goals[s].Wrist = FVector(-60.0, 40.0 * Sign(s), -30.0); // out of his sight
				}
			}
			Scale = 1.f;
		}
		else if (Seat)
		{
			const FTransform Eye = View();
			Goals[0] = SeatGoal(0, *Seat, Eye);
			Goals[1] = SeatGoal(1, *Seat, Eye);
			Scale = 1.f;
		}
		else if (FishFrame != 0 && GFrameCounter - FishFrame <= 1 && P->GetHeldFloppingFish()) // G-181
		{
			Goals[0] = FishGoal(0);
			Goals[1] = FishGoal(1);
			Scale = 1.f;
		}
		else if (BounceFrame != 0 && GFrameCounter - BounceFrame <= 1) // G-188
		{
			constexpr int32 R = FRYHandRig::Right;
			Goals[FRYHandRig::Left] = EmptyGoal(FRYHandRig::Left);
			FGoal& Goal = Goals[R];
			Goal.Mode = EMode::Bounce;
			Goal.Fingers = ERYHandPose::Flat;
			Goal.Anchor = ShoulderAnchor;
			Goal.Turn = Rig.TurnByPalm(R, BouncePalm, BounceFingers);
			Goal.Wrist = BounceAt - Goal.Turn.RotateVector(FRYHandRig::HoldCentre(R, ERYHandPose::Flat));
			Scale = 1.f;
		}
		else if (FindHeldThing(Thing))
		{
			Goals[0] = BetweenGoal(0, Thing);
			Goals[1] = BetweenGoal(1, Thing);
			Scale = HeldFrame != 0 && GFrameCounter - HeldFrame <= 1 ? HeldSize : 1.f;
		}
		else if (PointFrame != 0 && GFrameCounter - PointFrame <= 1 && !Push && !Prop) // G-210: only a hand that has nothing else to do
		{
			Goals[FRYHandRig::Left] = EmptyGoal(FRYHandRig::Left);
			Goals[FRYHandRig::Right] = PointGoal(Dt);
		}
		else
		{
			const UCharacterMovementComponent* Move = P->GetCharacterMovement();
			const bool bSwim = Move && Move->IsSwimming();
			const FTransform Eye = Push ? View() : FTransform::Identity;
			const bool bOnCart = Push && !bSwim && !Prop && !LooksAwayFrom(Push->Into, Eye);
			for (int32 s = 0; s < 2; ++s)
			{
				Goals[s] = bOnCart ? PushGoal(s, *Push, Eye, Dt) : bSwim ? SwimGoal(s) : EmptyGoal(s);
			}
			if (bOnCart)
			{
				Scale = 1.f; // the real size: they touch it
			}
			if (Prop)
			{
				Goals[FRYHandRig::Right] = PropGoal(Prop->GetRelativeTransform(), 1.6f); // it hangs on the camera
				Scale = 1.f;
			}
		}
	}

	SetHandScale(Scale);
	FVector Anchors[2];
	for (int32 s = 0; s < 2; ++s)
	{
		if (Goals[s].Pole.IsZero())
		{
			Goals[s].Pole = Mirror(ElbowPole, s);
		}
		ApplyGoal(s, Goals[s], Dt);
		SetPose(Hands[s], ApplySlap(s, ApplyGesture(s, Goals[s].Fingers, Dt)));
		BlendFingers(s, Dt);
		// The arm of a reaching hand comes from further back: seen along the forearm, with the fingers beyond it instead of behind it
		const FVector Reaching = Hands[s].Gesture == ERYHandGesture::Punch ? PunchAnchor : GestureAnchor;
		Anchors[s] = FMath::Lerp(Hands[s].ArmAnchor, Mirror(Reaching, s), static_cast<double>(Hands[s].GestureWeight));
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
	Walk = FMath::FInterpTo(Walk, WantedWalk, DeltaSeconds, 6.f);
	Run = FMath::FInterpTo(Run, WantedRun, DeltaSeconds, 6.f);
	Air = FMath::FInterpTo(Air, bInAir ? 1.f : 0.f, DeltaSeconds, bInAir ? 7.f : 10.f);
	Clock = FMath::Fmod(Clock + DeltaSeconds, 1000.f * UE_TWO_PI);
	if (!bInAir)
	{
		UpdateStride(Speed, DeltaSeconds);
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

void URYFirstPersonHands::UpdateStride(float Speed, float DeltaSeconds)
{
	const USkeletalMeshComponent* Body = Prisoner()->GetMesh();
	const URYCharacterAnimInstance* Legs = Body ? Cast<URYCharacterAnimInstance>(Body->GetAnimInstance()) : nullptr;
	const float Usual = static_cast<float>(FMath::Lerp(StrideLength.X, StrideLength.Y, static_cast<double>(Run)));
	StepWay += Speed * DeltaSeconds;
	if (Legs && Legs->GetFootPlantCount() != LastPlants)
	{
		LastPlants = Legs->GetFootPlantCount();
		if (StepWay > 0.2f * Usual)
		{
			// An arm is furthest ahead when a foot comes down
			const float Measured = FMath::Clamp(2.f * StepWay, 0.6f * Usual, 1.6f * Usual);
			Stride = Stride > 0.f ? FMath::Lerp(Stride, Measured, 0.5f) : Measured;
			StrideFix = UE_HALF_PI - StridePhase;
			StrideFix -= UE_PI * FMath::RoundToFloat(StrideFix / UE_PI);
		}
		StepWay = 0.f;
	}
	else if (StepWay > 1.2f * Usual)
	{
		Stride = 0.f; // no feet to follow
	}
	const float Fix = StrideFix * FMath::Min(1.f, 7.f * DeltaSeconds);
	StrideFix -= Fix;
	StridePhase = FMath::Fmod(StridePhase + Fix + Speed * DeltaSeconds * UE_TWO_PI / FMath::Max(20.f, Stride > 0.f ? Stride : Usual) + UE_TWO_PI, UE_TWO_PI);
}

void URYFirstPersonHands::ApplyGoal(int32 Side, const FGoal& Goal, float DeltaSeconds)
{
	FHand& Hand = Hands[Side];
	if (Hand.Mode == EMode::Hidden)
	{
		// Comes up from below
		Hand.OffPos = FVector(-6.0, 0.0, -24.0);
		Hand.OffPosSpeed = Hand.OffTurn = Hand.OffTurnSpeed = FVector::ZeroVector;
		Hand.ArmAnchorOff = Hand.ArmPoleOff = FVector::ZeroVector;
		Hand.Mode = Goal.Mode;
		Hand.Fingers = Goal.Fingers;
		Hand.PoseTime = 10.f;
		for (int32 i = 0; i < FRYHandRig::NumTurns; ++i)
		{
			Hand.From[i] = Hand.Now[i] = FingerGoal(Side, i);
		}
	}
	else if (Hand.Mode != Goal.Mode || Hand.bFromHere || Goal.bAgain)
	{
		Hand.OffPos = (Hand.bFromHere ? Hand.Pos : Hand.BasePos) - Goal.Wrist;
		Hand.OffTurn = ShortestTurn(Hand.bFromHere ? Hand.Turn : Hand.BaseTurn, Goal.Turn);
		Hand.OffPosSpeed = Hand.OffTurnSpeed = FVector::ZeroVector;
		if (Hand.Mode != Goal.Mode)
		{
			Hand.ArmAnchorOff = Hand.ArmAnchor - Goal.Anchor;
			Hand.ArmPoleOff = Hand.ArmPole - Goal.Pole;
		}
	}
	Hand.bFromHere = false;
	Hand.Mode = Goal.Mode;
	const float Rate = Goal.Mode == EMode::Push ? SettleRate * 1.5f : SettleRate; // there before the fingers close
	Settle(Hand.OffPos, Hand.OffPosSpeed, Rate, DeltaSeconds);
	Settle(Hand.OffTurn, Hand.OffTurnSpeed, Rate, DeltaSeconds);
	Hand.BasePos = Goal.Wrist + Hand.OffPos;
	Hand.BaseTurn = (FQuat::MakeFromRotationVector(Hand.OffTurn) * Goal.Turn).GetNormalized();
	Hand.Pos = Hand.BasePos;
	Hand.Turn = Hand.BaseTurn;
	const double Fades = FMath::Exp(-10.0 * DeltaSeconds);
	Hand.ArmAnchorOff *= Fades;
	Hand.ArmPoleOff *= Fades;
	Hand.ArmAnchor = Goal.Anchor + Hand.ArmAnchorOff;
	Hand.ArmPole = Goal.Pole + Hand.ArmPoleOff;
}

FRYFingers URYFirstPersonHands::ApplyGesture(int32 Side, const FRYFingers& Fingers, float DeltaSeconds)
{
	FHand& Hand = Hands[Side];
	Hand.GestureWeight = 0.f;
	if (Hand.Gesture == ERYHandGesture::None)
	{
		return Fingers;
	}
	const FGestureShape& Shape = ShapeOf(Hand.Gesture);
	Hand.GestureTime += DeltaSeconds;
	const float T = Hand.GestureTime;
	if (T >= Shape.Reach + Shape.Hold + Shape.Back)
	{
		Hand.Gesture = ERYHandGesture::None;
		return Fingers;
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
	case ERYHandGesture::Punch:
	{
		// The knuckles touch it, not the middle of the fist; hand and forearm are one straight line, the thumb's side a little up
		Target += Mirror(FVector(0.0, 5.0, -7.0), Side) - Way * 11.0;
		const FVector Forearm = (Target - Mirror(PunchAnchor, Side)).GetSafeNormal();
		Turn = Rig.TurnByFingers(Side, Forearm, Mirror(FVector(0.0, -0.42, -0.9), Side));
		break;
	}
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
	return T < Shape.Reach + Shape.Hold + Shape.Back * 0.45f ? FRYFingers(Shape.Shut) : Fingers;
}

void URYFirstPersonHands::SetPose(FHand& Hand, const FRYFingers& Fingers)
{
	if (!Hand.Fingers.IsSameKind(Fingers))
	{
		Hand.PoseTime = 0.f;
		for (int32 i = 0; i < FRYHandRig::NumTurns; ++i)
		{
			Hand.From[i] = Hand.Now[i];
		}
	}
	Hand.Fingers = Fingers;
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
			Hand.Now[i] = Alpha > 0.999f ? FingerGoal(Side, i) : FQuat::Slerp(Hand.From[i], FingerGoal(Side, i), Alpha).GetNormalized();
		}
	}
}

void URYFirstPersonHands::WriteBones(const FVector (&Anchors)[2])
{
	if (const UCameraComponent* Camera = Cast<UCameraComponent>(GetAttachParent()))
	{
		// A little more than he sees, for a shake of the view
		const UGameViewportClient* Client = GetWorld()->GetGameViewport();
		const FIntPoint Screen = Client && Client->Viewport ? Client->Viewport->GetSizeXY() : FIntPoint::ZeroValue;
		Rig.ViewWide = 1.05 * FMath::Tan(FMath::DegreesToRadians(0.5 * Camera->FieldOfView));
		Rig.ViewHigh = Rig.ViewWide * (Screen.GetMin() > 0 ? static_cast<double>(Screen.Y) / Screen.X : 0.5625);
	}
	const FQuat ToBody = BodyInView.Inverse();
	for (int32 s = 0; s < 2; ++s)
	{
		const FHand& Hand = Hands[s];
		const FRYHandRig::FSide& Side = Rig.Sides[s];
		const FRYHandRig::FArm InView = Rig.LayArm(s, Hand.Pos, Hand.Turn.RotateVector(Side.Fingers), Anchors[s], Hand.ArmPole);
		FRYHandRig::FArm Arm;
		Arm.Shoulder = ToBody.RotateVector(InView.Shoulder);
		Arm.Elbow = ToBody.RotateVector(InView.Elbow);
		const FVector Wrist = ToBody.RotateVector(Hand.Pos);
		const FQuat Turn = ToBody * Hand.Turn;
		Rig.PoseArm(s, Arm, Wrist, Turn, Bones);
		Rig.PoseHand(s, Hand.Now, Turn, Wrist, Bones);

		// Only the bones of the arm move; each one is stored against its parent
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
	if (Sleeve)
	{
		Sleeve->Follow(*this); // G-161
	}
}
