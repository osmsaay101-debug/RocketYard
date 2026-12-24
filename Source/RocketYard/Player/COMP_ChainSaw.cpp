#include "Player/COMP_ChainSaw.h"
#include "Camera/CameraComponent.h"
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_PrisonerTools.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileFX.h"
#include "UObject/ConstructorHelpers.h"

namespace RYChainSaw
{
	// The saw's own space (the right fist is its origin), as Tools/Blender/build_chain_saw_g84.py makes it
	constexpr double WheelX = 24.0;     // the chain runs round this wheel in the housing ..
	constexpr double NoseX = 72.4;      // .. and round the bar's nose
	constexpr double ChainRadius = 3.95;
	constexpr int32 Links = 26;
	constexpr double Straight = NoseX - WheelX;
	constexpr double Around = UE_DOUBLE_PI * ChainRadius;
	constexpr double LinkLong = 2.0 * (Straight + Around) / Links;
	constexpr double BarFree = 38.0;    // so much of the saw stays outside of the bark: the housing and a piece of the bar
	constexpr double CutRoll = 82.0;    // tipped to the left by this much

	constexpr float SawEvery = 0.1f;       // the server's rhythm
	constexpr double GripAhead = 44.0;  // the right fist this far in front of the body, as in the body's clip
	constexpr float StandOff = 82.f;    // both arms reach from this far to the bark: he steps up to the tree ..
	constexpr float TooNear = 72.f;     // .. and back from it
	constexpr float StepFrom = 240.f;
	constexpr float EyesOverCut = 34.f;
	constexpr float ChainSpeed = 95.f;  // cm/s: as fast as the eye can still see it run the right way; the blur does the rest
	constexpr int32 OwnChips = 72;
	constexpr int32 OtherChips = 36;

	/** The place of a piece of chain that has come S cm round from the wheel's top */
	FTransform OnPath(double S)
	{
		if (S < Straight)
		{
			return FTransform(FVector(WheelX + S, 0.0, ChainRadius));
		}
		S -= Straight;
		if (S < Around)
		{
			const double A = S / ChainRadius;
			return FTransform(FRotator(-FMath::RadiansToDegrees(A), 0.0, 0.0), FVector(NoseX + ChainRadius * FMath::Sin(A), 0.0, ChainRadius * FMath::Cos(A)));
		}
		S -= Around;
		if (S < Straight)
		{
			return FTransform(FRotator(180.0, 0.0, 0.0), FVector(NoseX - S, 0.0, -ChainRadius));
		}
		const double A = (S - Straight) / ChainRadius;
		return FTransform(FRotator(180.0 - FMath::RadiansToDegrees(A), 0.0, 0.0), FVector(WheelX - ChainRadius * FMath::Sin(A), 0.0, -ChainRadius * FMath::Cos(A)));
	}
}

using namespace RYChainSaw;

UCOMP_ChainSaw::UCOMP_ChainSaw()
{
	static ConstructorHelpers::FObjectFinder<UStaticMesh> BodyFinder(TEXT("/Game/Art/Tools/ChainSaw/SM_ChainSaw.SM_ChainSaw"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> BarFinder(TEXT("/Game/Art/Tools/ChainSaw/SM_ChainSaw_Bar.SM_ChainSaw_Bar"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> LinkFinder(TEXT("/Game/Art/Tools/ChainSaw/SM_ChainSaw_Link.SM_ChainSaw_Link"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> BlurFinder(TEXT("/Game/Art/Tools/ChainSaw/SM_ChainSaw_Blur.SM_ChainSaw_Blur"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> ChipFinder(TEXT("/Game/Art/Tools/ChainSaw/SM_ChainSaw_Chip.SM_ChainSaw_Chip"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> SprayFinder(TEXT("/Game/Art/Tools/ChainSaw/SM_ChainSaw_Spray.SM_ChainSaw_Spray"));
	static ConstructorHelpers::FObjectFinder<USoundBase> FreeFinder(TEXT("/Game/Audio/Player/SFX_ChainSaw_Free_Loop.SFX_ChainSaw_Free_Loop"));
	static ConstructorHelpers::FObjectFinder<USoundBase> CutFinder(TEXT("/Game/Audio/Player/SFX_ChainSaw_Cut_Loop.SFX_ChainSaw_Cut_Loop"));
	static ConstructorHelpers::FObjectFinder<USoundBase> StartFinder(TEXT("/Game/Audio/Player/SFX_ChainSaw_Start.SFX_ChainSaw_Start"));
	static ConstructorHelpers::FObjectFinder<USoundBase> StopFinder(TEXT("/Game/Audio/Player/SFX_ChainSaw_Stop.SFX_ChainSaw_Stop"));
	BodyMesh = BodyFinder.Object;
	BarMesh = BarFinder.Object;
	LinkMesh = LinkFinder.Object;
	BlurMesh = BlurFinder.Object;
	ChipMesh = ChipFinder.Object;
	SprayMesh = SprayFinder.Object;
	MotorLoop = FreeFinder.Object;
	LoadLoop = CutFinder.Object;
	StartSound = StartFinder.Object;
	StopSound = StopFinder.Object;
	WarmUp = 0.3f;
	RunDown = 0.7f;
}

bool UCOMP_ChainSaw::IsOwned() const
{
	return Prisoner()->GetStashComponent() && Prisoner()->GetStashComponent()->HasChainSaw();
}

AChoppableTree* UCOMP_ChainSaw::TreeAhead(FHitResult& OutHit) const
{
	AChoppableTree* Ahead = Look(OutHit) ? Cast<AChoppableTree>(OutHit.GetActor()) : nullptr;
	return Ahead && Ahead->TreeState == ETreeState::Standing ? Ahead : nullptr;
}

void UCOMP_ChainSaw::Work(double Now)
{
	FHitResult Hit;
	AChoppableTree* Ahead = TreeAhead(Hit);
	if (!Ahead || !Ahead->IsInSawReach(Prisoner(), Hit.ImpactPoint))
	{
		NextStep = Now + 0.05;
		return;
	}
	Ahead->ApplySawCut(Prisoner(), Hit.ImpactPoint, SawEvery);
	// Kept in step with the clock, so a slow frame costs nothing
	NextStep = FMath::Max(Now, NextStep + SawEvery / Prisoner()->GetToolsComponent()->GetSwingPace());
}

// =====================================================================================================================
// Looks and sound, on every machine for itself
// =====================================================================================================================

void UCOMP_ChainSaw::MakeParts()
{
	Super::MakeParts();
	ACH_Prisoner* Me = Prisoner();
	auto Many = [&](UStaticMesh* Mesh, USceneComponent* On)
	{
		UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(Me, NAME_None, RF_Transient);
		C->SetStaticMesh(Mesh);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCastShadow(false);
		C->SetupAttachment(On);
		return C;
	};
	Bar = AddPart(BarMesh, FTransform::Identity);
	Chain = Many(LinkMesh, Me->EquippedToolMesh);
	Chain->RegisterComponent();
	AddPart(Chain);
	LinkPlaces.SetNum(Links);
	for (int32 i = 0; i < Links; ++i)
	{
		LinkPlaces[i] = OnPath(i * LinkLong);
	}
	Chain->AddInstances(LinkPlaces, false, false);
	if (BarMesh && LinkMesh)
	{
		SteelLook = Bar->CreateDynamicMaterialInstance(0);
		Chain->SetMaterial(0, SteelLook);
	}
	Blur = AddPart(BlurMesh, FTransform::Identity, false);
	Blur->SetVisibility(false);
	BlurLook = BlurMesh ? Blur->CreateDynamicMaterialInstance(0) : nullptr;
	Spray = AddPart(SprayMesh, FTransform::Identity, false);
	Spray->SetVisibility(false);
	SprayLook = SprayMesh ? Spray->CreateDynamicMaterialInstance(0) : nullptr;

	Chips = Many(ChipMesh, Me->GetRootComponent());
	Chips->SetUsingAbsoluteLocation(true);
	Chips->SetUsingAbsoluteRotation(true);
	Chips->SetUsingAbsoluteScale(true);
	Chips->SetVisibility(false);
	Chips->RegisterComponent();
	Chips->SetWorldTransform(FTransform::Identity);
}

void UCOMP_ChainSaw::ShowParts(bool bShow)
{
	const bool bWasShown = bShown;
	Super::ShowParts(bShow);
	if (bWasShown && !bShown)
	{
		Blur->SetVisibility(false);
		Spray->SetVisibility(false);
		Chips->SetVisibility(false);
		bChipsShown = false;
		Flying.Reset();
	}
}

void UCOMP_ChainSaw::StepUp(const AChoppableTree& To)
{
	ACH_Prisoner* Me = Prisoner();
	const FVector Way = To.GetActorLocation() - Me->GetActorLocation();
	const float Far = static_cast<float>(Way.Size2D()) - Cut.Radius;
	// What the keys alone asked for: he walks where he wants, the saw only helps who stands still ..
	const bool bKeys = (Me->GetLastMovementInputVector() - Stepped).SizeSquared2D() > 0.01;
	float Pace = 0.f;
	if (Far > StandOff && Far < StepFrom && !bKeys)
	{
		Pace = FMath::GetMappedRangeValueClamped(FVector2f(0.f, 40.f), FVector2f(0.35f, 0.8f), Far - StandOff);
	}
	else if (Far < TooNear)
	{
		Pace = -FMath::GetMappedRangeValueClamped(FVector2f(0.f, 25.f), FVector2f(0.3f, 1.8f), TooNear - Far); // .. but it needs its room, also against the forward key
	}
	Stepped = Way.GetSafeNormal2D() * Pace;
	if (Pace != 0.f)
	{
		Me->AddMovementInput(Stepped);
	}
}

void UCOMP_ChainSaw::UpdateCut(float DeltaSeconds)
{
	ACH_Prisoner* Me = Prisoner();
	const bool bOwn = Me->IsLocallyControlled();
	if (!IsOn())
	{
		Tree.Reset();
		Stepped = FVector::ZeroVector;
	}
	else if (bOwn || Clock >= NextLook)
	{
		NextLook = Clock + 0.1;
		FHitResult Hit;
		AChoppableTree* Ahead = TreeAhead(Hit);
		Tree = Ahead && Ahead->IsInSawReach(Me, Hit.ImpactPoint) ? Ahead : nullptr;
		if (Ahead)
		{
			AimedAt = Hit.ImpactPoint;
			if (bOwn && GetWorld()->IsGameWorld())
			{
				StepUp(*Ahead);
			}
		}
		else
		{
			Stepped = FVector::ZeroVector;
		}
	}
	FRYSawCut Now;
	bInWood = Tree.IsValid() && Spin > 0.7f && Tree->GetSawCut(Me, AimedAt, Now);
	if (bInWood)
	{
		if (InCut <= 0.f)
		{
			ShownDepth = 0.f;
			Cut = Now;
		}
		// The first cut finds out where the trunk really stands at that height: the saw follows without a jump
		const float A = 1.f - FMath::Exp(-14.f * DeltaSeconds);
		Cut.Middle = FMath::Lerp(Cut.Middle, Now.Middle, static_cast<double>(A));
		Cut.Radius = FMath::Lerp(Cut.Radius, Now.Radius, A);
		Cut.Into = FMath::Lerp(Cut.Into, Now.Into, static_cast<double>(A)).GetSafeNormal2D(UE_SMALL_NUMBER, Now.Into);
		Cut.Depth = Now.Depth;
	}
	ShownDepth = FMath::FInterpTo(ShownDepth, Cut.Depth, DeltaSeconds, 9.f);
	InCut = FMath::FInterpConstantTo(InCut, bInWood ? 1.f : 0.f, DeltaSeconds, bInWood ? 6.f : 4.5f);
	Tip = FMath::FInterpConstantTo(Tip, IsOn() ? 1.f : 0.f, DeltaSeconds, 4.f);

	// His own eyes go down with the body that bends over the saw, so he sees the cut also when he looks straight ahead
	const FVector Eye = Me->FirstPersonCamera->GetComponentLocation() - EyeLean;
	const float Down = bOwn ? FMath::Clamp(static_cast<float>(Eye.Z - Cut.Middle.Z) - EyesOverCut, 0.f, 30.f) : 0.f;
	EyeLean = FVector(0.0, 0.0, -Down * FMath::SmoothStep(0.f, 1.f, InCut));
}

double UCOMP_ChainSaw::BarMiddle() const
{
	// A thick trunk takes more of the bar than a thin one, the housing never goes into the bark
	return FMath::Min(BarFree + Cut.Radius, NoseX);
}

FTransform UCOMP_ChainSaw::PlaceInCut() const
{
	const double Middle = BarMiddle();
	const FVector Into = Cut.Into;
	const FVector Right = FVector::UpVector ^ Into;
	// He pushes the bar in as the cut deepens, somewhat less than it does: his arms are short and the wood hides the rest
	const FVector Front = Cut.Middle - Into * (Cut.Radius - (0.65 * ShownDepth - ChainRadius));
	// Near the trunk the saw lies across, further off the nose points into it: so the fist stays before the body
	const double Far = (Front - Prisoner()->GetActorLocation()) | Into;
	const double Turn = FMath::Acos(FMath::Clamp((Far - GripAhead) / Middle, 0.71, 0.93))
		+ FMath::DegreesToRadians(2.4 * Load * FMath::Sin(Clock * 8.f)); // he works the bar through
	const FVector Nose = Into * FMath::Cos(Turn) - Right * FMath::Sin(Turn);
	const double Roll = FMath::DegreesToRadians(CutRoll);
	const FVector Top = (Nose ^ FVector::UpVector) * FMath::Sin(Roll) + FVector::UpVector * FMath::Cos(Roll);
	const FVector Shiver = URYTactileFX::Tremor(Clock * 1.9f, 0.22f * Spin + 0.25f * Tug, 4.f);
	return FTransform(FRotationMatrix::MakeFromXZ(Nose, Top).ToQuat(), Front - Nose * Middle + Shiver);
}

bool UCOMP_ChainSaw::GetPlaceInCut(FTransform& OutSaw) const
{
	if (!bInWood)
	{
		return false;
	}
	OutSaw = PlaceInCut();
	return true;
}

FTransform UCOMP_ChainSaw::GetViewPose(const FVector& Loc, const FRotator& Rot, float Scale) const
{
	const FTransform Free = Super::GetViewPose(Loc, Rot, Scale);
	if (InCut <= 0.f)
	{
		return Free;
	}
	// Drawn at half its size and at half the distance it looks the same as the real one in the real cut
	const FTransform Eye(Prisoner()->FirstPersonCamera->GetComponentQuat(), Prisoner()->FirstPersonCamera->GetComponentLocation());
	const FTransform Saw = PlaceInCut();
	const FTransform InView = FTransform(Saw.GetRotation(), Eye.GetLocation() + (Saw.GetLocation() - Eye.GetLocation()) * Scale).GetRelativeTransform(Eye);
	const float A = FMath::SmoothStep(0.f, 1.f, InCut);
	return FTransform(FQuat::Slerp(Free.GetRotation(), InView.GetRotation(), A), FMath::Lerp(Free.GetLocation(), InView.GetLocation(), static_cast<double>(A)), FVector(Scale));
}

void UCOMP_ChainSaw::AddViewMotion(FVector& Move, FRotator& Turn) const
{
	Super::AddViewMotion(Move, Turn);
	const float A = FMath::SmoothStep(0.f, 1.f, Tip);
	Move += FVector(2.0, -3.0, 3.0) * A;
	Turn += FRotator(-8.f, 15.f, -50.f) * A;
}

void UCOMP_ChainSaw::UpdateFeel(float DeltaSeconds)
{
	Super::UpdateFeel(DeltaSeconds);
	UpdateCut(DeltaSeconds);
	ACH_Prisoner* Me = Prisoner();
	const bool bCuts = bInWood && Spin > 0.8f;
	Load = FMath::FInterpTo(Load, bCuts ? 1.f : 0.f, DeltaSeconds, bCuts ? 11.f : 6.f);
	Tug = FMath::FInterpTo(Tug, 0.f, DeltaSeconds, 12.f);
	if (bCuts && Clock >= NextShake)
	{
		// The teeth catch now and then; the tree trembles with it and loses leaves
		NextShake = Clock + FMath::FRandRange(0.07f, 0.2f);
		Tug = FMath::FRandRange(0.35f, 1.f);
		const bool bLeaves = Clock >= NextLeaves && GetWorld()->IsGameWorld();
		if (bLeaves)
		{
			NextLeaves = Clock + 0.28;
		}
		Tree->ShakeFromSaw(Cut.Into, Tug, bLeaves);
	}
	if (Me->IsLocallyControlled() && Spin > 0.05f)
	{
		URYTactileFX::CameraTremor(Me, Spin * (0.04f + 0.13f * Load));
	}
	if (bShown)
	{
		MoveChain(DeltaSeconds);
	}
}

void UCOMP_ChainSaw::MoveChain(float DeltaSeconds)
{
	const bool bBlur = Spin > 0.12f;
	Blur->SetVisibility(bBlur);
	if (Spin <= 0.f)
	{
		return;
	}
	ChainAt = FMath::Fmod(ChainAt + DeltaSeconds * Spin * ChainSpeed * (1.f - 0.25f * Load), static_cast<float>(LinkLong) * Links);
	for (int32 i = 0; i < Links; ++i)
	{
		LinkPlaces[i] = OnPath(FMath::Fmod(i * LinkLong + ChainAt, LinkLong * Links));
	}
	Chain->BatchUpdateInstancesTransforms(0, LinkPlaces, false, true, true);
	if (bBlur && BlurLook)
	{
		BlurLook->SetScalarParameterValue(TEXT("Shift"), 2.7f * ChainAt / static_cast<float>(LinkLong));
		BlurLook->SetScalarParameterValue(TEXT("Strength"), 0.8f * Spin * Spin);
	}
}

void UCOMP_ChainSaw::UpdateSeen(float DeltaSeconds, const FTransform& Machine)
{
	// Own view: the small saw never reaches the trunk, so what would be in the wood is left out of the picture
	const double Size = Machine.GetScale3D().GetAbsMax();
	const bool bOwnView = Prisoner()->IsLocallyControlled() && Size < 0.9;
	const float Hidden = bOwnView && InCut > 0.35f ? Cut.Radius * static_cast<float>(Size) : 0.f;
	if (Hidden > 0.f || HiddenNow > 0.f)
	{
		HiddenNow = Hidden;
		const FVector Eye = Prisoner()->FirstPersonCamera->GetComponentLocation();
		const FVector Trunk = Eye + (Cut.Middle - Eye) * Size;
		for (UMaterialInstanceDynamic* M : { SteelLook.Get(), BlurLook.Get() })
		{
			if (M)
			{
				M->SetVectorParameterValue(TEXT("Trunk"), FLinearColor(Trunk));
				M->SetScalarParameterValue(TEXT("TrunkRadius"), Hidden);
			}
		}
	}
	UpdateDust(DeltaSeconds);
}

void UCOMP_ChainSaw::UpdateDust(float DeltaSeconds)
{
	const bool bDust = Load > 0.05f;
	Spray->SetVisibility(bDust);
	if (!bDust && Flying.Num() == 0)
	{
		return;
	}
	ACH_Prisoner* Me = Prisoner();

	// The lower run of the chain pulls the dust out of the cut on the housing's side
	const FTransform Saw = PlaceInCut();
	const FVector Nose = Saw.GetUnitAxis(EAxis::X);
	const FVector Front = Saw.GetLocation() + Nose * BarMiddle();
	const FVector P = (Front - Cut.Middle) * FVector(1.0, 1.0, 0.0);
	const double B = P | -Nose;
	const FVector Exit = Front - Nose * (-B + FMath::Sqrt(FMath::Max(1.0, B * B - P.SizeSquared() + FMath::Square(Cut.Radius)))) + Cut.Into * ChainRadius;
	// past his right hand, where he sees it, not at his knees
	const FVector Out = ((FVector::UpVector ^ Cut.Into) * 0.9 - Cut.Into * 0.28 - FVector::UpVector * 0.2).GetSafeNormal();
	if (bDust)
	{
		Spray->SetWorldTransform(FTransform(FRotationMatrix::MakeFromXZ(Out, FVector::UpVector).ToQuat(), Exit, FVector(0.85 + 0.25 * Tug, 1.35, 1.35)));
		if (SprayLook)
		{
			SprayLook->SetScalarParameterValue(TEXT("Strength"), Load * (0.75f + 0.25f * Tug));
		}
	}

	if (Flying.Num() == 0)
	{
		Flying.SetNum(Me->IsLocallyControlled() ? OwnChips : OtherChips);
		ChipPlaces.SetNum(Flying.Num());
		for (FTransform& Place : ChipPlaces)
		{
			Place = FTransform(FQuat::Identity, Exit, FVector::ZeroVector);
		}
		if (Chips->GetInstanceCount() != Flying.Num())
		{
			Chips->ClearInstances();
			Chips->AddInstances(ChipPlaces, false, true);
		}
	}
	ChipsDue += bDust ? DeltaSeconds * Load * Flying.Num() * (0.9f + 0.5f * Tug) : 0.f;
	for (; ChipsDue >= 1.f; ChipsDue -= 1.f)
	{
		FChip& C = Flying[NextChip];
		NextChip = (NextChip + 1) % Flying.Num();
		C.At = Exit + FMath::VRand() * 1.5;
		C.Speed = FMath::VRandCone(Out, 0.34f) * FMath::FRandRange(150.f, 430.f) + FVector(0.0, 0.0, FMath::FRandRange(0.f, 130.f));
		C.Age = 0.f;
		C.Life = FMath::FRandRange(0.7f, 1.1f);
		C.Size = 0.45f + 0.85f * FMath::Square(FMath::FRand());
		C.Turn = FMath::FRandRange(0.f, 360.f);
	}
	const double Ground = Me->GetActorLocation().Z - Me->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + 1.0;
	bool bAny = false;
	for (int32 i = 0; i < Flying.Num(); ++i)
	{
		FChip& C = Flying[i];
		if (C.Life <= 0.f)
		{
			continue;
		}
		C.Age += DeltaSeconds;
		if (C.Age >= C.Life)
		{
			C.Life = 0.f;
			ChipPlaces[i].SetScale3D(FVector::ZeroVector);
			continue;
		}
		bAny = true;
		C.Speed += FVector(0.0, 0.0, -980.0 * DeltaSeconds);
		C.Speed *= FMath::Exp(-1.6 * DeltaSeconds);
		C.At += C.Speed * DeltaSeconds;
		if (C.At.Z < Ground)
		{
			C.At.Z = Ground; // it stays where it fell until its time is up
			C.Speed = FVector::ZeroVector;
		}
		else
		{
			C.Turn += 700.f * DeltaSeconds;
		}
		const double Grow = FMath::Min(1.0, (C.Life - C.Age) * 6.0);
		ChipPlaces[i] = FTransform(FRotator(C.Turn, C.Turn * 1.7f + 40.f * i, 25.f * i), C.At, FVector(C.Size * Grow));
	}
	Chips->BatchUpdateInstancesTransforms(0, ChipPlaces, true, true, true);
	if (bAny != bChipsShown)
	{
		bChipsShown = bAny;
		Chips->SetVisibility(bAny);
	}
	if (!bAny && !bDust)
	{
		Flying.Reset();
		ChipsDue = 0.f;
	}
}

void UCOMP_ChainSaw::TuneSound()
{
	// In the wood the motor labours, deeper and deeper; out of it the chain sings again
	Motor->SetPitchMultiplier(0.66f + 0.38f * Spin - 0.15f * Load - 0.05f * Tug * Load);
	Motor->SetVolumeMultiplier(0.42f + 0.08f * Load);
	LoadSound->SetVolumeMultiplier(FMath::Max(0.001f, 0.6f * Load * (0.85f + 0.15f * Tug)));
	LoadSound->SetPitchMultiplier(0.95f + 0.08f * Tug);
}

void UCOMP_ChainSaw::Debug_Own()
{
	Prisoner()->GetStashComponent()->bHasChainSaw = true;
}

FString UCOMP_ChainSaw::Debug_Say() const
{
	return FString::Printf(TEXT("tree %s in wood %d/%.2f depth %.1f of %.1f trunk %.1f at %s"), *GetNameSafe(Tree.Get()), bInWood, InCut, ShownDepth, Cut.Depth, Cut.Radius, *Cut.Middle.ToCompactString());
}

FString UCOMP_ChainSaw::Debug_Fell(AChoppableTree* Target)
{
	if (!Target || GetWorld()->IsGameWorld())
	{
		return FString();
	}
	// The server's own steps, on a clock of this call: 60 frames a second
	Debug_Own();
	Prisoner()->GetToolsComponent()->Debug_Equip(ToolSlot);
	bRunning = true;
	NextStep = WarmUp;
	double Now = 0.0;
	double Cost = 0.0, Worst = 0.0;
	while (Now < 20.0 && Target->TreeState == ETreeState::Standing)
	{
		Now += 1.0 / 60.0;
		if (Now >= NextStep)
		{
			const double Start = FPlatformTime::Seconds();
			Work(Now);
			const double Took = (FPlatformTime::Seconds() - Start) * 1000.0;
			Cost += Took;
			Worst = FMath::Max(Worst, Took);
		}
	}
	bRunning = false;
	return FString::Printf(TEXT("%s after %.2f s, %d logs, %.1f ms in all, worst step %.2f ms"), Target->TreeState == ETreeState::Standing ? TEXT("STILL STANDS") : TEXT("falls"), Now, Target->CountLogs(), Cost, Worst);
}
