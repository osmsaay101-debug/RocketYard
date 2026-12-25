#include "Player/COMP_SoilVacuum.h"
#include "Components/AudioComponent.h"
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
#include "WorkStations/DailyCave.h"

namespace RYSoilVacuum
{
	// The machine's own space (the right fist is its origin), as Tools/Blender/build_soil_vacuum_g83.py makes it
	const FVector Mouth(66.0, 0.0, 3.0);
	const FVector FanAt(10.0, 0.0, 3.0);
	const FVector DialAt(9.5, -4.5, 13.5);
	const FRotator DialTurn(-35.f, 0.f, 0.f);
	const FVector JarFloor(18.5, 1.0, 12.6);

	constexpr int32 OwnClods = 40;
	constexpr int32 OtherClods = 24;
	constexpr float WallPatch = 34.f; // the soil comes off a patch of this radius
	const FLinearColor Dust(0.20f, 0.12f, 0.07f);
}

using namespace RYSoilVacuum;

UCOMP_SoilVacuum::UCOMP_SoilVacuum()
{
	static ConstructorHelpers::FObjectFinder<UStaticMesh> BodyFinder(TEXT("/Game/Art/Tools/SoilVacuum/SM_SoilVacuum.SM_SoilVacuum"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> FanFinder(TEXT("/Game/Art/Tools/SoilVacuum/SM_SoilVacuum_Fan.SM_SoilVacuum_Fan"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> NeedleFinder(TEXT("/Game/Art/Tools/SoilVacuum/SM_SoilVacuum_Needle.SM_SoilVacuum_Needle"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> SoilFinder(TEXT("/Game/Art/Tools/SoilVacuum/SM_SoilVacuum_Soil.SM_SoilVacuum_Soil"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> AirFinder(TEXT("/Game/Art/Tools/SoilVacuum/SM_SoilVacuum_Air.SM_SoilVacuum_Air"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> ClodFinder(TEXT("/Game/Art/Tools/SoilVacuum/SM_SoilVacuum_Clod.SM_SoilVacuum_Clod"));
	static ConstructorHelpers::FObjectFinder<USoundBase> MotorFinder(TEXT("/Game/Audio/Player/SFX_SoilVacuum_Motor_Loop.SFX_SoilVacuum_Motor_Loop"));
	static ConstructorHelpers::FObjectFinder<USoundBase> RattleFinder(TEXT("/Game/Audio/Player/SFX_SoilVacuum_Soil_Loop.SFX_SoilVacuum_Soil_Loop"));
	static ConstructorHelpers::FObjectFinder<USoundBase> StartFinder(TEXT("/Game/Audio/Player/SFX_SoilVacuum_Start.SFX_SoilVacuum_Start"));
	static ConstructorHelpers::FObjectFinder<USoundBase> StopFinder(TEXT("/Game/Audio/Player/SFX_SoilVacuum_Stop.SFX_SoilVacuum_Stop"));
	BodyMesh = BodyFinder.Object;
	FanMesh = FanFinder.Object;
	NeedleMesh = NeedleFinder.Object;
	SoilMesh = SoilFinder.Object;
	AirMesh = AirFinder.Object;
	ClodMesh = ClodFinder.Object;
	MotorLoop = MotorFinder.Object;
	LoadLoop = RattleFinder.Object;
	StartSound = StartFinder.Object;
	StopSound = StopFinder.Object;
}

bool UCOMP_SoilVacuum::IsOwned() const
{
	return Prisoner()->GetStashComponent() && Prisoner()->GetStashComponent()->HasSoilVacuum();
}

void UCOMP_SoilVacuum::Work(double Now)
{
	FHitResult Hit;
	ADailyCave* Cave = Look(Hit) ? Cast<ADailyCave>(Hit.GetActor()) : nullptr;
	if (!Cave || Hit.Distance > Cave->GetSettings().VacuumReach)
	{
		NextStep = Now + 0.1;
		return;
	}
	if (Cave->ServerSuck(Prisoner(), Hit.GetComponent(), Hit.ImpactPoint))
	{
		// Kept in step with the clock, so a slow frame costs nothing
		const double Every = FMath::Max(0.1f, Cave->GetSettings().VacuumEvery) / Prisoner()->GetToolsComponent()->GetSwingPace();
		NextStep = FMath::Max(Now, NextStep + Every);
		return;
	}
	NextStep = Now + 0.15;
	Tell(Cast<UInstancedStaticMeshComponent>(Hit.GetComponent()) ? TEXT("Taş hortuma sığmaz, onu kazmayla kır!") : TEXT("Kara kaya çekilmez. Kahverengi toprağa tut!"), Now);
}

// =====================================================================================================================
// Looks and sound, on every machine for itself
// =====================================================================================================================

void UCOMP_SoilVacuum::MakeParts()
{
	Super::MakeParts();
	ACH_Prisoner* Me = Prisoner();
	Fan = AddPart(FanMesh, FTransform(FanAt));
	Needle = AddPart(NeedleMesh, FTransform(DialTurn, DialAt));
	Soil = AddPart(SoilMesh, FTransform(JarFloor));
	Air = AddPart(AirMesh, FTransform(Mouth), false);
	AirLook = AirMesh ? Air->CreateDynamicMaterialInstance(0) : nullptr;

	Clods = NewObject<UInstancedStaticMeshComponent>(Me, NAME_None, RF_Transient);
	Clods->SetStaticMesh(ClodMesh);
	Clods->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Clods->SetCastShadow(false);
	Clods->SetupAttachment(Me->GetRootComponent());
	Clods->SetUsingAbsoluteLocation(true);
	Clods->SetUsingAbsoluteRotation(true);
	Clods->SetUsingAbsoluteScale(true);
	Clods->SetVisibility(false);
	Clods->RegisterComponent();
	Clods->SetWorldTransform(FTransform::Identity);
}

void UCOMP_SoilVacuum::ShowParts(bool bShow)
{
	const bool bWasShown = bShown;
	Super::ShowParts(bShow);
	if (bWasShown && !bShown)
	{
		Air->SetVisibility(false);
		Clods->SetVisibility(false);
		bClodsShown = false;
		Flying.Reset();
	}
}

void UCOMP_SoilVacuum::UpdateFeel(float DeltaSeconds)
{
	Super::UpdateFeel(DeltaSeconds);
	ACH_Prisoner* Me = Prisoner();
	const bool bOn = IsOn();
	const bool bOwn = Me->IsLocallyControlled();

	float Every = 0.27f;
	if (!bOn)
	{
		bSoilAhead = false;
		Free = 0.f;
	}
	else if (bOwn || Clock >= NextLook)
	{
		NextLook = Clock + 0.1;
		FHitResult Hit;
		const bool bHit = Look(Hit);
		const ADailyCave* Cave = bHit ? Cast<ADailyCave>(Hit.GetActor()) : nullptr;
		AimedFrom = Hit.TraceStart;
		AimedAt = bHit ? Hit.ImpactPoint : Hit.TraceEnd;
		bSoilAhead = Cave && Hit.Distance <= Cave->GetSettings().VacuumReach && Cave->IsSoil(Hit.GetComponent(), Hit.ImpactPoint, Hit.TraceEnd - Hit.TraceStart);
		Free = bSoilAhead ? Cave->HollowNear(Hit.ImpactPoint) : 0.f;
		Every = Cave ? FMath::Max(0.1f, Cave->GetSettings().VacuumEvery) : Every;
	}
	const bool bPulls = bSoilAhead && Spin > 0.8f;
	Load = FMath::FInterpTo(Load, bPulls ? 1.f : 0.f, DeltaSeconds, bPulls ? 9.f : 5.f);

	Tug = FMath::FInterpTo(Tug, 0.f, DeltaSeconds, 9.f);
	if (bPulls && Clock >= NextTug)
	{
		// The wall gives way with a jerk; the dust hides that a whole piece of it goes at once
		NextTug = Clock + Every;
		Tug = 1.f;
		bPuffNow = !bPuffNow;
		if (bShown && bPuffNow && GetWorld()->IsGameWorld()) // with every other bite is enough
		{
			URYTactileFX::Puff(this, AimedAt, (AimedFrom - AimedAt).GetSafeNormal(), Dust, 0.55f);
		}
	}
	if (bOwn && Spin > 0.05f)
	{
		URYTactileFX::CameraTremor(Me, Spin * (0.05f + 0.09f * Load));
	}

	// The jar fills; when it is full the press squeezes the soil together
	Fill += DeltaSeconds * 0.055f * Load;
	if (Fill >= 1.f && Press <= 0.f)
	{
		Press = 1.f;
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, Me->GetActorLocation() + FVector(0.0, 0.0, 20.0), 0.45f, 1.5f);
	}
	if (Press > 0.f)
	{
		Press = FMath::Max(0.f, Press - DeltaSeconds / 0.45f);
		Fill = FMath::FInterpTo(Fill, 0.28f, DeltaSeconds, 9.f);
	}
	if (!bShown)
	{
		return;
	}
	FanTurn = FMath::Fmod(FanTurn + DeltaSeconds * Spin * (1500.f - 350.f * Load), 360.f);
	SoilTurn = FMath::Fmod(SoilTurn + DeltaSeconds * Spin * (140.f + 380.f * Load), 360.f);
	Fan->SetRelativeRotation(FRotator(0.f, 0.f, FanTurn));
	const FVector Shiver = URYTactileFX::Tremor(Clock * 1.4f, 1.f, 3.f);
	const float Power = Spin * (0.55f + 0.32f * Load + 0.06f * Tug) + 0.02f * Spin * Shiver.X;
	Needle->SetRelativeRotation(DialTurn.Quaternion() * FQuat(FVector::ForwardVector, FMath::DegreesToRadians(125.f - 250.f * Power)));
	const float Heap = FMath::Clamp(Fill + 0.05f * Load * Shiver.Y, 0.08f, 1.f);
	Soil->SetRelativeTransform(FTransform(FRotator(0.f, SoilTurn, 0.f), JarFloor, FVector(1.f, 1.f, Heap)));
}

void UCOMP_SoilVacuum::UpdateSeen(float DeltaSeconds, const FTransform& Machine)
{
	const bool bOwn = Prisoner()->IsLocallyControlled();
	const double Size = Machine.GetScale3D().GetAbsMax(); // the own view draws the machine at half its size
	const FVector In = Machine.TransformPosition(Mouth);
	const FVector Ahead = Machine.GetUnitAxis(EAxis::X);
	const bool bPulls = Load > 0.35f && bSoilAhead;

	// ---- the air: a funnel from the wall into the mouth
	const double Far = FVector::Dist(In, AimedAt);
	const bool bAir = Spin > 0.08f;
	Air->SetVisibility(bAir);
	if (bAir)
	{
		const bool bWall = bSoilAhead && Far > 5.0;
		const FVector Way = bWall ? (AimedAt - In) / Far : Ahead;
		const double Long = bWall ? Far : FMath::Min(110.0, FMath::Max(20.0, Far));
		Air->SetRelativeRotation(Machine.GetRotation().Inverse() * FRotationMatrix::MakeFromXZ(Way, Machine.GetUnitAxis(EAxis::Z)).ToQuat());
		const double Wide = bOwn && Size < 0.9 ? 1.45 : 1.0;
		Air->SetRelativeScale3D(FVector(Long / (100.0 * Size), Wide, Wide));
		if (AirLook)
		{
			AirLook->SetScalarParameterValue(TEXT("Strength"), Spin * (0.45f + 0.55f * Load) * (bOwn ? 1.f : 0.7f));
			AirLook->SetScalarParameterValue(TEXT("Soil"), Load);
		}
	}

	// ---- the soil in it
	if (Flying.Num() == 0)
	{
		if (!bPulls)
		{
			if (bClodsShown)
			{
				bClodsShown = false;
				Clods->SetVisibility(false);
			}
			return;
		}
		Flying.SetNum(bOwn ? OwnClods : OtherClods);
		for (int32 i = 0; i < Flying.Num(); ++i)
		{
			Flying[i].Way = 1.f - 0.9f * i / Flying.Num(); // they leave one after the other
			Flying[i].Pace = 2.f;
		}
		ClodPlaces.SetNum(Flying.Num());
		if (Clods->GetInstanceCount() != Flying.Num())
		{
			Clods->ClearInstances();
			Clods->AddInstances(ClodPlaces, false, true);
		}
	}
	const FVector Out = (AimedFrom - AimedAt).GetSafeNormal();
	FVector Side, Up;
	Out.FindBestAxisVectors(Side, Up);
	bool bAny = false;
	for (int32 i = 0; i < Flying.Num(); ++i)
	{
		FClod& C = Flying[i];
		C.Way += DeltaSeconds * C.Pace;
		if (C.Way >= 1.f)
		{
			C.Way = 0.f;
			C.bOn = bPulls;
			const float Round = FMath::FRandRange(0.f, UE_TWO_PI);
			const float Off = WallPatch * FMath::Sqrt(FMath::FRand());
			C.From = AimedAt + (Side * FMath::Cos(Round) + Up * FMath::Sin(Round)) * Off + Out * 4.0;
			C.In = FVector2D(FMath::FRandRange(-10.f, 10.f), FMath::FRandRange(-3.f, 3.f));
			// The nearer the wall, the shorter the flight; never so short that it flickers
			C.Pace = FMath::Clamp(520.0 / FMath::Max(60.0, FVector::Dist(C.From, In)), 1.4, 3.6) * FMath::FRandRange(0.8f, 1.25f);
			C.Size = (FMath::Pow(FMath::FRand(), 1.6f) * 1.05f + 0.35f) * (bOwn ? 1.6f : 1.f);
			C.Turn = FMath::FRandRange(0.f, 360.f);
		}
		if (!C.bOn)
		{
			ClodPlaces[i] = FTransform(FQuat::Identity, In, FVector::ZeroVector);
			continue;
		}
		bAny = true;
		// Slowly off the wall, faster and faster into the mouth, turning about the stream
		const double Gone = FMath::Pow(C.Way, 2.1f);
		const FVector Goal = Machine.TransformPosition(Mouth + FVector(0.0, C.In.X, C.In.Y));
		const FVector Line = Goal - C.From;
		FVector At = C.From + Line * Gone;
		const FVector Axis = Line.GetSafeNormal();
		const FVector Middle = AimedAt + (In - AimedAt) * Gone;
		At = Middle + (At - Middle).RotateAngleAxis(150.0 * Gone, Axis);
		At.Z -= 9.0 * FMath::Sin(UE_PI * C.Way) * (1.0 - Gone);
		const double Grow = FMath::Min(1.0, C.Way * 9.0) * FMath::Lerp(1.0, 0.55 * Size, Gone);
		ClodPlaces[i] = FTransform(FRotator(C.Turn + 420.f * C.Way, C.Turn * 2.f, 300.f * C.Way), At, FVector(C.Size * Grow));
	}
	Clods->BatchUpdateInstancesTransforms(0, ClodPlaces, true, true, true);
	if (bAny != bClodsShown)
	{
		bClodsShown = bAny;
		Clods->SetVisibility(bAny);
	}
	if (!bAny && !bPulls)
	{
		Flying.Reset();
	}
}

void UCOMP_SoilVacuum::TuneSound()
{
	// Under load it labours; near a hidden place it runs free and sings
	Motor->SetPitchMultiplier(0.62f + 0.40f * Spin - 0.09f * Load - 0.03f * Tug + 0.14f * Free * Load);
	Motor->SetVolumeMultiplier(0.40f + 0.12f * Load);
	LoadSound->SetVolumeMultiplier(FMath::Max(0.001f, 0.55f * Load));
	LoadSound->SetPitchMultiplier(0.94f + 0.12f * Tug);
}

void UCOMP_SoilVacuum::Debug_Own()
{
	Prisoner()->GetStashComponent()->bHasSoilVacuum = true;
}

FString UCOMP_SoilVacuum::Debug_Say() const
{
	return FString::Printf(TEXT("soil ahead %d at %s fill %.2f clods %d"), bSoilAhead, *AimedAt.ToCompactString(), Fill, bClodsShown ? Flying.Num() : 0);
}
