#include "Escape/RocketEndingScene.h"

#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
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
#include "Escape/RocketFlightView.h"
#include "Escape/RocketSiteBase.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Player/CH_Prisoner.h"
#include "Tactile/RYTactileFX.h"
#include "UI/PC_PrisonerController_K2.h"
#include "UI/WBP_Cinema.h"

using namespace RYEnding;

namespace
{
	constexpr double DipSeconds = 0.35;
	/** The sun of the space shines along this way (pad space): over the camera's shoulder, low over the place of the crash */
	const FVector SunWay = FVector(0.60, 0.50, -0.55).GetSafeNormal();
	constexpr double StarDistance = 3.0e7;
	constexpr int32 NumStreaks = 46;
	constexpr double BlastFall = 1300.0;
	const FLinearColor MoonGrey(0.46f, 0.45f, 0.43f);

	double Ease(double Share) { return FMath::SmoothStep(0.0, 1.0, Share); }

	FVector Shaken(double Time, double Amount)
	{
		return FVector(FMath::Sin(Time * 71.0) + 0.6 * FMath::Sin(Time * 113.0), FMath::Sin(Time * 83.0 + 1.0), FMath::Sin(Time * 97.0 + 2.0) + 0.5 * FMath::Sin(Time * 131.0)) * Amount;
	}
}

ARocketEndingScene::ARocketEndingScene()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostPhysics;
	bReplicates = false;
	GetCameraComponent()->bConstrainAspectRatio = false;
}

void ARocketEndingScene::Begin(ARocketSiteBase* InSite)
{
	UWorld* World = InSite ? InSite->GetWorld() : nullptr;
	if (!World || !World->IsGameWorld())
	{
		return;
	}
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	Params.ObjectFlags |= RF_Transient;
	if (ARocketEndingScene* Scene = World->SpawnActor<ARocketEndingScene>(StaticClass(), InSite->GetPadRoot()->GetComponentTransform(), Params))
	{
		Scene->Site = InSite;
		Scene->AddTickPrerequisiteActor(InSite);
		for (TActorIterator<AIslandAtmosphereController> It(World); It; ++It)
		{
			Scene->Atmosphere = *It;
			Scene->AddTickPrerequisiteActor(*It); // it sets the sky anew in every tick
			break;
		}
		for (TActorIterator<ARocketLaunchFXController> It(World); It; ++It)
		{
			It->AddTickPrerequisiteActor(Scene); // the flames face the eye
		}
	}
}

void ARocketEndingScene::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	PutBack();
	Super::EndPlay(EndPlayReason);
}

FVector ARocketEndingScene::World(const FVector& OnPad) const
{
	return Site->GetPadRoot()->GetComponentTransform().TransformPosition(OnPad);
}

void ARocketEndingScene::PlayNear(const TCHAR* Path, float Volume, float Pitch) const
{
	// Heard as loud as it is seen: the sounds of the game do not reach so far
	URYTactileFX::Sound(this, URYTactileFX::FindSound(Path), ERYProcSfx::Thud, GetActorLocation() + GetActorForwardVector() * 150.0, Volume, Pitch);
}

UStaticMeshComponent* ARocketEndingScene::AddMesh(const TCHAR* Path, const TCHAR* Material)
{
	UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
	C->SetMobility(EComponentMobility::Movable);
	C->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, Path));
	if (Material)
	{
		C->SetMaterial(0, LoadObject<UMaterialInterface>(nullptr, Material));
	}
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetCanEverAffectNavigation(false);
	C->bAffectDistanceFieldLighting = false;
	C->RegisterComponent();
	return C;
}

void ARocketEndingScene::AddPuff(const FVector& At, double Size, float Opacity, float Age, const FLinearColor& Colour, int32 Look, float Roll)
{
	FRYPuff& P = Puffs.AddDefaulted_GetRef();
	P.At = At;
	P.Size = Size;
	P.Far = FVector::Dist(At, GetActorLocation());
	P.Opacity = Opacity * static_cast<float>(FMath::SmoothStep(0.2, 1.0, P.Far / (Size * 0.6 + 200.0)));
	P.Age = Age;
	P.Colour = Colour;
	P.Look = static_cast<float>(Look);
	P.Roll = Roll;
}

// ---------------------------------------------------------------------------------------------------------- every picture

void ARocketEndingScene::TakePicture(APlayerController* PC)
{
	bHasPicture = true;
	Holder = PC;
	// The view of the flight puts back what it has changed, then this one has the picture
	for (TActorIterator<ARocketFlightView> It(GetWorld()); It; ++It)
	{
		It->Destroy();
	}
	if (APC_PrisonerController_K2* K2 = Cast<APC_PrisonerController_K2>(PC))
	{
		K2->CloseAllWindows();
	}
	UWBP_Cinema::ShowGameScreen(PC, false);
	PC->SetIgnoreMoveInput(true);
	PC->SetIgnoreLookInput(true);

	Smoke = NewObject<UInstancedStaticMeshComponent>(this);
	Smoke->SetMobility(EComponentMobility::Movable);
	Smoke->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Art/VFX/Smoke/SM_SmokePuff.SM_SmokePuff")));
	Smoke->SetMaterial(0, LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Art/VFX/Rocket/M_RocketSmoke.M_RocketSmoke")));
	Smoke->SetNumCustomDataFloats(RYSmokeQuads::Numbers);
	Smoke->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Smoke->SetCanEverAffectNavigation(false);
	Smoke->SetCastShadow(false);
	Smoke->RegisterComponent();
}

void ARocketEndingScene::PutBack()
{
	if (Screen)
	{
		Screen->RemoveFromParent();
		Screen = nullptr;
	}
	if (bSpace)
	{
		if (Sky.IsValid())
		{
			Sky->SetSkyLuminanceFactor(SkyBefore);
		}
		if (Clouds.IsValid())
		{
			Clouds->SetVisibility(true);
		}
		if (AIslandAtmosphereController* Of = Atmosphere.Get())
		{
			Of->SetSceneSky(EIslandAtmospherePreset::AutoRuntime);
			if (Of->NightStarDome)
			{
				Of->NightStarDome->SetActorTransform(DomeBefore);
			}
		}
	}
	bSpace = false;
	if (APlayerController* PC = Holder.Get(); PC && bHasPicture)
	{
		for (const TWeakObjectPtr<AActor>& Who : Hidden)
		{
			PC->HiddenActors.Remove(Who.Get());
		}
		PC->SetIgnoreMoveInput(false);
		PC->SetIgnoreLookInput(false);
		UWBP_Cinema::ShowGameScreen(PC, true);
		if (PC->GetViewTarget() == this && PC->GetPawn())
		{
			PC->SetViewTarget(PC->GetPawn());
		}
	}
	bHasPicture = false;
}

void ARocketEndingScene::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const ARocketSiteBase* Rocket = Site.Get();
	APlayerController* PC = GetWorld()->GetFirstPlayerController();
	if (!Rocket || !PC || !PC->IsLocalController() || !PC->PlayerCameraManager)
	{
		return;
	}
	const FRocketFlightRow& Set = FRocketFlightRow::Get();
	const ERYRocketEnding Ending = Rocket->GetEnding();
	const double Now = Rocket->GetFlightSeconds();
	const double In = Now - SceneFrom(Ending, Set);
	const bool bOver = Rocket->IsFlightOver();
	if (!Screen && !bOver)
	{
		Screen = UWBP_Cinema::Show(PC);
	}
	const double T = Now - Set.Total();
	if (Screen)
	{
		// Dark for a moment where the place changes: into the scene, and onto the moon
		double Black = 1.0 - FMath::Abs(In - DipSeconds) / DipSeconds;
		if (Ending == ERYRocketEnding::Moon)
		{
			Black = FMath::Max(Black, 1.0 - FMath::Abs(T - FallAt) / 0.12);
		}
		Screen->SetBlack(static_cast<float>(Black));

		if (const int32 By = BeepsBy(Ending, Now, Set); By != Beeps)
		{
			if (By > 0 && By > Beeps)
			{
				BeepSeen = Now;
				PlayNear(TEXT("/Game/Audio/Environment/SFX_Rocket_Alarm.SFX_Rocket_Alarm"), 0.8f, 1.f + FMath::Min(0.25f, By * 0.012f));
				URYTactileFX::Flash(this, Rocket->GetRocketRoot()->GetComponentTransform().TransformPosition(FVector(0.0, 330.0, 620.0)), FLinearColor(1.f, 0.06f, 0.03f), 60000.f, 1500.f, 0.16f);
			}
			Beeps = By;
		}
		const bool bCrashed = Ending == ERYRocketEnding::Moon ? T >= CrashAt : Now >= BlastAt(Set);
		const bool bLit = BeepSeen >= 0.0 && Now - BeepSeen < 0.5 && !bCrashed;
		Screen->SetLine(TEXT("BİP BİP BİP"), !bLit ? FString() : Ending == ERYRocketEnding::Moon ? TEXT("UYARI! ÇARPIŞMA YAKIN!") : TEXT("UYARI! MOTOR ARIZASI!"));
		if (bOver)
		{
			Screen->RemoveFromParent(); // the picture stays behind the end screen
			Screen = nullptr;
		}
	}
	if (!bHasPicture)
	{
		if (In < DipSeconds)
		{
			return;
		}
		TakePicture(PC);
	}
	Puffs.Reset();
	if (Ending == ERYRocketEnding::Moon)
	{
		TickMoon(FMath::Max(0.0, T), DeltaSeconds);
	}
	else
	{
		if (Now >= BlastAt(Set) && Pieces.Num() == 0)
		{
			BreakUp(PC);
		}
		TickBlast(Now - BlastAt(Set));
	}
	RYSmokeQuads::Draw(Smoke, Puffs, GetActorLocation(), GetActorUpVector(), Store);
	if (PC->GetViewTarget() != this)
	{
		PC->SetViewTarget(this);
	}
}

// ---------------------------------------------------------------------------------------------------------- the moon

void ARocketEndingScene::SetUpSpace()
{
	bSpace = true;
	Moon = AddMesh(TEXT("/Game/Art/VFX/Space/SM_SpaceMoon.SM_SpaceMoon"));
	Moon->SetWorldTransform(FTransform(Site->GetPadRoot()->GetComponentQuat(), World(MoonAt), FVector(MoonRadius / 100.0)));
	Earth = AddMesh(TEXT("/Game/Art/VFX/Space/SM_SpaceEarth.SM_SpaceEarth"));
	Earth->SetCastShadow(false);
	StreakLook = UMaterialInstanceDynamic::Create(LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Art/VFX/Space/M_SpaceStreak.M_SpaceStreak")), this);
	for (int32 i = 0; i < NumStreaks; ++i)
	{
		UStaticMeshComponent* Streak = AddMesh(TEXT("/Game/Art/VFX/Space/SM_SpaceStreak.SM_SpaceStreak"));
		Streak->SetMaterial(0, StreakLook);
		Streak->SetCastShadow(false);
		Streak->SetVisibility(false);
		Streaks.Add(Streak);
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
	if (AIslandAtmosphereController* Of = Atmosphere.Get())
	{
		Of->SetSceneSky(EIslandAtmospherePreset::Day_Noon);
		if (Of->NightStarDome)
		{
			DomeBefore = Of->NightStarDome->GetActorTransform();
			Of->NightStarDome->GetStaticMeshComponent()->SetMobility(EComponentMobility::Movable);
		}
	}
}

void ARocketEndingScene::HoldSpaceSky()
{
	if (Sky.IsValid())
	{
		Sky->SetSkyLuminanceFactor(FLinearColor::Black);
	}
	if (Clouds.IsValid() && Clouds->IsVisible())
	{
		Clouds->SetVisibility(false);
	}
	const AIslandAtmosphereController* Of = Atmosphere.Get();
	if (!Of)
	{
		return;
	}
	if (ULightComponent* Sun = Of->SunLight ? Of->SunLight->GetLightComponent() : nullptr)
	{
		Of->SunLight->SetActorRotation(Site->GetPadRoot()->GetComponentTransform().TransformVectorNoScale(SunWay).Rotation());
		Sun->SetIntensity(7.f);
		Sun->SetLightColor(FLinearColor(1.f, 0.96f, 0.90f));
	}
	if (Of->SkyLight && Of->SkyLight->GetLightComponent())
	{
		Of->SkyLight->GetLightComponent()->SetIntensity(0.22f);
	}
	if (Of->HeightFog && Of->HeightFog->GetComponent())
	{
		Of->HeightFog->GetComponent()->SetFogDensity(0.f);
	}
	for (AStaticMeshActor* Disc : { Of->CelestialSun.Get(), Of->CelestialMoon.Get() })
	{
		if (Disc)
		{
			Disc->SetActorHiddenInGame(true); // the next tick of the island's sky decides anew
		}
	}
	if (AStaticMeshActor* Dome = Of->NightStarDome)
	{
		UStaticMeshComponent* Stars = Dome->GetStaticMeshComponent();
		const double Radius = Stars->GetStaticMesh() ? FMath::Max(1.0, static_cast<double>(Stars->GetStaticMesh()->GetBounds().SphereRadius)) : 1.0;
		Dome->SetActorLocation(GetActorLocation());
		Dome->SetActorScale3D(FVector(StarDistance / Radius));
		Dome->SetActorHiddenInGame(false);
		Stars->SetVisibility(true);
		Stars->SetCustomPrimitiveDataFloat(0, 1.f);
		Stars->SetCustomPrimitiveDataFloat(1, 1.f);
	}
}

void ARocketEndingScene::ShowStreaks(double T)
{
	const double Rush = FMath::Clamp((T - RushAt) / RushSeconds, 0.0, 1.0);
	const bool bShown = Rush > 0.08 && T < FallAt;
	StreakLook->SetScalarParameterValue(TEXT("Glow"), static_cast<float>(9.0 * FMath::SmoothStep(0.08, 0.6, Rush)));
	const FVector Middle = Site->GetFlight().Place;
	const FQuat Pad = Site->GetPadRoot()->GetComponentQuat();
	constexpr double Row = 42000.0;
	const double Run = 26000.0 * (T - RushAt) * Rush;
	for (int32 i = 0; i < Streaks.Num(); ++i)
	{
		Streaks[i]->SetVisibility(bShown);
		if (!bShown)
		{
			continue;
		}
		FRandomStream Dice(i * 7919 + 3);
		const double Angle = Dice.FRand() * UE_TWO_PI, Out = 1300.0 + 5200.0 * Dice.FRand();
		const double Along = Row - FMath::Fmod(Dice.FRand() * Row + Run, Row) - 6000.0;
		Streaks[i]->SetWorldTransform(FTransform(Pad, World(FVector(Middle.X + Along, Middle.Y + FMath::Cos(Angle) * Out, Middle.Z + FMath::Sin(Angle) * Out)),
			FVector(FMath::Lerp(4.0, 42.0, Rush), 5.0 + Out * 0.0045, 5.0 + Out * 0.0045)));
	}
}

void ARocketEndingScene::AddMoonDust(double Since)
{
	// Thrown up in a ring, it comes down slowly; nothing holds it back
	constexpr double Life = 5.2, Weight = 260.0;
	for (int32 i = 0; i < 64 && Since < Life; ++i)
	{
		FRandomStream Dice(i * 7919 + 11);
		const double Angle = Dice.FRand() * UE_TWO_PI, Out = Dice.FRandRange(180.f, 760.f), Up = Dice.FRandRange(60.f, 560.f);
		const double Way = 60.0 + Out * (1.0 - FMath::Exp(-1.1 * Since)) / 1.1;
		const double High = FMath::Max(25.0, Up * Since - 0.5 * Weight * Since * Since) - Way * Way / (2.0 * MoonRadius);
		const double Old = Since / Life;
		AddPuff(World(CrashSpot + FVector(FMath::Cos(Angle) * Way, FMath::Sin(Angle) * Way, High)), FMath::Lerp(150.0, 620.0, FMath::Sqrt(Old)),
			static_cast<float>(0.72 * FMath::Min(1.0, Since / 0.08) * FMath::Pow(1.0 - Old, 1.3)), static_cast<float>(Old), MoonGrey * Dice.FRandRange(0.75f, 1.15f), Dice.RandRange(0, 7), static_cast<float>(Angle + Since * 0.2));
	}
	// Fire at the first moment, then a thin smoke out of the motor that stands up in the air
	for (int32 i = 0; i < 12 && Since < 0.7; ++i)
	{
		FRandomStream Dice(i * 7919 + 23);
		const double Old = Since / 0.7;
		const FVector Way(Dice.FRandRange(-1.f, 1.f), Dice.FRandRange(-1.f, 1.f), Dice.FRandRange(0.1f, 1.f));
		AddPuff(World(CrashSpot + Way * (520.0 * FMath::Sqrt(Old))), FMath::Lerp(180.0, 460.0, Old), static_cast<float>(0.9 * (1.0 - Old)), static_cast<float>(Old * 0.8), FMath::Lerp(FLinearColor(7.f, 2.9f, 0.6f), FLinearColor(1.9f, 0.4f, 0.05f), static_cast<float>(Old)), Dice.RandRange(0, 7), static_cast<float>(i));
	}
	const FVector Motor = Site->GetRocketRoot()->GetComponentTransform().TransformPosition(FVector(0.0, 0.0, 10.0));
	for (int32 i = 0; i < 14; ++i)
	{
		constexpr double Long = 4.2;
		const double Run = Since / Long + i / 14.0, Old = FMath::Frac(Run), Born = Since - Old * Long;
		if (Born < 0.0)
		{
			continue;
		}
		FRandomStream Dice(FMath::FloorToInt32(Run) * 14 + i);
		AddPuff(Motor + FVector(Dice.FRandRange(-40.f, 40.f) + 45.0 * Old * Long, Dice.FRandRange(-40.f, 40.f), 40.0 + 115.0 * Old * Long), FMath::Lerp(75.0, 330.0, Old),
			static_cast<float>(0.42 * FMath::Min(1.0, Old / 0.08) * (1.0 - Old)), static_cast<float>(Old), FLinearColor(0.13f, 0.125f, 0.12f), Dice.RandRange(0, 7), static_cast<float>(i + Old));
	}
}

void ARocketEndingScene::TickMoon(double T, float DeltaSeconds)
{
	if (!bSpace)
	{
		SetUpSpace();
	}
	const FVector Hull = Site->GetFlight().Place + Site->GetFlight().Tilt.GetUpVector() * HullMiddle;
	const FQuat Pad = Site->GetPadRoot()->GetComponentQuat();
	FVector Eye, Target;
	double Fov = 55.0, Shake = 0.0;
	FVector EarthPlace;
	double EarthSize;
	if (T < RushAt)
	{
		// Round it, slowly: first the earth behind it, at the end the way ahead and the moon
		const double Share = T / RushAt;
		const double Angle = FMath::DegreesToRadians(FMath::Lerp(-62.0, -128.0, Ease(Share)));
		Eye = Hull + FVector(FMath::Cos(Angle) * 1950.0, FMath::Sin(Angle) * 1950.0, FMath::Lerp(120.0, 470.0, Ease(Share)));
		Target = Hull + FVector(FMath::Lerp(0.0, 260.0, Ease(Share)), 0.0, FMath::Lerp(-60.0, 20.0, Share));
		Fov = 58.0;
		EarthPlace = SpaceAt + FVector(-26000.0, 74000.0, -21000.0);
		EarthSize = 21000.0;
	}
	else if (T < FallAt)
	{
		// Behind it, the moon grows before its nose
		const double Rush = (T - RushAt) / RushSeconds, Blend = Ease(FMath::Min(1.0, Rush / 0.22));
		const double Angle = FMath::DegreesToRadians(-128.0);
		const FVector Before = FVector(FMath::Cos(Angle) * 1950.0, FMath::Sin(Angle) * 1950.0, 470.0);
		Eye = Hull + FMath::Lerp(Before, FVector(-1750.0, -520.0, 430.0), Blend);
		Target = Hull + FMath::Lerp(FVector(260.0, 0.0, 20.0), FVector(3000.0, 0.0, 60.0), Blend);
		Fov = FMath::Lerp(58.0, 84.0, Rush * Rush);
		Shake = 9.0 * Rush * Rush;
		EarthPlace = SpaceAt + FVector(-26000.0, 74000.0, -21000.0);
		EarthSize = 21000.0;
	}
	else
	{
		const double Since = T - CrashAt;
		const double Back = Ease(FMath::Clamp((Since - 0.8) / StandSeconds, 0.0, 1.0));
		Eye = CrashSpot + FMath::Lerp(FVector(-560.0, -1720.0, 170.0), FVector(-880.0, -2150.0, 420.0), Back);
		Target = CrashSpot + FMath::Lerp(FVector(-130.0, 0.0, 480.0), FVector(-60.0, 0.0, 400.0), Back);
		// The eye finds it up in the sky and follows it down
		Target = FMath::Lerp(Hull, Target, Ease(FMath::Clamp((Since + 0.55) / 0.6, 0.0, 1.0)));
		Fov = 60.0;
		Shake = Since >= 0.0 ? 26.0 * FMath::Exp(-Since * 3.2) : 3.0;
		EarthPlace = CrashSpot + FVector(25000.0, 66000.0, 18500.0);
		EarthSize = 8200.0;
		if (Since >= 0.0)
		{
			if (!bHit)
			{
				bHit = true;
				PlayNear(TEXT("/Game/Audio/Environment/SFX_Rocket_Crash.SFX_Rocket_Crash"), 1.f);
				URYTactileFX::Flash(this, World(CrashSpot + FVector(0.0, -250.0, 260.0)), FLinearColor(1.f, 0.55f, 0.2f), 400000.f, 4200.f, 0.55f);
				URYTactileFX::Burst(this, World(CrashSpot + FVector(0.0, 0.0, 60.0)), FVector::UpVector, FRYBurstParams::Sparks(24));
			}
			AddMoonDust(Since);
		}
	}
	Eye += Shaken(T, Shake * 0.6);
	Target += Shaken(T + 5.0, Shake);
	SetActorLocationAndRotation(World(Eye), (World(Target) - World(Eye)).Rotation());
	GetCameraComponent()->SetFieldOfView(static_cast<float>(Fov));
	Earth->SetWorldTransform(FTransform(Pad * FQuat(FVector(0.2, 0.1, 1.0).GetSafeNormal(), 1.9 + T * 0.004), World(EarthPlace), FVector(EarthSize / 100.0)));
	ShowStreaks(T);
	HoldSpaceSky();
}

// ---------------------------------------------------------------------------------------------------------- the explosion

void ARocketEndingScene::BreakUp(APlayerController* PC)
{
	const FTransform Root = Site->GetRocketRoot()->GetComponentTransform();
	BlastPlace = Root.TransformPosition(FVector(0.0, 0.0, HullMiddle));
	int32 Seed = 0;
	for (const TArray<UStaticMeshComponent*>& Meshes : Site->GetPieces())
	{
		FPiece& Piece = Pieces.AddDefaulted_GetRef();
		FBox Box(ForceInit);
		for (UStaticMeshComponent* Mesh : Meshes)
		{
			if (Mesh && Mesh->GetStaticMesh())
			{
				Piece.Meshes.Add(Mesh);
				Piece.Before.Add(Mesh->GetComponentTransform());
				Box += Mesh->Bounds.GetBox();
			}
		}
		FRandomStream Dice(++Seed * 7919);
		Piece.Middle = Box.IsValid ? Box.GetCenter() : BlastPlace;
		const FVector Out = ((Piece.Middle - BlastPlace) / 260.0 + Dice.GetUnitVector() * 0.9 + FVector(0.0, 0.0, 0.45)).GetSafeNormal();
		Piece.Speed = Out * Dice.FRandRange(2300.f, 4300.f) + FVector(0.0, 0.0, 900.0);
		Piece.Axis = Dice.GetUnitVector();
		Piece.Spin = Dice.FRandRange(2.5f, 7.f);
	}
	// Who sat in it is not looked for among the pieces
	for (TActorIterator<ARocketChair> It(GetWorld()); It; ++It)
	{
		Hidden.Add(*It);
	}
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		if (ARocketChair::SatOn(*It))
		{
			Hidden.Add(*It);
			TArray<AActor*> WithHim;
			It->GetAttachedActors(WithHim);
			for (AActor* Thing : WithHim)
			{
				Hidden.Add(Thing);
			}
		}
	}
	for (const TWeakObjectPtr<AActor>& Who : Hidden)
	{
		PC->HiddenActors.AddUnique(Who.Get());
	}
	PlayNear(TEXT("/Game/Audio/Environment/SFX_Rocket_Explosion.SFX_Rocket_Explosion"), 1.f);
	URYTactileFX::Flash(this, BlastPlace, FLinearColor(1.f, 0.62f, 0.26f), 9000000.f, 26000.f, 1.3f);
}

FVector ARocketEndingScene::WayOf(const FPiece& Piece, double Since)
{
	constexpr double Drag = 0.55;
	return Piece.Speed * ((1.0 - FMath::Exp(-Drag * Since)) / Drag) - FVector(0.0, 0.0, 0.5 * BlastFall * Since * Since);
}

void ARocketEndingScene::AddBlast(double Since)
{
	const FLinearColor Dark(0.085f, 0.08f, 0.078f);
	const auto Burning = [&Dark](double Age, double Cools)
	{
		const float Hot = static_cast<float>(FMath::Exp(-Age / Cools));
		return FMath::Lerp(Dark, FMath::Lerp(FLinearColor(1.9f, 0.36f, 0.04f), FLinearColor(7.5f, 2.9f, 0.55f), Hot), FMath::Min(1.f, Hot * 1.7f));
	};
	// The ball of fire that turns to smoke and hangs there
	constexpr double Life = 9.0;
	for (int32 i = 0; i < 78 && Since < Life; ++i)
	{
		FRandomStream Dice(i * 7919 + 41);
		const FVector Way = Dice.GetUnitVector();
		const double Reach = 1900.0 * FMath::Pow(static_cast<double>(Dice.FRand()), 0.5);
		const double Old = Since / Life;
		AddPuff(BlastPlace + Way * (Reach * (1.0 - FMath::Exp(-4.2 * Since))) + FVector(60.0, -30.0, 110.0) * Since, FMath::Lerp(620.0, 2100.0, 1.0 - FMath::Exp(-2.4 * Since)) * Dice.FRandRange(0.75f, 1.2f),
			static_cast<float>(0.85 * FMath::Min(1.0, Since / 0.05) * FMath::Pow(1.0 - Old, 0.9)), static_cast<float>(Old), Burning(Since, Dice.FRandRange(0.35f, 0.8f)), Dice.RandRange(0, 7), static_cast<float>(i + Since * 0.12));
	}
	// Every piece draws its own trail
	constexpr double Every = 0.075, TrailUntil = 2.4, TrailLife = 2.6;
	for (int32 p = 0; p < Pieces.Num(); ++p)
	{
		const int32 First = FMath::Max(1, FMath::CeilToInt32((Since - TrailLife) / Every)), Last = FMath::FloorToInt32(FMath::Min(Since, TrailUntil) / Every);
		for (int32 i = First; i <= Last; ++i)
		{
			const double Born = i * Every, Age = Since - Born, Old = Age / TrailLife;
			FRandomStream Dice(p * 1009 + i * 7919);
			AddPuff(Pieces[p].Middle + WayOf(Pieces[p], Born) + FVector(0.0, 0.0, 60.0) * Age, FMath::Lerp(130.0, 470.0, FMath::Sqrt(Old)),
				static_cast<float>(0.6 * FMath::Pow(1.0 - Old, 1.2) * (1.0 - Born / (TrailUntil * 1.3))), static_cast<float>(Old), Burning(Age, 0.22), Dice.RandRange(0, 7), static_cast<float>(i));
		}
	}
}

void ARocketEndingScene::TickBlast(double Since)
{
	const FRYFlightState& Flight = Site->GetFlight();
	const FVector Hull = Flight.Place + Flight.Tilt.GetUpVector() * HullMiddle;
	// A free place in the air beside the crater; it follows the rocket and stays with the cloud
	const FVector Eye = FVector(4300.0, 8200.0, 11800.0) + FVector(-90.0, 60.0, 40.0) * Since;
	const double Shake = Since >= 0.0 ? 70.0 * FMath::Exp(-Since * 2.6) : 4.0;
	const FVector Falls(0.0, 0.0, Since > 0.0 ? -900.0 * Ease(FMath::Min(1.0, Since / 4.0)) : 0.0);
	SetActorLocationAndRotation(World(Eye), (World(Hull + Falls + Shaken(Since, Shake)) - World(Eye)).Rotation());
	GetCameraComponent()->SetFieldOfView(static_cast<float>(FMath::Lerp(44.0, 58.0, Ease(FMath::Clamp((Since + 0.3) / 0.9, 0.0, 1.0)))));
	if (Since < 0.0)
	{
		return;
	}
	for (const FPiece& Piece : Pieces)
	{
		const FQuat Turned(Piece.Axis, Piece.Spin * Since);
		const FVector Way = WayOf(Piece, Since);
		for (int32 i = 0; i < Piece.Meshes.Num(); ++i)
		{
			if (UStaticMeshComponent* Mesh = Piece.Meshes[i].Get())
			{
				const FTransform& Before = Piece.Before[i];
				Mesh->SetWorldLocationAndRotation(Piece.Middle + Turned.RotateVector(Before.GetLocation() - Piece.Middle) + Way, Turned * Before.GetRotation());
			}
		}
	}
	AddBlast(Since);
}
