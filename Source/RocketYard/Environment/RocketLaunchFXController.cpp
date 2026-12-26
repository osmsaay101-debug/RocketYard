#include "Environment/RocketLaunchFXController.h"

#include "Core/GS_IslandState.h"
#include "Camera/CameraActor.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/LightComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/AudioComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMesh.h"
#include "Environment/IslandAtmosphereController.h"
#include "Escape/RocketChair.h"
#include "Escape/RocketFlight.h"
#include "Escape/RocketSiteBase.h"
#include "GameFramework/PlayerController.h"
#include "Player/CH_Prisoner.h"
#include "EngineUtils.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	// The bell of the main motor, in the rocket's own coordinates
	constexpr double NozzleZ = 18.0;

	// ---- the smoke: SM_SmokePuff is one quad (cm), its material takes six numbers: opacity, picture 0..7, age 0..1, colour
	constexpr double PuffQuadSize = 100.0;
	constexpr int32 PuffNumbers = 6;
	/** One puff every so many seconds */
	constexpr double PuffEvery = 0.07, FirstPuff = 0.25;
	/** What is blown out on the pad lasts longer: it fills the cave and comes out of the crater behind the rocket */
	constexpr double PadLife = 17.0, TrailLife = 12.0;
	/** The flame itself: puffs of fire that run down it over and over */
	constexpr int32 FirePuffs = 22;
	/** cm from the top of the pad: the ground, the width of the cave and of the crater over it, the crater's rim */
	constexpr double GroundZ = -20.0, CaveRadius = 950.0, ChimneyRadius = 650.0, RimZ = 3800.0;

	/** The flame opens where the air gets thin, and it has to be seen from the ground. A passenger stands beside it: not for him */
	double FlameGrowth(double Height, bool bRides)
	{
		return bRides ? 1.0 : 1.0 + 5.0 * FMath::SmoothStep(20000.0, 500000.0, Height);
	}
}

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

	SmokeQuad = ConstructorHelpers::FObjectFinder<UStaticMesh>(TEXT("/Game/Art/VFX/Smoke/SM_SmokePuff.SM_SmokePuff")).Object;
	SmokeQuadMaterial = ConstructorHelpers::FObjectFinder<UMaterialInterface>(TEXT("/Game/Art/VFX/Rocket/M_RocketSmoke.M_RocketSmoke")).Object;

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
	SetTickGroup(TG_PostPhysics); // G-173: the smoke faces the eye, so after the rocket and the eye have moved

	if (FlameOuterMaterial)
	{
		FlameOuterCone->SetMaterial(0, FlameOuterMaterial);
	}
	if (FlameInnerMaterial)
	{
		FlameInnerCone->SetMaterial(0, FlameInnerMaterial);
	}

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

void ARocketLaunchFXController::HandlePhaseChanged(EDayPhase NewPhase)
{
	if (NewPhase == EDayPhase::EveningBridgeCheck && EveningSirenSound && SirenAudioComp)
	{
		SirenAudioComp->SetSound(EveningSirenSound);
		SirenAudioComp->Play();
	}
}

// ---------------------------------------------------------------------------------------------------------- the launch (G-173)

ARocketSiteBase* ARocketLaunchFXController::FindSite()
{
	UWorld* World = GetWorld();
	if (!Site.IsValid() && World && World->GetTimeSeconds() >= NextLook)
	{
		NextLook = World->GetTimeSeconds() + 1.0;
		for (TActorIterator<ARocketSiteBase> It(World); It; ++It)
		{
			Site = *It;
			AddTickPrerequisiteActor(*It); // it moves the rocket
			break;
		}
	}
	return Site.Get();
}

void ARocketLaunchFXController::StartEffects()
{
	bIsLaunching = true;
	RoarTurn = 0;
	ThrusterGlowLight->SetVisibility(true);
	FlameOuterCone->SetVisibility(true);
	FlameInnerCone->SetVisibility(true);
	// The flame lies over the smoke behind it
	FlameOuterCone->SetTranslucentSortPriority(1);
	FlameInnerCone->SetTranslucentSortPriority(2);

	if (!SmokeQuads && SmokeQuad && SmokeQuadMaterial && GetNetMode() != NM_DedicatedServer)
	{
		SmokeQuads = NewObject<UInstancedStaticMeshComponent>(this);
		SmokeQuads->SetupAttachment(RootScene);
		SmokeQuads->SetMobility(EComponentMobility::Movable);
		SmokeQuads->SetStaticMesh(SmokeQuad);
		SmokeQuads->SetMaterial(0, SmokeQuadMaterial);
		SmokeQuads->SetNumCustomDataFloats(PuffNumbers);
		SmokeQuads->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		SmokeQuads->SetCanEverAffectNavigation(false);
		SmokeQuads->SetCastShadow(false);
		SmokeQuads->bAffectDistanceFieldLighting = false;
		SmokeQuads->bAffectDynamicIndirectLighting = false;
		SmokeQuads->RegisterComponent();
	}
	if (LaunchRoarSound && LaunchAudioComp)
	{
		LaunchAudioComp->SetSound(LaunchRoarSound);
		LaunchAudioComp->SetVolumeMultiplier(1.0f);
		LaunchAudioComp->Play();
		if (!SecondRoar)
		{
			SecondRoar = NewObject<UAudioComponent>(this);
			SecondRoar->SetupAttachment(RootScene);
			SecondRoar->bAutoActivate = false;
			SecondRoar->bAllowSpatialization = false;
			SecondRoar->SetSound(LaunchRoarSound);
			SecondRoar->RegisterComponent();
		}
	}
}

void ARocketLaunchFXController::StopEffects()
{
	bIsLaunching = false;
	ThrusterGlowLight->SetVisibility(false);
	ThrusterGlowLight->SetIntensity(0.0f);
	FlameOuterCone->SetVisibility(false);
	FlameInnerCone->SetVisibility(false);
	if (SmokeQuads)
	{
		SmokeQuads->ClearInstances();
	}
	for (UAudioComponent* Roar : { LaunchAudioComp.Get(), SecondRoar.Get() })
	{
		if (Roar && Roar->IsPlaying())
		{
			Roar->Stop();
		}
	}
}

void ARocketLaunchFXController::TriggerRocketLaunch()
{
	if (bIsLaunching)
	{
		return;
	}
	NextLook = 0.0;
	FindSite();
	bFlightDone = false;
	LaunchElapsed = 0.0f;
	StartEffects();
}

void ARocketLaunchFXController::ResetRocket()
{
	LaunchElapsed = 0.0f;
	PendingTestDelay = -1.0f;
	bFlightDone = false;
	StopEffects();
	if (const ARocketSiteBase* Of = Site.Get(); Of && Of->GetFlightSeconds() < 0.f)
	{
		Of->GetRocketRoot()->SetWorldTransform(Of->GetPadRoot()->GetComponentTransform(), false, nullptr, ETeleportType::TeleportPhysics);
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

	// The game's launch: the site has the server's clock and moves the rocket. Without one this is a test with a clock of its own
	const ARocketSiteBase* Of = FindSite();
	const bool bReal = Of && Of->GetFlightSeconds() >= 0.0f;
	const FRocketFlightRow& Set = FRocketFlightRow::Get();
	if (bReal && !bIsLaunching && !bFlightDone)
	{
		if (Of->IsFlightOver())
		{
			bFlightDone = true; // joined when it was gone
		}
		else
		{
			StartEffects();
		}
	}
	if (!bIsLaunching)
	{
		return;
	}
	LaunchElapsed = bReal ? Of->GetFlightSeconds() : LaunchElapsed + DeltaTime;
	const FRYFlightState Flight = RYFlight::At(LaunchElapsed, Set);
	if (!bReal && Of)
	{
		const FTransform Pad = Of->GetPadRoot()->GetComponentTransform();
		Of->GetRocketRoot()->SetWorldLocationAndRotation(Pad.TransformPosition(Flight.Place), Pad.GetRotation() * Flight.Tilt, false, nullptr, ETeleportType::TeleportPhysics);
	}

	// Whose eyes: the camera manager still has the picture before, and the rocket is fast
	const APlayerController* Viewer = GetWorld()->GetFirstPlayerController();
	const bool bRides = Viewer && ARocketChair::SatOn(Cast<ACH_Prisoner>(Viewer->GetPawn()));
	const FVector RocketNow = Of ? Of->GetRocketRoot()->GetComponentLocation() : GetActorLocation();
	FVector Eye = GetActorLocation() + FVector(0.0, -3000.0, 500.0), EyeUp = FVector::UpVector;
	if (const ACameraActor* Camera = Viewer ? Cast<ACameraActor>(Viewer->GetViewTarget()) : nullptr)
	{
		Eye = Camera->GetActorLocation();
		EyeUp = Camera->GetActorUpVector();
	}
	else if (Viewer && Viewer->PlayerCameraManager)
	{
		Eye = Viewer->PlayerCameraManager->GetCameraLocation() + (bRides && !LastRocket.IsZero() ? RocketNow - LastRocket : FVector::ZeroVector);
		EyeUp = FRotationMatrix(Viewer->PlayerCameraManager->GetCameraRotation()).GetUnitAxis(EAxis::Z);
	}
	LastRocket = RocketNow;

	UpdateFlames(Flight, bRides);
	UpdateSmoke(Flight, Set, Eye, EyeUp, bRides);
	UpdateSound(Flight, bRides);

	// The trail hangs in the sky a little longer than the rocket
	if (LaunchElapsed >= Set.Total() + TrailLife)
	{
		bFlightDone = true;
		StopEffects();
	}
}

void ARocketLaunchFXController::UpdateFlames(const FRYFlightState& Flight, bool bRides)
{
	const ARocketSiteBase* Of = Site.Get();
	const FTransform Hull = Of ? Of->GetRocketRoot()->GetComponentTransform() : GetActorTransform();
	const bool bBurns = Flight.Power > 0.02f;
	FlameOuterCone->SetVisibility(bBurns);
	FlameInnerCone->SetVisibility(bBurns);
	const bool bLightsUp = bBurns && Flight.Height < 15000.0;
	ThrusterGlowLight->SetVisibility(bLightsUp);
	if (!bBurns)
	{
		return;
	}

	// The cones hang with their base in the bell (a cone's middle is its origin, 100 cm high). They live, but they do not flash
	const float Flicker = 0.86f + 0.08f * FMath::Sin(LaunchElapsed * 41.0f) + 0.06f * FMath::Sin(LaunchElapsed * 67.0f);
	const double Grow = FlameGrowth(Flight.Height, bRides);
	const double Wide = FMath::Pow(Grow, 0.8) * Flight.Power;
	const FVector Down = -Hull.GetUnitAxis(EAxis::Z);
	const FVector Nozzle = Hull.TransformPosition(FVector(0.0, 0.0, NozzleZ));
	const FQuat Turned = Hull.GetRotation() * FQuat(FVector::RightVector, UE_PI);
	const double OuterLong = (4.6 + 2.6 * Flicker) * Flight.Power * Grow;
	const double InnerLong = (3.0 + 1.6 * Flicker) * Flight.Power * Grow;
	FlameOuterCone->SetWorldLocationAndRotation(Nozzle + Down * (OuterLong * 50.0), Turned);
	FlameOuterCone->SetWorldScale3D(FVector(1.3 * Wide, 1.3 * Wide, OuterLong));
	FlameInnerCone->SetWorldLocationAndRotation(Nozzle + Down * (InnerLong * 50.0), Turned);
	FlameInnerCone->SetWorldScale3D(FVector(0.85 * Wide, 0.85 * Wide, InnerLong));

	if (bLightsUp)
	{
		// The glow throws no shadows and would light the cabin through its floor: only a little of it for a passenger
		const float Breath = 0.96f + 0.04f * FMath::Sin(LaunchElapsed * 9.0f);
		ThrusterGlowLight->SetWorldLocation(Nozzle + Down * 160.0);
		ThrusterGlowLight->SetIntensity((bRides ? 900.0f : 95000.0f) * Flight.Power * Breath);
	}
}

FLinearColor ARocketLaunchFXController::FindDaylight()
{
	if (!Atmosphere.IsValid())
	{
		for (TActorIterator<AIslandAtmosphereController> It(GetWorld()); It; ++It)
		{
			Atmosphere = *It;
			break;
		}
	}
	const AIslandAtmosphereController* Of = Cast<AIslandAtmosphereController>(Atmosphere.Get());
	if (!Of)
	{
		return FLinearColor(0.8f, 0.8f, 0.8f);
	}
	auto From = [](const ULightComponentBase* Light) { return Light && Light->IsVisible() ? Light->GetLightColor() * Light->Intensity : FLinearColor::Black; };
	return From(Of->SunLight ? Of->SunLight->GetLightComponent() : nullptr) * 0.16f
		+ From(Of->MoonLight ? Of->MoonLight->GetLightComponent() : nullptr) * 0.16f
		+ From(Of->SkyLight ? Of->SkyLight->GetLightComponent() : nullptr) * 0.3f;
}

void ARocketLaunchFXController::UpdateSmoke(const FRYFlightState& Flight, const FRocketFlightRow& Set, const FVector& Eye, const FVector& EyeUp, bool bRides)
{
	if (!SmokeQuads)
	{
		return;
	}
	const ARocketSiteBase* Of = Site.Get();
	const FTransform Pad = Of ? Of->GetPadRoot()->GetComponentTransform() : GetActorTransform();
	const FTransform Hull = Of ? Of->GetRocketRoot()->GetComponentTransform() : GetActorTransform();
	const FLinearColor Grey = FindDaylight() * FLinearColor(0.80f, 0.78f, 0.76f);
	const FVector Fire = Hull.TransformPosition(FVector(0.0, 0.0, NozzleZ - 200.0));
	const double Now = LaunchElapsed;
	Puffs.Reset();

	// ---- the trail. All of it from the time a puff was blown out at: where the rocket was then, how far the air let it go since
	const double LastBorn = FMath::Min(Now, Set.IgnitionSeconds + Set.ClimbSeconds * 0.95);
	const int32 Newest = FMath::FloorToInt32((LastBorn - FirstPuff) / PuffEvery);
	const int32 Oldest = FMath::Max(0, FMath::CeilToInt32((Now - PadLife - FirstPuff) / PuffEvery));
	for (int32 i = Oldest; i <= Newest; ++i)
	{
		const double Born = FirstPuff + i * PuffEvery, Age = Now - Born;
		const bool bFromPad = Born < Set.IgnitionSeconds + 2.5;
		const double Life = bFromPad ? PadLife : TrailLife;
		if (Age >= Life || (bFromPad && i % 2 != 0)) // the rocket is slow there: half of them are enough
		{
			continue;
		}
		const FRYFlightState Then = RYFlight::At(Born, Set);
		FRandomStream Dice(i * 7919 + 17);
		const double Old = Age / Life;
		const double Angle = Dice.FRand() * UE_TWO_PI;
		const FVector Up = Then.Tilt.GetUpVector();
		FVector At = Then.Place + Up * NozzleZ - Up * (2600.0 * Then.Power / 2.2 * (1.0 - FMath::Exp(-2.2 * Age)));
		double Out = Dice.FRandRange(10.f, 70.f) + 45.0 * FMath::Sqrt(Age);
		if (At.Z < GroundZ)
		{
			Out += GroundZ - At.Z; // it meets the ground and turns aside
			At.Z = GroundZ;
		}
		// Hot, it climbs, slowly at first; high in the air it only hangs there
		const double Low = 1.0 - FMath::SmoothStep(2000.0, 8000.0, Then.Height);
		At.Z += FMath::Lerp(50.0, 330.0, Low) * (Age - (1.0 - FMath::Exp(-0.8 * Age)) / 0.8);
		if (Then.Height < RimZ)
		{
			Out = FMath::Min(Out, At.Z < RimZ ? FMath::Lerp(CaveRadius, ChimneyRadius, FMath::SmoothStep(400.0, RimZ, At.Z)) : ChimneyRadius + (At.Z - RimZ) * 0.35);
		}
		At += FVector(FMath::Cos(Angle), FMath::Sin(Angle), 0.0) * Out;
		if (At.Z > RimZ)
		{
			At += FVector(45.0, -25.0, 0.0) * Age; // the wind
		}

		FPuff& P = Puffs.AddDefaulted_GetRef();
		double Small = 170.0 + 0.055 * Then.Speed, Big = (bFromPad ? 1050.0 : 900.0) + 0.13 * Then.Speed;
		if (bRides)
		{
			// He is beside it: thin, or the island would be hidden behind it
			Small *= 0.6;
			Big *= 0.45;
		}
		P.At = Pad.TransformPosition(At);
		P.Size = FMath::Lerp(Small, Big, 1.0 - FMath::Square(1.0 - Old));
		P.Long = FMath::Clamp(Then.Speed * PuffEvery * 1.6 / P.Size, 1.0, 4.0);
		P.Along = Pad.TransformVectorNoScale(Dice.FRand() < 0.5f ? Up : -Up);
		P.Roll = Dice.FRand() * UE_TWO_PI + (Dice.FRand() - 0.5f) * 0.25f * static_cast<float>(Age);
		P.Look = static_cast<float>(Dice.RandRange(0, 7));
		P.Age = static_cast<float>(Old);
		P.Far = FVector::Dist(P.At, Eye);
		P.Opacity = static_cast<float>((bFromPad ? 0.50 : 0.62) * FMath::Min(1.0, Age / 0.25) * FMath::Pow(1.0 - Old, 0.8)
			* FMath::Lerp(1.0, 0.6, static_cast<double>(Then.Climbed)) * FMath::SmoothStep(0.25, 1.0, P.Far / (P.Size * 0.6 + 250.0))); // never a wall before the eyes

		// Grey by daylight, hardly any of it in the cave; the fire lights what is near it, and what has just left the motor glows itself
		const float Outside = FMath::Lerp(0.28f, 1.f, static_cast<float>(FMath::SmoothStep(2600.0, 4600.0, At.Z)));
		const float Lit = Flight.Power * static_cast<float>(FMath::Exp(-FVector::Dist(P.At, Fire) / 1300.0));
		P.Colour = Grey * Outside + FLinearColor(1.9f, 0.72f, 0.16f) * Lit;
		P.Colour = FMath::Lerp(P.Colour, FLinearColor(6.f, 2.3f, 0.5f), Then.Power * static_cast<float>(FMath::Exp(-Age / 0.16)));

		if (bRides)
		{
			// Nothing of it comes into the cabin
			const FVector In = Hull.InverseTransformPosition(P.At);
			const double Half = P.Size * P.Long * 0.5;
			if (In.Size2D() - Half < 205.0 && In.Z + Half > 90.0 && In.Z - Half < 520.0)
			{
				Puffs.Pop(EAllowShrinking::No);
			}
		}
	}

	// ---- the fire
	if (Flight.Power > 0.02f)
	{
		const double Grow = FlameGrowth(Flight.Height, bRides);
		const double Long = 760.0 * Flight.Power * Grow;
		const FVector Up = Flight.Tilt.GetUpVector();
		for (int32 i = 0; i < FirePuffs; ++i)
		{
			const double Run = Now * 5.5 + static_cast<double>(i) / FirePuffs;
			const double Share = FMath::Frac(Run);
			FRandomStream Dice((FMath::FloorToInt32(Run) * FirePuffs + i) * 7919 + 5);
			const double Angle = Dice.FRand() * UE_TWO_PI;
			FVector At = Flight.Place + Up * NozzleZ - Up * (Long * Share);
			double Out = Dice.FRand() * 30.0 * Share * Grow;
			if (At.Z < GroundZ + 30.0)
			{
				Out += GroundZ + 30.0 - At.Z;
				At.Z = GroundZ + 30.0;
			}
			At += FVector(FMath::Cos(Angle), FMath::Sin(Angle), 0.0) * Out;
			FPuff& P = Puffs.AddDefaulted_GetRef();
			P.At = Pad.TransformPosition(At);
			P.Size = FMath::Lerp(85.0, 230.0, FMath::Sqrt(Share)) * FMath::Pow(Grow, 0.8);
			P.Long = 1.5;
			P.Along = Pad.TransformVectorNoScale(Dice.FRand() < 0.5f ? Up : -Up);
			P.Look = static_cast<float>(Dice.RandRange(0, 7));
			P.Age = static_cast<float>(Share * 0.7);
			P.Far = FVector::Dist(P.At, Eye);
			P.Opacity = static_cast<float>(0.85 * FMath::SmoothStep(0.0, 0.06, Share) * FMath::Pow(1.0 - Share, 0.7)) * FMath::Min(1.f, Flight.Power * 1.3f);
			P.Colour = FMath::Lerp(FLinearColor(9.f, 6.2f, 2.8f), FLinearColor(4.5f, 1.25f, 0.2f), static_cast<float>(FMath::Sqrt(Share)));
		}
	}

	// ---- drawn: the far ones first, so that the near ones lie over them
	Puffs.Sort([](const FPuff& A, const FPuff& B) { return A.Far > B.Far; });
	const int32 Shown = FMath::Max(SmokeQuads->GetInstanceCount(), Puffs.Num());
	if (Shown == 0)
	{
		return;
	}
	Places.SetNumUninitialized(Shown, EAllowShrinking::No);
	Data.SetNumZeroed(Shown * PuffNumbers, EAllowShrinking::No);
	for (int32 i = 0; i < Shown; ++i)
	{
		float* Its = &Data[i * PuffNumbers];
		if (i >= Puffs.Num())
		{
			// A quad without a puff waits for the next one, too small to be seen
			Places[i] = FTransform(FQuat::Identity, Fire, FVector::ZeroVector);
			FMemory::Memzero(Its, sizeof(float) * PuffNumbers);
			continue;
		}
		const FPuff& P = Puffs[i];
		const FVector To = (Eye - P.At).GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
		const bool bLong = P.Long > 1.05;
		const FVector Top = bLong ? P.Along : FQuat(To, P.Roll).RotateVector(EyeUp);
		// Shorter where one looks along it
		const double Stretch = bLong ? FMath::Lerp(1.0, P.Long, FMath::Max(FVector::CrossProduct(P.Along, To).Size(), 0.2)) : 1.0;
		Places[i] = FTransform(FRotationMatrix::MakeFromXZ(To, Top).ToQuat(), P.At, FVector(1.0, P.Size / PuffQuadSize, P.Size * Stretch / PuffQuadSize));
		Its[0] = P.Opacity;
		Its[1] = P.Look;
		Its[2] = P.Age;
		Its[3] = P.Colour.R;
		Its[4] = P.Colour.G;
		Its[5] = P.Colour.B;
	}
	if (const int32 Missing = Shown - SmokeQuads->GetInstanceCount(); Missing > 0)
	{
		TArray<FTransform> New;
		New.Init(FTransform(FQuat::Identity, Fire, FVector::ZeroVector), Missing);
		SmokeQuads->AddInstances(New, false, true, false);
	}
	SmokeQuads->SetCustomData(0, Shown - 1, Data, false);
	SmokeQuads->BatchUpdateInstancesTransforms(0, Places, true, true, true);
}

void ARocketLaunchFXController::UpdateSound(const FRYFlightState& Flight, bool bRides)
{
	if (!LaunchRoarSound || !LaunchAudioComp || !SecondRoar)
	{
		return;
	}
	// SFX_Rocket_LaunchRoar: it comes up until 2.2 s, is steady until 8 s and has died down at 12 s. The steady part is played again and again
	constexpr float SteadyFrom = 2.4f, FirstTurn = 6.6f, TurnEvery = 4.6f, CrossFade = 1.1f;
	const int32 Turn = LaunchElapsed < FirstTurn ? 0 : 1 + FMath::FloorToInt32((LaunchElapsed - FirstTurn) / TurnEvery);
	if (Turn != RoarTurn && Flight.Power > 0.1f)
	{
		RoarTurn = Turn;
		UAudioComponent* Next = Turn % 2 != 0 ? SecondRoar.Get() : LaunchAudioComp.Get();
		UAudioComponent* Before = Turn % 2 != 0 ? LaunchAudioComp.Get() : SecondRoar.Get();
		Before->FadeOut(CrossFade, 0.0f);
		Next->SetSound(LaunchRoarSound);
		Next->FadeIn(CrossFade, 1.0f, SteadyFrom);
	}
	// It gets lost above those who stay; a passenger hears less and less as the air gets thin
	const float Loud = (bRides ? FMath::Lerp(0.85f, 0.1f, Flight.Space) : static_cast<float>(1.0 / (1.0 + Flight.Height / 45000.0))) * (Flight.Height > 0.0 ? Flight.Power : 1.0f);
	LaunchAudioComp->SetVolumeMultiplier(Loud);
	SecondRoar->SetVolumeMultiplier(Loud);
}
