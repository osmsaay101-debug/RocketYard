#include "Player/COMP_SoilVacuum.h"
#include "AIController.h"
#include "Camera/CameraComponent.h"
#include "Components/AudioComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_PrisonerTools.h"
#include "Player/RYFirstPersonHands.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileFX.h"
#include "UObject/ConstructorHelpers.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/DailyCave.h"

namespace RYSoilVacuum
{
	// The machine's own space (the right fist is its origin), as Tools/Blender/build_soil_vacuum_g83.py makes it
	const FVector Mouth(66.0, 0.0, 3.0);
	const FVector FanAt(10.0, 0.0, 3.0);
	const FVector DialAt(9.5, -4.5, 13.5);
	const FRotator DialTurn(-35.f, 0.f, 0.f);
	const FVector JarFloor(18.5, 1.0, 12.6);

	constexpr float WarmUp = 0.35f;   // seconds until it pulls
	constexpr float RunDown = 0.9f;
	constexpr float Sight = 400.f;    // as far as the pick looks
	constexpr float FarAway = 3500.f; // other prisoners' machines are only heard from here on
	constexpr int32 OwnClods = 40;
	constexpr int32 OtherClods = 24;
	constexpr float WallPatch = 34.f; // the soil comes off a patch of this radius
	constexpr float MachineBrightness = 4.f; // no unit, like the headlamp (24): see LightMachine
	const FLinearColor Dust(0.20f, 0.12f, 0.07f);
}

using namespace RYSoilVacuum;

UCOMP_SoilVacuum::UCOMP_SoilVacuum()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.bStartWithTickEnabled = false; // only with the machine in the hands
	PrimaryComponentTick.TickGroup = TG_PostPhysics;
	SetIsReplicatedByDefault(true);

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
	static ConstructorHelpers::FObjectFinder<USoundAttenuation> HearFinder(TEXT("/Game/Audio/Environment/ATT_ToolHits.ATT_ToolHits"));
	BodyMesh = BodyFinder.Object;
	FanMesh = FanFinder.Object;
	NeedleMesh = NeedleFinder.Object;
	SoilMesh = SoilFinder.Object;
	AirMesh = AirFinder.Object;
	ClodMesh = ClodFinder.Object;
	MotorLoop = MotorFinder.Object;
	SoilLoop = RattleFinder.Object;
	StartSound = StartFinder.Object;
	StopSound = StopFinder.Object;
	Hearing = HearFinder.Object;
}

void UCOMP_SoilVacuum::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(UCOMP_SoilVacuum, bRunning);
}

ACH_Prisoner* UCOMP_SoilVacuum::Prisoner() const
{
	return static_cast<ACH_Prisoner*>(GetOwner());
}

bool UCOMP_SoilVacuum::IsOn() const
{
	return Prisoner()->IsLocallyControlled() ? bHeldDown : bRunning;
}

bool UCOMP_SoilVacuum::MayRun() const
{
	const ACH_Prisoner* Me = Prisoner();
	const URYTactileComponent* Tactile = Me->GetTactileComponent();
	return Me->GetEquippedToolSlot() == ToolSlot && Me->GetStashComponent() && Me->GetStashComponent()->HasSoilVacuum()
		&& !Me->IsTased() && !Me->IsGettingUp() && !Me->IsHandsUp() && Me->GetSeatPose() == ERYSeatPose::None
		&& !Me->GetHeldFloppingFish() && !Me->GetCarriedActor() && !(Tactile && Tactile->GetActiveStation());
}

void UCOMP_SoilVacuum::SetHeld(bool bHeld)
{
	const bool bDown = bHeld && MayRun();
	if (bDown != bHeldDown)
	{
		bHeldDown = bDown;
		Server_SetRunning(bDown);
	}
}

void UCOMP_SoilVacuum::Server_SetRunning_Implementation(bool bRun)
{
	// Who: the owner. How often: 8 changes a second (burst 6); off always counts. Every start has to warm up again,
	// so switching on and off never digs faster than holding the button.
	const double Now = GetWorld()->GetTimeSeconds();
	SwitchBudget = FMath::Min(6.f, SwitchBudget + static_cast<float>(Now - LastSwitch) * 8.f);
	LastSwitch = Now;
	if (bRun && (!MayRun() || SwitchBudget < 1.f))
	{
		return;
	}
	SwitchBudget = FMath::Max(0.f, SwitchBudget - 1.f);
	if (bRun && !bRunning)
	{
		NextBite = FMath::Max(NextBite, Now + WarmUp);
	}
	bRunning = bRun;
}

void UCOMP_SoilVacuum::OnEquipChanged()
{
	const bool bHad = bTakenOut;
	bTakenOut = Prisoner()->GetEquippedToolSlot() == ToolSlot;
	if (bTakenOut)
	{
		if (!bHad)
		{
			Raised = 0.f;
			SetComponentTickEnabled(true);
		}
		return;
	}
	bHeldDown = false;
	if (GetOwner()->HasAuthority())
	{
		bRunning = false;
	}
}

bool UCOMP_SoilVacuum::Look(FHitResult& OutHit) const
{
	const ACH_Prisoner* Me = Prisoner();
	if (!Me->FirstPersonCamera || !GetWorld())
	{
		return false;
	}
	const FVector Start = Me->FirstPersonCamera->GetComponentLocation();
	const FRotator Aim = Me->GetController() ? Me->GetControlRotation() : Me->GetBaseAimRotation();
	FCollisionQueryParams Params(SCENE_QUERY_STAT(SoilVacuum), false, Me);
	ACaveOddity::IgnoreLoot(GetWorld(), Params);
	return GetWorld()->LineTraceSingleByChannel(OutHit, Start, Start + Aim.Vector() * Sight, ECC_Visibility, Params);
}

void UCOMP_SoilVacuum::Tell(const TCHAR* What, double Now)
{
	if (Now < NextTell)
	{
		return;
	}
	NextTell = Now + 5.0;
	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Prisoner()->GetController()))
	{
		PC->Client_ShowStatusMessage(FText::FromString(What), ENotifySeverity::Warning);
	}
}

void UCOMP_SoilVacuum::Work(double Now)
{
	if (!bRunning)
	{
		return;
	}
	if (!MayRun())
	{
		bRunning = false;
		return;
	}
	if (Now < NextBite)
	{
		return;
	}
	FHitResult Hit;
	ADailyCave* Cave = Look(Hit) ? Cast<ADailyCave>(Hit.GetActor()) : nullptr;
	if (!Cave || Hit.Distance > Cave->GetSettings().VacuumReach)
	{
		NextBite = Now + 0.1;
		return;
	}
	if (Cave->ServerSuck(Prisoner(), Hit.GetComponent(), Hit.ImpactPoint))
	{
		// Kept in step with the clock, so a slow frame costs nothing
		const double Every = FMath::Max(0.1f, Cave->GetSettings().VacuumEvery) / Prisoner()->GetToolsComponent()->GetSwingPace();
		NextBite = FMath::Max(Now, NextBite + Every);
		return;
	}
	NextBite = Now + 0.15;
	Tell(Cast<UInstancedStaticMeshComponent>(Hit.GetComponent()) ? TEXT("Tas hortuma sigmaz, onu kazmayla kir!") : TEXT("Kara kaya cekilmez. Kahverengi topraga tut!"), Now);
}

void UCOMP_SoilVacuum::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	ACH_Prisoner* Me = Prisoner();
	Clock += DeltaTime;

	if (bHeldDown)
	{
		// A window that opens takes the mouse away, and the button's end with it
		const APlayerController* PC = Cast<APlayerController>(Me->GetController());
		if (!MayRun() || (PC && PC->bShowMouseCursor))
		{
			SetHeld(false);
		}
	}
	const bool bInHand = Me->GetEquippedToolSlot() == ToolSlot;
	if (Me->HasAuthority())
	{
		Work(GetWorld()->GetTimeSeconds());
		if (bInHand && !Me->GetStashComponent()->HasSoilVacuum())
		{
			Me->GetToolsComponent()->Server_EquipToolSlot(0); // it was only lent by the cheat
		}
	}

	if (URYTactileFX::ShowsCosmetics(this))
	{
		UpdateFeel(DeltaTime);
		UpdateSound(DeltaTime);
		const UStaticMeshComponent* Tool = Me->EquippedToolMesh;
		bool bSee = bInHand && Tool && Tool->IsVisible();
		if (bSee && !Me->IsLocallyControlled())
		{
			const APlayerController* Viewer = GetWorld()->GetFirstPlayerController();
			FVector Eye = Me->GetActorLocation();
			FRotator Turn;
			if (Viewer)
			{
				Viewer->GetPlayerViewPoint(Eye, Turn);
			}
			bSee = FVector::DistSquared(Eye, Me->GetActorLocation()) < FMath::Square(FarAway);
		}
		ShowParts(bSee);
		if (bSee)
		{
			UpdateClods(DeltaTime, Tool->GetComponentTransform());
		}
	}
	if (!bInHand && Spin <= 0.f)
	{
		SetComponentTickEnabled(false);
	}
}

// =====================================================================================================================
// Looks and sound, on every machine for itself
// =====================================================================================================================

void UCOMP_SoilVacuum::MakeParts()
{
	ACH_Prisoner* Me = Prisoner();
	auto Part = [&](UStaticMesh* Mesh, const FTransform& At)
	{
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(Me, NAME_None, RF_Transient);
		C->SetStaticMesh(Mesh);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCastShadow(false);
		C->SetupAttachment(Me->EquippedToolMesh);
		C->SetRelativeTransform(At);
		C->RegisterComponent();
		return C;
	};
	Fan = Part(FanMesh, FTransform(FanAt));
	Needle = Part(NeedleMesh, FTransform(DialTurn, DialAt));
	Soil = Part(SoilMesh, FTransform(JarFloor));
	Air = Part(AirMesh, FTransform(Mouth));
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

	auto Loop = [&](USoundBase* Sound)
	{
		UAudioComponent* A = NewObject<UAudioComponent>(Me, NAME_None, RF_Transient);
		A->bAutoActivate = false;
		A->SetSound(Sound);
		A->AttenuationSettings = Hearing;
		A->SetupAttachment(Me->EquippedToolMesh);
		A->RegisterComponent();
		return A;
	};
	Motor = Loop(MotorLoop);
	Rattle = Loop(SoilLoop);
}

void UCOMP_SoilVacuum::LightMachine(bool bOn)
{
	ACH_Prisoner* Me = Prisoner();
	if (bOn && !MachineLight)
	{
		MachineLight = NewObject<UPointLightComponent>(Me, NAME_None, RF_Transient);
		MachineLight->SetMobility(EComponentMobility::Movable);
		MachineLight->SetupAttachment(Me->FirstPersonCamera);
		MachineLight->SetRelativeLocation(FVector(2.0, -6.0, 8.0));
		MachineLight->SetUseInverseSquaredFalloff(false);
		MachineLight->SetLightFalloffExponent(2.f);
		MachineLight->SetIntensity(MachineBrightness);
		MachineLight->SetAttenuationRadius(110.f);
		MachineLight->SetLightColor(FLinearColor(1.0f, 0.92f, 0.74f));
		MachineLight->SetCastShadows(false);
		MachineLight->SetLightingChannels(false, true, false);
		MachineLight->SetVisibility(false);
		MachineLight->RegisterComponent();
	}
	if (!MachineLight || MachineLight->GetVisibleFlag() == bOn)
	{
		return;
	}
	MachineLight->SetVisibility(bOn);
	for (UPrimitiveComponent* C : std::initializer_list<UPrimitiveComponent*>{ Me->EquippedToolMesh, Me->FirstPersonHands, Fan, Needle, Soil })
	{
		if (C)
		{
			C->SetLightingChannels(true, bOn, false);
		}
	}
}

void UCOMP_SoilVacuum::ShowParts(bool bShow)
{
	if (bShow && !Fan)
	{
		MakeParts();
		bShown = false;
	}
	if (bShow == bShown || !Fan)
	{
		return;
	}
	bShown = bShow;
	for (UStaticMeshComponent* C : { Fan.Get(), Needle.Get(), Soil.Get() })
	{
		C->SetVisibility(bShow);
	}
	if (!bShow)
	{
		LightMachine(false);
		Air->SetVisibility(false);
		Clods->SetVisibility(false);
		bClodsShown = false;
		Flying.Reset();
	}
}

void UCOMP_SoilVacuum::UpdateFeel(float DeltaSeconds)
{
	ACH_Prisoner* Me = Prisoner();
	const bool bOn = IsOn();
	const bool bOwn = Me->IsLocallyControlled();
	LightMachine(bOwn && (Me->GetToolsComponent()->IsFlashlightLit() || !GetWorld()->IsGameWorld()));
	Raised = FMath::Min(1.f, Raised + DeltaSeconds / 0.35f);
	Spin = FMath::FInterpConstantTo(Spin, bOn ? 1.f : 0.f, DeltaSeconds, bOn ? 1.f / WarmUp : 1.f / RunDown);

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

void UCOMP_SoilVacuum::UpdateClods(float DeltaSeconds, const FTransform& Machine)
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

void UCOMP_SoilVacuum::UpdateSound(float DeltaSeconds)
{
	const bool bOn = IsOn();
	UStaticMeshComponent* Tool = Prisoner()->EquippedToolMesh;
	if (bOn && !Motor && Tool && GetWorld()->IsGameWorld())
	{
		MakeParts();
		bShown = true; // ShowParts settles it in this frame
	}
	if (!Motor || !GetWorld()->IsGameWorld())
	{
		return;
	}
	if (bOn != bWasOn)
	{
		bWasOn = bOn;
		if (USoundBase* Once = bOn ? StartSound : StopSound)
		{
			UGameplayStatics::SpawnSoundAttached(Once, Tool, NAME_None, FVector::ZeroVector, EAttachLocation::KeepRelativeOffset, true, 0.55f, 1.f, 0.f, Hearing);
		}
		if (bOn)
		{
			Motor->FadeIn(WarmUp);
			Rattle->FadeIn(0.1f);
		}
		else
		{
			Motor->FadeOut(0.3f, 0.f);
			Rattle->FadeOut(0.2f, 0.f);
		}
	}
	if (bOn)
	{
		// Under load it labours; near a hidden place it runs free and sings
		Motor->SetPitchMultiplier(0.62f + 0.40f * Spin - 0.09f * Load - 0.03f * Tug + 0.14f * Free * Load);
		Motor->SetVolumeMultiplier(0.40f + 0.12f * Load);
		Rattle->SetVolumeMultiplier(FMath::Max(0.001f, 0.55f * Load));
		Rattle->SetPitchMultiplier(0.94f + 0.12f * Tug);
	}
}

void UCOMP_SoilVacuum::GetViewMotion(FVector& OutMove, FRotator& OutTurn) const
{
	// Comes up from below when it is taken out
	const float Down = 1.f - FMath::SmoothStep(0.f, 1.f, Raised);
	OutMove = FVector(-5.0, 4.0, -26.0) * Down;
	OutTurn = FRotator(-24.f * Down, 0.f, 10.f * Down);
	if (Spin <= 0.f)
	{
		return;
	}
	// Leant into it, trembling; each bite pulls it at the wall and the arms take it back
	const FVector Shiver = URYTactileFX::Tremor(Clock * 1.7f, Spin * (0.10f + 0.12f * Load), 1.f);
	const FVector Slow = URYTactileFX::Tremor(Clock * 0.10f, Spin * 0.35f, 2.f);
	OutMove += FVector(2.0 * Spin + 1.5 * Tug * Load, -0.8 * Spin, 0.6 * Spin) + Shiver + Slow;
	OutTurn += FRotator(1.5f * Spin - 1.6f * Tug * Load + 2.0f * static_cast<float>(Shiver.Z), -1.2f * Spin + 2.0f * static_cast<float>(Shiver.Y), 3.0f * static_cast<float>(Shiver.X) + 0.8f * static_cast<float>(Slow.Y));
}

FString UCOMP_SoilVacuum::Debug_Picture(bool bOn, float Seconds, float Pitch)
{
	ACH_Prisoner* Me = Prisoner();
	UWorld* World = GetWorld();
	if (!Me || !World || World->IsGameWorld())
	{
		return FString();
	}
	Me->GetStashComponent()->bHasSoilVacuum = true;
	const float Dt = 1.f / 60.f;
	const FRotator Aim(Pitch, Me->GetActorRotation().Yaw, 0.f);
	if (Me->Controller)
	{
		Me->Controller->SetControlRotation(Aim);
		Me->FirstPersonCamera->SetWorldRotation(Aim);
	}
	else
	{
		Me->SetRemoteViewPitch(Pitch); // seen by the others
	}
	Me->GetToolsComponent()->Debug_Equip(ToolSlot);
	bHeldDown = bRunning = bOn;
	const int32 Steps = FMath::Max(1, FMath::RoundToInt(Seconds / Dt));
	double Cost = 0.0;
	for (int32 i = 0; i < Steps; ++i)
	{
		bRunning = bOn;
		NextBite = GetWorld()->GetTimeSeconds() + 60.0; // a picture digs nothing
		Me->GetToolsComponent()->TickComponent(Dt, LEVELTICK_All, nullptr);
		const double Start = FPlatformTime::Seconds();
		TickComponent(Dt, LEVELTICK_All, nullptr);
		Cost += FPlatformTime::Seconds() - Start;
	}
	if (Me->Controller && Me->FirstPersonHands)
	{
		Me->FirstPersonHands->SetOnlyOwnerSee(false);
	}
	return FString::Printf(TEXT("own %d shown %d spin %.2f load %.2f soil ahead %d at %s fill %.2f clods %d, %.3f ms a frame"), Me->IsLocallyControlled(), bShown, Spin, Load, bSoilAhead,
		*AimedAt.ToCompactString(), Fill, bClodsShown ? Flying.Num() : 0, 1000.0 * Cost / Steps);
}
