// Rocket Yard - G-173: what the player of this machine sees of the flight
#include "Escape/RocketFlightView.h"

#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/LightComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/VolumetricCloudComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Environment/IslandAtmosphereController.h"
#include "Environment/RocketLaunchFXController.h"
#include "Escape/RocketChair.h"
#include "Escape/RocketFlight.h"
#include "Escape/RocketSiteBase.h"
#include "GameFramework/PlayerController.h"
#include "Player/CH_Prisoner.h"
#include "UI/PC_PrisonerController_K2.h"
#include "UI/WBP_MainHUDBase.h"
#include "UI/WBP_TactileHud.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	// ---- the passenger's way, in the rocket's own directions (the door looks along +Y; Tools/Blender/build_rocket_g53.py)
	/** Before and behind the bars of the door's window, in the middle between two of them */
	const FVector DoorInside(0.0, 150.0, 362.0);
	const FVector DoorOutside(0.0, 262.0, 372.0);
	/** Beside the hull, over the ladder */
	const FVector HullPlace(60.0, 335.0, 470.0);
	constexpr float DoorYaw = 90.f;
	/** Down along the hull, the whole island in the picture; later up to the horizon and the stars */
	constexpr float LookDown = -78.f, LookOut = 12.f;
	constexpr float OutsideFov = 80.f, SpaceFov = 74.f;
	/** Between these shares of the climb his eyes go up */
	constexpr float LookUpFrom = 0.60f, LookUpTo = 0.86f;

	// ---- those who stay
	/** The crater's rim is so high over the pad: before the rocket is there, they look at the place where it will come out */
	constexpr double RimHeight = 4300.0;
	constexpr double CraterDistance = 16000.0;
	constexpr int32 CraterPlaces = 12;
	/** So much sky (half of the picture's width, cm) at the rocket's distance */
	constexpr double WatchHalfWidth = 11200.0;
	constexpr float FadeOut = 0.35f, FadeIn = 0.5f;

	// ---- the sky of a passenger
	constexpr double StarsFrom = 250000.0, CloudsUntil = 300000.0;
	/** The stars, the sun and the moon go with him, so far away that the sea hides them below the horizon */
	constexpr double StarDistance = 3.0e7, DiscDistance = 2.0e7;
	constexpr double FarSeaReach = 5.0e7;
}

// ---------------------------------------------------------------------------------------------------------- the trembling

void URYRocketShakePattern::GetShakePatternInfoImpl(FCameraShakeInfo& OutInfo) const
{
	OutInfo.Duration = FCameraShakeDuration::Infinite();
}

void URYRocketShakePattern::StartShakePatternImpl(const FCameraShakePatternStartParams& Params)
{
	Elapsed = 0.f;
}

void URYRocketShakePattern::UpdateShakePatternImpl(const FCameraShakePatternUpdateParams& Params, FCameraShakePatternUpdateResult& OutResult)
{
	Elapsed += Params.DeltaTime;
	const float Scale = Params.GetTotalScale();
	auto Wave = [this](float A, float B, float Start) { return 0.6f * FMath::Sin(Elapsed * A + Start) + 0.4f * FMath::Sin(Elapsed * B + Start * 2.f); };
	OutResult.Rotation = FRotator(Wave(43.f, 67.f, 0.f) * 0.22f, Wave(37.f, 59.f, 1.3f) * 0.16f, Wave(31.f, 53.f, 2.1f) * 0.24f) * Scale;
	OutResult.Location = FVector(0.f, Wave(47.f, 71.f, 0.7f) * 0.4f, Wave(41.f, 73.f, 2.9f) * 0.7f) * Scale;
}

URYRocketCameraShake::URYRocketCameraShake(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer)
{
	bSingleInstance = true;
	SetRootShakePattern(CreateDefaultSubobject<URYRocketShakePattern>(TEXT("RocketPattern")));
}

// ---------------------------------------------------------------------------------------------------------- setting up

ARocketFlightView::ARocketFlightView()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostPhysics; // after the rocket, the chairs, the passengers and the island's sky
	bReplicates = false;
	GetCameraComponent()->bConstrainAspectRatio = false;
	SeaPlane = ConstructorHelpers::FObjectFinder<UStaticMesh>(TEXT("/Engine/BasicShapes/Plane.Plane")).Object;
	SeaMaterial = ConstructorHelpers::FObjectFinder<UMaterialInterface>(TEXT("/Game/Art/VFX/Rocket/M_RocketFarSea.M_RocketFarSea")).Object;
}

void ARocketFlightView::Begin(ARocketSiteBase* InSite)
{
	UWorld* World = InSite ? InSite->GetWorld() : nullptr;
	if (!World || !World->IsGameWorld())
	{
		return;
	}
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	Params.ObjectFlags |= RF_Transient;
	if (ARocketFlightView* View = World->SpawnActor<ARocketFlightView>(ARocketFlightView::StaticClass(), InSite->GetActorTransform(), Params))
	{
		View->Site = InSite;
		View->AddTickPrerequisiteActor(InSite);
		// The smoke turns its quads to the eye: after the eye has moved
		for (TActorIterator<ARocketLaunchFXController> It(World); It; ++It)
		{
			It->AddTickPrerequisiteActor(View);
		}
	}
}

void ARocketFlightView::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	PutBack();
	Super::EndPlay(EndPlayReason);
}

void ARocketFlightView::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	const ARocketSiteBase* Rocket = Site.Get();
	APlayerController* PC = GetWorld()->GetFirstPlayerController();
	if (!Rocket || !PC || !PC->IsLocalController() || !PC->PlayerCameraManager)
	{
		return;
	}
	const FRYFlightState& Flight = Rocket->GetFlight();
	const FRocketFlightRow& Set = FRocketFlightRow::Get();
	ACH_Prisoner* Me = Cast<ACH_Prisoner>(PC->GetPawn());
	if (Part == EPart::Unknown && Me)
	{
		Part = ARocketChair::SatOn(Me) ? EPart::Flies : EPart::Watches;
	}
	if (Part == EPart::Flies)
	{
		TickPassenger(PC, Me, Flight, Set, DeltaSeconds);
	}
	else if (Part == EPart::Watches)
	{
		TickWatcher(PC, Me, Flight, Set, DeltaSeconds);
	}
	TickShake(PC, Flight, Set);
	if (bHasView && PC->GetViewTarget() != this)
	{
		PC->SetViewTarget(this); // a new body, a stun or a mini-game took it: not now
	}
}

namespace
{
	/** The outline of a rounded frame ignores the opacity (G-174): what is hidden goes out of the picture too */
	void ShowOnScreen(UWidget* Widget, bool bShown)
	{
		if (Widget)
		{
			Widget->SetRenderOpacity(bShown ? 1.f : 0.f);
			Widget->SetRenderTranslation(FVector2D(0.f, bShown ? 0.f : 9000.f));
		}
	}
}

void ARocketFlightView::TakeView(APlayerController* PC, float BlendSeconds)
{
	bHasView = true;
	Holder = PC;
	if (APC_PrisonerController_K2* K2 = Cast<APC_PrisonerController_K2>(PC))
	{
		K2->CloseAllWindows();
		ShowOnScreen(K2->GetActiveHUD(), false);
		ShowOnScreen(K2->GetTactileHud(), false);
	}
	PC->SetIgnoreMoveInput(true);
	PC->SetIgnoreLookInput(true);
	PC->SetViewTargetWithBlend(this, BlendSeconds, VTBlend_EaseInOut, 2.f);
}

void ARocketFlightView::PutBack()
{
	if (APlayerController* PC = Holder.Get(); PC && bHasView)
	{
		if (APC_PrisonerController_K2* K2 = Cast<APC_PrisonerController_K2>(PC))
		{
			ShowOnScreen(K2->GetActiveHUD(), true);
			ShowOnScreen(K2->GetTactileHud(), true);
		}
		PC->SetIgnoreMoveInput(false);
		PC->SetIgnoreLookInput(false);
		PC->HiddenActors.Remove(PC->GetPawn());
		if (PC->GetViewTarget() == this && PC->GetPawn())
		{
			PC->SetViewTarget(PC->GetPawn());
		}
	}
	else if (DarkAt >= 0.0 && Holder.IsValid() && Holder->PlayerCameraManager)
	{
		Holder->PlayerCameraManager->StopCameraFade();
	}
	bHasView = false;
	if (Shake.IsValid() && Holder.IsValid() && Holder->PlayerCameraManager)
	{
		Holder->PlayerCameraManager->StopCameraShake(Shake.Get(), true);
	}
	if (Sky.IsValid())
	{
		Sky->SetSkyLuminanceFactor(SkyBefore);
	}
	if (Clouds.IsValid())
	{
		Clouds->SetVisibility(true);
	}
	if (const AIslandAtmosphereController* Of = Atmosphere.Get(); Of && bDomeMoved)
	{
		// The sun, the moon, the lights and the fog are set anew by it in every tick
		if (Of->NightStarDome)
		{
			Of->NightStarDome->SetActorTransform(DomeBefore);
		}
		if (Of->CelestialSun)
		{
			Of->CelestialSun->SetActorScale3D(SunScale);
		}
		if (Of->CelestialMoon)
		{
			Of->CelestialMoon->SetActorScale3D(MoonScale);
		}
	}
	bDomeMoved = false;
}

// ---------------------------------------------------------------------------------------------------------- who flies

void ARocketFlightView::TickPassenger(APlayerController* PC, ACH_Prisoner* Me, const FRYFlightState& Flight, const FRocketFlightRow& Set, float DeltaSeconds)
{
	const USceneComponent* Hull = Site->GetRocketRoot();
	const FTransform At = Hull->GetComponentTransform();
	const float PadYaw = static_cast<float>(Site->GetPadRoot()->GetComponentRotation().Yaw);
	if (!bHasView)
	{
		if (!Me || Site->GetFlightSeconds() < Set.IgnitionSeconds + Set.PassengerSeatSeconds)
		{
			return;
		}
		// From exactly where his eyes are now: the camera manager still has the picture before, and the rocket is fast
		FMinimalViewInfo Eyes;
		Me->CalcCamera(0.f, Eyes);
		const FVector Eye = At.InverseTransformPosition(Eyes.Location);
		const float EyePitch = FRotator::NormalizeAxis(Eyes.Rotation.Pitch);
		const float EyeYaw = FRotator::NormalizeAxis(Eyes.Rotation.Yaw - PadYaw);
		const float ToDoor = EyeYaw + FMath::FindDeltaAngleDegrees(EyeYaw, DoorYaw); // the shorter way round

		Way.Reset();
		Way.AddPoint(0.f, Eye);
		Way.AddPoint(0.34f, (Eye + DoorInside) * 0.5 + FVector(0.0, 0.0, 30.0)); // over the helm
		Way.AddPoint(0.56f, DoorInside);
		Way.AddPoint(0.76f, DoorOutside);
		Way.AddPoint(1.f, HullPlace);
		Look.Reset();
		Look.AddPoint(0.f, FVector(EyePitch, EyeYaw, Eyes.FOV));
		Look.AddPoint(0.34f, FVector(EyePitch * 0.3, FMath::Lerp(EyeYaw, ToDoor, 0.8f), Eyes.FOV));
		Look.AddPoint(0.56f, FVector(-3.0, ToDoor, Eyes.FOV));
		Look.AddPoint(0.76f, FVector(-24.0, ToDoor + 26.f, FMath::Lerp(Eyes.FOV, OutsideFov, 0.4f)));
		Look.AddPoint(1.f, FVector(LookDown, ToDoor + 90.f, OutsideFov));
		for (FInterpCurveVector* Curve : { &Way, &Look })
		{
			for (FInterpCurvePoint<FVector>& Point : Curve->Points)
			{
				Point.InterpMode = CIM_CurveAuto;
			}
			Curve->AutoSetTangents(0.f, true);
		}
		// The view starts inside his own head
		PC->HiddenActors.AddUnique(Me);
		TArray<AActor*> InHisHands;
		Me->GetAttachedActors(InHisHands);
		for (AActor* Thing : InHisHands)
		{
			PC->HiddenActors.AddUnique(Thing);
		}
		TakeView(PC, 0.f);
	}
	Moved += DeltaSeconds;

	const float Share = FMath::Clamp(Moved / FMath::Max(0.5f, Set.PassengerMoveSeconds), 0.f, 1.f);
	const FVector Seen = Look.Eval(Share);
	const float Up = FMath::SmoothStep(LookUpFrom, LookUpTo, Flight.Climbed);
	const float Pitch = FMath::Lerp(static_cast<float>(Seen.X), LookOut, Up);
	const float Turn = 1.5f * FMath::Max(0.f, Moved - Set.PassengerMoveSeconds); // slowly round, so that the picture never stands still
	SetActorLocationAndRotation(At.TransformPosition(Way.Eval(Share)), FRotator(Pitch, PadYaw + static_cast<float>(Seen.Y) + Turn, 0.f));
	GetCameraComponent()->SetFieldOfView(FMath::Lerp(static_cast<float>(Seen.Z), SpaceFov, Up));
	TickSky(Flight);
}

void ARocketFlightView::FindSky()
{
	bSkyFound = true;
	for (TActorIterator<AIslandAtmosphereController> It(GetWorld()); It; ++It)
	{
		Atmosphere = *It;
		AddTickPrerequisiteActor(*It); // it sets all of this anew in every tick
		break;
	}
	for (TActorIterator<ASkyAtmosphere> It(GetWorld()); It; ++It)
	{
		Sky = It->GetComponent();
		SkyBefore = Sky.IsValid() ? Sky->SkyLuminanceFactor : FLinearColor::White;
		break;
	}
	for (TActorIterator<AVolumetricCloud> It(GetWorld()); It; ++It)
	{
		Clouds = It->FindComponentByClass<UVolumetricCloudComponent>();
		break;
	}

	// The sea goes on: four planes round the island's own one, in the same light
	const UStaticMeshComponent* Sea = nullptr;
	for (TActorIterator<AStaticMeshActor> It(GetWorld()); It && !Sea; ++It)
	{
		const UStaticMeshComponent* Mesh = It->GetStaticMeshComponent();
		if (Mesh && Mesh->GetStaticMesh() && Mesh->GetStaticMesh()->GetName().StartsWith(TEXT("SM_Ocean")))
		{
			Sea = Mesh;
		}
	}
	if (!Sea || !SeaPlane)
	{
		return;
	}
	const FBox Has = Sea->Bounds.GetBox();
	const double Z = Has.Max.Z;
	const FBox2D Strips[] = {
		FBox2D(FVector2D(-FarSeaReach, Has.Max.Y), FVector2D(FarSeaReach, FarSeaReach)),
		FBox2D(FVector2D(-FarSeaReach, -FarSeaReach), FVector2D(FarSeaReach, Has.Min.Y)),
		FBox2D(FVector2D(-FarSeaReach, Has.Min.Y), FVector2D(Has.Min.X, Has.Max.Y)),
		FBox2D(FVector2D(Has.Max.X, Has.Min.Y), FVector2D(FarSeaReach, Has.Max.Y)) };
	for (const FBox2D& Strip : Strips)
	{
		UStaticMeshComponent* Plane = NewObject<UStaticMeshComponent>(this);
		Plane->SetMobility(EComponentMobility::Movable);
		Plane->SetStaticMesh(SeaPlane);
		Plane->SetMaterial(0, SeaMaterial ? SeaMaterial.Get() : Sea->GetMaterial(0));
		Plane->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Plane->SetCastShadow(false);
		Plane->SetCanEverAffectNavigation(false);
		Plane->bAffectDistanceFieldLighting = false;
		Plane->bAffectDynamicIndirectLighting = false;
		Plane->LightingChannels = Sea->LightingChannels;
		const FVector2D Size = Strip.GetSize(), Middle = Strip.GetCenter();
		Plane->SetWorldTransform(FTransform(FQuat::Identity, FVector(Middle.X, Middle.Y, Z), FVector(Size.X / 100.0, Size.Y / 100.0, 1.0)));
		Plane->RegisterComponent();
		FarSea.Add(Plane);
	}
}

void ARocketFlightView::TickSky(const FRYFlightState& Flight)
{
	if (!bSkyFound)
	{
		FindSky();
	}
	const float Left = 1.f - Flight.Space;
	if (Sky.IsValid())
	{
		Sky->SetSkyLuminanceFactor(SkyBefore * FMath::Square(Left));
	}
	if (Clouds.IsValid() && Clouds->IsVisible() && Flight.Height > CloudsUntil)
	{
		Clouds->SetVisibility(false); // he looks down now, they are above him
	}
	const AIslandAtmosphereController* Of = Atmosphere.Get();
	if (!Of)
	{
		return;
	}
	if (Of->SkyLight && Of->SkyLight->GetLightComponent())
	{
		Of->SkyLight->GetLightComponent()->SetIntensity(Of->SkyLight->GetLightComponent()->Intensity * FMath::Lerp(0.4f, 1.f, Left));
	}
	if (Of->HeightFog && Of->HeightFog->GetComponent())
	{
		Of->HeightFog->GetComponent()->SetFogDensity(Of->HeightFog->GetComponent()->FogDensity * Left);
	}

	const FVector Eye = GetActorLocation();
	AStaticMeshActor* Dome = Of->NightStarDome;
	UStaticMeshComponent* Stars = Dome ? Dome->GetStaticMeshComponent() : nullptr;
	if (!bDomeMoved)
	{
		bDomeMoved = true;
		DomeBefore = Dome ? Dome->GetActorTransform() : FTransform::Identity;
		SunScale = Of->CelestialSun ? Of->CelestialSun->GetActorScale3D() : FVector::OneVector;
		MoonScale = Of->CelestialMoon ? Of->CelestialMoon->GetActorScale3D() : FVector::OneVector;
		if (Stars)
		{
			Stars->SetMobility(EComponentMobility::Movable);
		}
	}
	if (Stars && Stars->GetStaticMesh())
	{
		const double Radius = FMath::Max(1.0, static_cast<double>(Stars->GetStaticMesh()->GetBounds().SphereRadius));
		Dome->SetActorLocation(Eye);
		Dome->SetActorScale3D(FVector(StarDistance / Radius));
		if (Flight.Height > StarsFrom)
		{
			Dome->SetActorHiddenInGame(false);
			Stars->SetVisibility(true);
		}
	}
	auto Carry = [&Eye, Of](AStaticMeshActor* Disc, const ALight* Light, const FVector& Scale, double Near)
	{
		if (Disc && Light)
		{
			Disc->SetActorLocation(Eye - Light->GetActorForwardVector() * DiscDistance);
			Disc->SetActorScale3D(Scale * (DiscDistance / FMath::Max(1.0, Near)));
		}
	};
	Carry(Of->CelestialSun, Of->SunLight, SunScale, Of->CelestialOrbitDistance);
	Carry(Of->CelestialMoon, Of->MoonLight, MoonScale, Of->CelestialOrbitDistance * 0.9);
}

// ---------------------------------------------------------------------------------------------------------- who stays

bool ARocketFlightView::IsFree(const FVector& From, const FVector& To, const AActor* Ignored) const
{
	FCollisionQueryParams Params(SCENE_QUERY_STAT(RocketFlightView), false, Ignored);
	return !GetWorld()->LineTraceTestByChannel(From, To, ECC_Visibility, Params);
}

bool ARocketFlightView::FindPlaceBehind(const ACH_Prisoner* Me, FVector& Out) const
{
	const FTransform Pad = Site->GetPadRoot()->GetComponentTransform();
	const FVector Head = Me->GetPawnViewLocation();
	const FVector Away = (Head - Pad.GetLocation()).GetSafeNormal2D();
	// The rocket leans over to its back side: from there it would pass over his head and the view would spin round
	if (FVector::DotProduct(Head - Pad.GetLocation(), -Pad.GetUnitAxis(EAxis::Y)) > 2000.0 || Away.IsNearlyZero())
	{
		return false;
	}
	Out = Head + Away * 250.0 + FVector(0.0, 0.0, 130.0);
	const FVector Rim = Pad.GetLocation() + FVector(0.0, 0.0, 6000.0);
	return IsFree(Head, Out, Me) && IsFree(Out, Rim, Me) && IsFree(Out, Rim + FVector(0.0, 0.0, 14000.0), Me);
}

FVector ARocketFlightView::FindPlaceAtCrater(const FVector& Near) const
{
	const FTransform Pad = Site->GetPadRoot()->GetComponentTransform();
	const FVector Middle = Pad.GetLocation();
	const FVector Front = Pad.GetUnitAxis(EAxis::Y);
	const FVector Rim = Middle + FVector(0.0, 0.0, 6000.0);
	FVector Best = Middle + Front * CraterDistance + FVector(0.0, 0.0, 6000.0);
	double BestTurn = TNumericLimits<double>::Max();
	const FVector ToHim = (Near - Middle).GetSafeNormal2D();
	for (int32 i = 0; i < CraterPlaces; ++i)
	{
		const FVector Way2D = Front.RotateAngleAxis(360.0 * i / CraterPlaces, FVector::UpVector);
		const double Turn = 1.0 - FVector::DotProduct(Way2D, ToHim.IsNearlyZero() ? Front : ToHim);
		if (FVector::DotProduct(Way2D, Front) < -0.05 || Turn >= BestTurn)
		{
			continue; // behind it the rocket would fly over the watcher's head
		}
		const FVector Over = Middle + Way2D * CraterDistance + FVector(0.0, 0.0, 12000.0);
		FHitResult Ground;
		const bool bHit = GetWorld()->LineTraceSingleByChannel(Ground, Over, Over - FVector(0.0, 0.0, 16000.0), ECC_Visibility, FCollisionQueryParams(SCENE_QUERY_STAT(RocketFlightView), false));
		const double Z = FMath::Max((bHit ? Ground.ImpactPoint.Z : Middle.Z) + 700.0, Middle.Z + 1200.0);
		const FVector Place(Over.X, Over.Y, Z);
		if (IsFree(Place, Rim, nullptr) && IsFree(Place, Rim + FVector(0.0, 0.0, 14000.0), nullptr))
		{
			Best = Place;
			BestTurn = Turn;
		}
	}
	return Best;
}

void ARocketFlightView::TickWatcher(APlayerController* PC, ACH_Prisoner* Me, const FRYFlightState& Flight, const FRocketFlightRow& Set, float DeltaSeconds)
{
	const double Now = GetWorld()->GetTimeSeconds();
	bool bTakes = false;
	float Blend = 0.f;
	if (!bHasView)
	{
		if (Me && (Me->IsAdminSpectating() || Me->IsAdminFlying()))
		{
			return; // he goes where he likes
		}
		if (DarkAt >= 0.0)
		{
			if (Now < DarkAt)
			{
				return;
			}
			SetActorLocation(FindPlaceAtCrater(Me ? Me->GetActorLocation() : PC->PlayerCameraManager->GetCameraLocation()));
			PC->PlayerCameraManager->StartCameraFade(1.f, 0.f, FadeIn, FLinearColor::Black, false, false);
			bTakes = true;
		}
		else if (Flight.Height < Set.WatchFromHeight)
		{
			return;
		}
		else if (FVector Place; Me && !Me->IsSeated() && !Me->IsTased() && FindPlaceBehind(Me, Place))
		{
			SetActorLocation(Place);
			bTakes = true;
			Blend = 1.2f;
		}
		else
		{
			DarkAt = Now + FadeOut;
			Holder = PC;
			PC->PlayerCameraManager->StartCameraFade(0.f, 1.f, FadeOut, FLinearColor::Black, false, true);
			return;
		}
	}

	const FTransform Pad = Site->GetPadRoot()->GetComponentTransform();
	const FVector Goal = Pad.TransformPosition(FVector(Flight.Place.X, Flight.Place.Y, FMath::Max(Flight.Place.Z + 450.0, RimHeight)));
	const FVector To = Goal - GetActorLocation();
	SetActorRotation(To.Rotation());
	// Nearer the farther it is, but never so near that it cannot get lost at the end
	const float Fov = FMath::Clamp(static_cast<float>(FMath::RadiansToDegrees(2.0 * FMath::Atan(WatchHalfWidth / FMath::Max(1.0, To.Size())))), 24.f, 75.f);
	const float Wanted = FMath::Lerp(Fov, FMath::Max(Fov, 50.f), FMath::SmoothStep(0.78f, 1.f, Flight.Climbed));
	GetCameraComponent()->SetFieldOfView(bTakes ? Wanted : FMath::FInterpTo(GetCameraComponent()->FieldOfView, Wanted, DeltaSeconds, 2.5f));
	if (bTakes)
	{
		TakeView(PC, Blend);
	}
}

// ---------------------------------------------------------------------------------------------------------- both

void ARocketFlightView::TickShake(APlayerController* PC, const FRYFlightState& Flight, const FRocketFlightRow& Set)
{
	float Strength = Flight.Power;
	if (Part == EPart::Flies)
	{
		// Hard on the pad, softer on the way, nothing where there is no air
		Strength *= FMath::Lerp(1.f, 0.3f, FMath::SmoothStep(0.f, 0.35f, Flight.Climbed)) * (1.f - Flight.Space);
	}
	else
	{
		const double Far = FVector::Dist(PC->PlayerCameraManager->GetCameraLocation(), Site->GetRocketRoot()->GetComponentLocation());
		Strength *= static_cast<float>(1.0 / (1.0 + FMath::Square(Far / 3000.0)));
	}
	Strength *= FMath::Clamp(Set.ShakeScale, 0.f, 3.f);

	if (Strength < 0.01f)
	{
		if (Shake.IsValid())
		{
			PC->PlayerCameraManager->StopCameraShake(Shake.Get(), true);
			Shake.Reset();
		}
		return;
	}
	if (!Shake.IsValid() || Shake->IsFinished())
	{
		Holder = PC;
		Shake = PC->PlayerCameraManager->StartCameraShake(URYRocketCameraShake::StaticClass(), Strength);
	}
	if (Shake.IsValid())
	{
		Shake->ShakeScale = Strength;
	}
}
