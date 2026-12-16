#include "Environment/RocketLaunchFXController.h"

#include "Core/GS_IslandState.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/AudioComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "EngineUtils.h"
#include "UObject/ConstructorHelpers.h"

ARocketLaunchFXController::ARocketLaunchFXController()
{
	PrimaryActorTick.bCanEverTick = true;

	RootScene = CreateDefaultSubobject<USceneComponent>(TEXT("RootScene"));
	SetRootComponent(RootScene);

	ThrusterGlowLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("ThrusterGlowLight"));
	ThrusterGlowLight->SetupAttachment(RootScene);
	ThrusterGlowLight->SetIntensityUnits(ELightUnits::Lumens);
	ThrusterGlowLight->SetIntensity(0.0f);
	ThrusterGlowLight->SetAttenuationRadius(4200.0f);
	ThrusterGlowLight->SetLightColor(FLinearColor(1.0f, 0.52f, 0.14f));
	ThrusterGlowLight->SetCastShadows(false); // F7-07
	ThrusterGlowLight->SetVisibility(false);

	FlameOuterCone = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("FlameOuterCone"));
	FlameOuterCone->SetupAttachment(RootScene);
	FlameOuterCone->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	FlameOuterCone->SetCastShadow(false);
	FlameOuterCone->SetRelativeRotation(FRotator(180.0f, 0.0f, 0.0f));
	FlameOuterCone->SetVisibility(false);

	FlameInnerCone = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("FlameInnerCone"));
	FlameInnerCone->SetupAttachment(RootScene);
	FlameInnerCone->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	FlameInnerCone->SetCastShadow(false);
	FlameInnerCone->SetRelativeRotation(FRotator(180.0f, 0.0f, 0.0f));
	FlameInnerCone->SetVisibility(false);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> ConeFinder(TEXT("/Engine/BasicShapes/Cone.Cone"));
	if (ConeFinder.Succeeded())
	{
		FlameOuterCone->SetStaticMesh(ConeFinder.Object);
		FlameInnerCone->SetStaticMesh(ConeFinder.Object);
	}

	LaunchAudioComp = CreateDefaultSubobject<UAudioComponent>(TEXT("LaunchAudioComp"));
	LaunchAudioComp->SetupAttachment(RootScene);
	LaunchAudioComp->bAutoActivate = false;
	LaunchAudioComp->bAllowSpatialization = false; // Heard island-wide during escape!

	SirenAudioComp = CreateDefaultSubobject<UAudioComponent>(TEXT("SirenAudioComp"));
	SirenAudioComp->SetupAttachment(RootScene);
	SirenAudioComp->bAutoActivate = false;
	SirenAudioComp->bAllowSpatialization = false; // Prison curfew siren heard across both islands!
}

void ARocketLaunchFXController::BeginPlay()
{
	Super::BeginPlay();

	// Auto-locate RocketSilo_Rocket_Preview if not explicitly linked
	if (!TargetRocketActor && GetWorld())
	{
		for (TActorIterator<AStaticMeshActor> It(GetWorld()); It; ++It)
		{
			// Actor labels exist only in the editor, so recognise the rocket by its mesh
			const UStaticMeshComponent* RocketMesh = It->GetStaticMeshComponent();
			const UStaticMesh* Mesh = RocketMesh ? RocketMesh->GetStaticMesh() : nullptr;
			if (Mesh && Mesh->GetFName() == FName(TEXT("SM_Rocket_Flyer")))
			{
				TargetRocketActor = *It;
				break;
			}
		}
	}

	if (TargetRocketActor)
	{
		if (USceneComponent* TargetRoot = TargetRocketActor->GetRootComponent())
		{
			TargetRoot->SetMobility(EComponentMobility::Movable);
		}
		InitialRocketLoc = TargetRocketActor->GetActorLocation();
		InitialRocketRot = TargetRocketActor->GetActorRotation();
		bHasInitialLoc = true;
	}

	if (FlameOuterMaterial)
	{
		FlameOuterCone->SetMaterial(0, FlameOuterMaterial);
	}
	if (FlameInnerMaterial)
	{
		FlameInnerCone->SetMaterial(0, FlameInnerMaterial);
	}

	InitSmokePlumes();

	// F2-11: Bind to GS_IslandState immediately if ready, or retry via GameStateSetEvent + 0.25s timer on lagging clients.
	TryBindGameState();
	if (!bBoundToGameState)
	{
		if (UWorld* World = GetWorld())
		{
			World->GameStateSetEvent.AddUObject(this, &ARocketLaunchFXController::HandleGameStateSet);
			World->GetTimerManager().SetTimer(GameStateBindTimer, this, &ARocketLaunchFXController::TryBindGameState, 0.25f, true);
		}
	}

	if (bTestLaunchOnBeginPlay)
	{
		PendingTestDelay = FMath::Max(0.1f, TestLaunchDelaySeconds);
	}
}

void ARocketLaunchFXController::HandleGameStateSet(AGameStateBase* /*GameState*/)
{
	TryBindGameState();
}

void ARocketLaunchFXController::TryBindGameState()
{
	if (bBoundToGameState)
	{
		return;
	}

	UWorld* World = GetWorld();
	if (AGS_IslandState* GS = World ? World->GetGameState<AGS_IslandState>() : nullptr)
	{
		GS->OnPhaseChanged.AddUniqueDynamic(this, &ARocketLaunchFXController::HandlePhaseChanged);
		bBoundToGameState = true;
		World->GetTimerManager().ClearTimer(GameStateBindTimer);
		if (GS->CurrentPhase == EDayPhase::EveningBridgeCheck)
		{
			HandlePhaseChanged(GS->CurrentPhase);
		}
	}
}

void ARocketLaunchFXController::InitSmokePlumes()
{
	UStaticMesh* SphereMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	if (!SphereMesh)
	{
		return;
	}

	SmokePlumes.Reset();
	for (int32 i = 0; i < 10; ++i)
	{
		const FName CompName(*FString::Printf(TEXT("SmokePlume_%02d"), i));
		UStaticMeshComponent* Plume = NewObject<UStaticMeshComponent>(this, CompName);
		if (!Plume)
		{
			continue;
		}
		Plume->SetupAttachment(RootScene);
		Plume->SetStaticMesh(SphereMesh);
		if (SmokeCloudMaterial)
		{
			Plume->SetMaterial(0, SmokeCloudMaterial);
		}
		Plume->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Plume->SetCastShadow(false);
		Plume->SetVisibility(false);
		Plume->RegisterComponent();
		SmokePlumes.Add(Plume);
	}
}

void ARocketLaunchFXController::HandlePhaseChanged(EDayPhase NewPhase)
{
	if (NewPhase == EDayPhase::EveningBridgeCheck && EveningSirenSound && SirenAudioComp)
	{
		SirenAudioComp->SetSound(EveningSirenSound);
		SirenAudioComp->Play();
	}
}

void ARocketLaunchFXController::TriggerRocketLaunch()
{
	if (bIsLaunching)
	{
		return;
	}

	if (TargetRocketActor)
	{
		if (USceneComponent* TargetRoot = TargetRocketActor->GetRootComponent())
		{
			TargetRoot->SetMobility(EComponentMobility::Movable);
		}
		if (!bHasInitialLoc)
		{
			InitialRocketLoc = TargetRocketActor->GetActorLocation();
			InitialRocketRot = TargetRocketActor->GetActorRotation();
			bHasInitialLoc = true;
		}
	}

	bIsLaunching = true;
	LaunchElapsed = 0.0f;

	ThrusterGlowLight->SetVisibility(true);
	FlameOuterCone->SetVisibility(true);
	FlameInnerCone->SetVisibility(true);

	if (LaunchRoarSound && LaunchAudioComp)
	{
		LaunchAudioComp->SetSound(LaunchRoarSound);
		LaunchAudioComp->Play();
	}
}

void ARocketLaunchFXController::ResetRocket()
{
	bIsLaunching = false;
	LaunchElapsed = 0.0f;
	PendingTestDelay = -1.0f;

	if (TargetRocketActor && bHasInitialLoc)
	{
		TargetRocketActor->SetActorLocationAndRotation(InitialRocketLoc, InitialRocketRot, false, nullptr, ETeleportType::TeleportPhysics);
	}
	ThrusterGlowLight->SetVisibility(false);
	ThrusterGlowLight->SetIntensity(0.0f);
	FlameOuterCone->SetVisibility(false);
	FlameInnerCone->SetVisibility(false);
	for (UStaticMeshComponent* Plume : SmokePlumes)
	{
		if (Plume)
		{
			Plume->SetVisibility(false);
		}
	}
	if (LaunchAudioComp && LaunchAudioComp->IsPlaying())
	{
		LaunchAudioComp->Stop();
	}
}

void ARocketLaunchFXController::UpdateSmokePlumes(float Elapsed)
{
	const FVector PadLoc = bHasInitialLoc ? InitialRocketLoc : GetActorLocation();
	const bool bEmit = Elapsed < 8.5f;

	for (int32 i = 0; i < SmokePlumes.Num(); ++i)
	{
		UStaticMeshComponent* Plume = SmokePlumes[i];
		if (!Plume)
		{
			continue;
		}
		if (!bEmit)
		{
			Plume->SetVisibility(false);
			continue;
		}
		Plume->SetVisibility(true);
		const float Phase = FMath::Fmod(Elapsed * 0.55f + static_cast<float>(i) * 0.1f, 1.0f);
		const float Angle = static_cast<float>(i) * 0.6283185f + Elapsed * 0.35f;
		const float Rad = 160.0f + Phase * 640.0f;
		const float ZOff = 60.0f + Phase * 1850.0f;
		const float Scale = 1.6f + Phase * 4.8f;

		Plume->SetWorldLocation(PadLoc + FVector(FMath::Cos(Angle) * Rad, FMath::Sin(Angle) * Rad, ZOff));
		Plume->SetWorldScale3D(FVector(Scale, Scale, Scale * 0.85f));
	}
}

void ARocketLaunchFXController::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	if (PendingTestDelay > 0.0f)
	{
		PendingTestDelay -= DeltaTime;
		if (PendingTestDelay <= 0.0f)
		{
			TriggerRocketLaunch();
		}
	}

	if (!bIsLaunching)
	{
		return;
	}

	LaunchElapsed += DeltaTime;
	const FVector PadLoc = bHasInitialLoc ? InitialRocketLoc : GetActorLocation();

	// 0.0 .. 2.2s: Ignition vibration & ramp-up | 2.2 .. 12.0s: Accelerating climb straight out of the +38m Volcanic Crater!
	float ClimbZ = 0.0f;
	FVector ShakeOffset = FVector::ZeroVector;
	if (LaunchElapsed < 2.2f)
	{
		const float Ramp = LaunchElapsed / 2.2f;
		ShakeOffset = FVector(
			FMath::Sin(LaunchElapsed * 62.0f) * 18.0f * Ramp,
			FMath::Cos(LaunchElapsed * 53.0f) * 18.0f * Ramp,
			0.0f
		);
	}
	else
	{
		const float FlightT = LaunchElapsed - 2.2f;
		ClimbZ = 140.0f * FMath::Pow(FlightT, 2.25f); // Reaches +180m in ~8.5s!
	}

	const FVector RocketPos = PadLoc + FVector(0.0f, 0.0f, ClimbZ) + ShakeOffset;
	if (TargetRocketActor)
	{
		FRotator RocketRot = InitialRocketRot;
		if (LaunchElapsed >= 2.2f)
		{
			const float FlightT = LaunchElapsed - 2.2f;
			const float Wobble = FMath::Clamp(1.0f - FlightT * 0.12f, 0.15f, 1.0f);
			RocketRot.Pitch += FMath::Sin(FlightT * 5.2f) * 2.2f * Wobble;
			RocketRot.Roll  += FMath::Cos(FlightT * 4.4f) * 2.2f * Wobble;
		}
		TargetRocketActor->SetActorLocationAndRotation(RocketPos, RocketRot, false, nullptr, ETeleportType::TeleportPhysics);
	}

	// Blazing flickering thruster flames & crater-illuminating orange glow!
	const float Flicker = 0.82f + 0.18f * FMath::Sin(LaunchElapsed * 48.0f);
	const float Power = (LaunchElapsed < 2.2f)
		? FMath::Clamp(LaunchElapsed / 2.2f, 0.15f, 1.0f)
		: FMath::Clamp(1.0f - (LaunchElapsed - 9.0f) / 3.0f, 0.0f, 1.0f);

	const FVector NozzlePos = RocketPos + FVector(0.0f, 0.0f, -140.0f);
	FlameOuterCone->SetWorldLocation(NozzlePos);
	FlameOuterCone->SetWorldScale3D(FVector(2.2f * Power, 2.2f * Power, (4.8f + 2.4f * Flicker) * Power));

	FlameInnerCone->SetWorldLocation(NozzlePos + FVector(0.0f, 0.0f, 45.0f));
	FlameInnerCone->SetWorldScale3D(FVector(1.3f * Power, 1.3f * Power, (3.2f + 1.5f * Flicker) * Power));

	ThrusterGlowLight->SetWorldLocation(NozzlePos);
	ThrusterGlowLight->SetIntensity(95000.0f * Power * Flicker);

	UpdateSmokePlumes(LaunchElapsed);

	if (LaunchElapsed >= 12.5f)
	{
		bIsLaunching = false;
		ThrusterGlowLight->SetVisibility(false);
		FlameOuterCone->SetVisibility(false);
		FlameInnerCone->SetVisibility(false);
	}
}
