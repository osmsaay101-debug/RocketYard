#include "Environment/IslandAmbienceDirector.h"
#include "Activities/CookingSpot.h"
#include "Cave/CaveEntrancePortalActor.h"
#include "Components/AudioComponent.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/GS_IslandState.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Environment/SeaWaterVolume.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/AmbientSound.h"
#include "Sound/SoundBase.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	constexpr float SampleInterval = 0.2f;
	constexpr int32 RingDirections = 12;
	const float RingRadii[3] = { 700.f, 1800.f, 4000.f };

	/** Peak volume of each bed, on top of the loudness the loops were mastered at. */
	const float BedPeak[] = { 0.9f, 0.55f, 0.8f, 0.95f, 0.9f };

	/** Seconds-ish to settle: beds follow the listener smoothly instead of jumping between areas. */
	constexpr float FadeSpeed = 0.8f;

	const TCHAR* const SilencedLoops[] = { TEXT("AMB_Ocean_Waves"), TEXT("AMB_Forest_Wind"), TEXT("AMB_Volcano_MineEcho") };
}

AIslandAmbienceDirector::AIslandAmbienceDirector()
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = false;
	SetCanBeDamaged(false);

	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));

	static ConstructorHelpers::FObjectFinder<USoundBase> SeaFinder(TEXT("/Game/Audio/Environment/AMB_Ocean_Waves.AMB_Ocean_Waves"));
	static ConstructorHelpers::FObjectFinder<USoundBase> WindFinder(TEXT("/Game/Audio/Environment/AMB_Forest_Wind.AMB_Forest_Wind"));
	static ConstructorHelpers::FObjectFinder<USoundBase> CricketFinder(TEXT("/Game/Audio/Environment/AMB_Night_Crickets.AMB_Night_Crickets"));
	static ConstructorHelpers::FObjectFinder<USoundBase> CaveFinder(TEXT("/Game/Audio/Environment/AMB_Volcano_MineEcho.AMB_Volcano_MineEcho"));
	static ConstructorHelpers::FObjectFinder<USoundBase> HarborFinder(TEXT("/Game/Audio/Environment/AMB_Harbor_Lapping.AMB_Harbor_Lapping"));
	BedSounds = { SeaFinder.Object, WindFinder.Object, CricketFinder.Object, CaveFinder.Object, HarborFinder.Object };

	static const TCHAR* const Names[] = { TEXT("SeaBed"), TEXT("WindBed"), TEXT("CricketBed"), TEXT("CaveBed"), TEXT("HarborBed") };
	for (int32 Index = 0; Index < BedCount; ++Index)
	{
		UAudioComponent* Audio = CreateDefaultSubobject<UAudioComponent>(Names[Index]);
		Audio->SetupAttachment(RootComponent);
		Audio->bAutoActivate = false;
		Audio->bAllowSpatialization = false;   // a bed around the listener, not a point in the world
		Audio->bIsUISound = false;
		Audio->SetSound(BedSounds[Index]);
		BedComponents.Add(Audio);
		Beds[Index].Audio = Audio;
	}
}

void AIslandAmbienceDirector::EnsureForLocalPlayer(APlayerController* LocalController)
{
	UWorld* World = LocalController ? LocalController->GetWorld() : nullptr;
	if (!World || !LocalController->IsLocalController() || World->GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	if (TActorIterator<AIslandAmbienceDirector>(World))
	{
		return;
	}
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	Params.ObjectFlags |= RF_Transient;
	World->SpawnActor<AIslandAmbienceDirector>(FVector::ZeroVector, FRotator::ZeroRotator, Params);
}

void AIslandAmbienceDirector::BeginPlay()
{
	Super::BeginPlay();
	SilenceMapEmitters();
}

bool AIslandAmbienceDirector::IsOutdoorWorld() const
{
	// Only the island has its game state; the main menu and test maps keep their own sound
	return GetWorld() && GetWorld()->GetGameState<AGS_IslandState>() != nullptr;
}

void AIslandAmbienceDirector::SilenceMapEmitters()
{
	for (TActorIterator<AAmbientSound> It(GetWorld()); It; ++It)
	{
		UAudioComponent* Audio = It->GetAudioComponent();
		if (!Audio || !Audio->Sound)
		{
			continue;
		}
		const FString SoundName = Audio->Sound->GetName();
		bool bSilence = false;
		for (const TCHAR* Loop : SilencedLoops)
		{
			bSilence |= SoundName == Loop;
		}
		if (bSilence)
		{
			Audio->SetAutoActivate(false);
			Audio->Stop();
			continue;
		}
		// A burn barrel crackle placed beside the barrel: move it onto the barrel it belongs to
		if (SoundName == TEXT("AMB_Campfire_Crackle"))
		{
			ACookingSpot* Nearest = nullptr;
			float NearestDist = 1200.f;
			for (TActorIterator<ACookingSpot> Spot(GetWorld()); Spot; ++Spot)
			{
				const float Dist = FVector::Dist2D(Spot->GetActorLocation(), It->GetActorLocation());
				if (Dist < NearestDist)
				{
					NearestDist = Dist;
					Nearest = *Spot;
				}
			}
			if (Nearest && NearestDist > 50.f)
			{
				It->SetActorLocation(Nearest->GetActorLocation() + FVector(0.f, 0.f, 60.f));
			}
		}
	}
}

void AIslandAmbienceDirector::SampleSurroundings(const FVector& Listener)
{
	UWorld* World = GetWorld();
	FCollisionObjectQueryParams Objects;
	Objects.AddObjectTypesToQuery(ECC_WorldStatic);
	FCollisionQueryParams Query(SCENE_QUERY_STAT(AmbienceWater), false);
	const float AmbienceSeaLevel = USeaWaterLibrary::GetSeaLevelZ(this);

	float* Results[3] = { &WaterNear, &WaterMid, &WaterFar };
	for (int32 Ring = 0; Ring < 3; ++Ring)
	{
		int32 Water = 0;
		for (int32 Dir = 0; Dir < RingDirections; ++Dir)
		{
			// Offset each ring a little so the three rings do not sample along the same spokes
			const float Angle = (Dir + Ring * 0.33f) * (2.f * PI / RingDirections);
			const FVector Point = Listener + FVector(FMath::Cos(Angle), FMath::Sin(Angle), 0.f) * RingRadii[Ring];
			FHitResult Hit;
			const bool bLand = World->LineTraceSingleByObjectType(Hit, FVector(Point.X, Point.Y, Listener.Z + 600.f),
				FVector(Point.X, Point.Y, AmbienceSeaLevel - 400.f), Objects, Query) && Hit.ImpactPoint.Z > AmbienceSeaLevel + 35.f;
			Water += bLand ? 0 : 1;
		}
		*Results[Ring] = static_cast<float>(Water) / RingDirections;
	}
}

void AIslandAmbienceDirector::UpdateTargets(const FVector& Listener)
{
	UWorld* World = GetWorld();

	float CaveAmount = 0.f;
	for (TActorIterator<ACaveEntrancePortalActor> It(World); It; ++It)
	{
		if (It->IsInsideCaveZone(Listener))
		{
			CaveAmount = 1.f;
			break;
		}
		// Standing at the mouth you hear the cave breathing out of the tunnel
		CaveAmount = FMath::Max(CaveAmount, 0.35f * (1.f - FMath::Clamp(FVector::Dist(Listener, It->GetActorLocation()) / 1500.f, 0.f, 1.f)));
	}

	const bool bIndoors = AGM_PrisonIsland::IsInsideCellblock(Listener) && Listener.Z < 900.f;
	const bool bUnderwater = USeaWaterLibrary::IsPointInWater(this, Listener + FVector(0.f, 0.f, 10.f));
	const float AmbienceSeaLevel = USeaWaterLibrary::GetSeaLevelZ(this);

	const AGS_IslandState* Island = World->GetGameState<AGS_IslandState>();
	const EDayPhase Phase = Island ? Island->CurrentPhase : EDayPhase::Day;
	const float NightTarget = Phase == EDayPhase::Night ? 1.f : (Phase == EDayPhase::EveningBridgeCheck ? 0.55f : 0.f);
	NightAlpha = FMath::FInterpTo(NightAlpha, NightTarget, SampleInterval, 0.15f);

	const float Outdoors = (1.f - (CaveAmount >= 1.f ? 1.f : 0.f)) * (bIndoors ? 0.35f : 1.f);
	const float Openness = FMath::Clamp(0.25f * WaterNear + 0.35f * WaterMid + 0.4f * WaterFar, 0.f, 1.f);
	const float HeightAboveSea = FMath::Max(0.f, Listener.Z - AmbienceSeaLevel);

	Beds[Sea].Target = Outdoors * FMath::Clamp(0.15f + 1.1f * Openness, 0.f, 1.f);
	Beds[Wind].Target = Outdoors * FMath::Clamp(0.45f + HeightAboveSea / 2500.f, 0.f, 1.f) * (0.85f + 0.3f * NightAlpha);
	Beds[Crickets].Target = Outdoors * NightAlpha * (1.f - 0.65f * WaterMid);
	Beds[Cave].Target = CaveAmount;
	// Low over the water (the pier, the beach, wading): the water slapping right below you
	const float NearWater = FMath::Clamp(1.6f * FMath::Max(WaterNear, 0.7f * WaterMid), 0.f, 1.f);
	Beds[Harbor].Target = Outdoors * NearWater * (1.f - FMath::Clamp((HeightAboveSea - 120.f) / 300.f, 0.f, 1.f));

	// Walls and water take the top off everything
	MuffleHz = bUnderwater ? 500.f : (bIndoors ? 1400.f : 20000.f);
}

void AIslandAmbienceDirector::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (!bStarted)
	{
		StartupTimer += DeltaSeconds;
		if (IsOutdoorWorld())
		{
			for (FBed& Bed : Beds)
			{
				if (Bed.Audio && Bed.Audio->Sound)
				{
					Bed.Audio->SetVolumeMultiplier(0.001f);
					Bed.Audio->Play(FMath::FRandRange(0.f, 30.f));
				}
			}
			bStarted = true;
		}
		else if (StartupTimer > 5.f)
		{
			Destroy();
		}
		return;
	}

	APlayerController* Local = GetWorld()->GetFirstPlayerController();
	if (!Local)
	{
		return;
	}
	FVector Listener;
	FRotator ViewRot;
	Local->GetPlayerViewPoint(Listener, ViewRot);

	SampleTimer -= DeltaSeconds;
	if (SampleTimer <= 0.f)
	{
		SampleTimer = SampleInterval;
		SampleSurroundings(Listener);
		UpdateTargets(Listener);
	}

	// Late-loading levels (the cave interior streams in) can bring their own emitters; keep them quiet too
	SilenceTimer -= DeltaSeconds;
	if (SilenceTimer <= 0.f)
	{
		SilenceTimer = 3.f;
		SilenceMapEmitters();
	}

	for (int32 Index = 0; Index < BedCount; ++Index)
	{
		FBed& Bed = Beds[Index];
		if (!Bed.Audio)
		{
			continue;
		}
		Bed.Volume = FMath::FInterpTo(Bed.Volume, Bed.Target, DeltaSeconds, FadeSpeed);
		Bed.Audio->SetVolumeMultiplier(FMath::Max(0.001f, Bed.Volume * BedPeak[Index]));
	}

	// Ease the muffling in and out rather than snapping when stepping through a door
	const float Muffle = FMath::FInterpTo(AppliedMuffleHz, MuffleHz, DeltaSeconds, 3.f);
	if (!FMath::IsNearlyEqual(Muffle, AppliedMuffleHz, 5.f))
	{
		AppliedMuffleHz = Muffle;
		for (FBed& Bed : Beds)
		{
			if (Bed.Audio)
			{
				Bed.Audio->SetLowPassFilterEnabled(AppliedMuffleHz < 19000.f);
				Bed.Audio->SetLowPassFilterFrequency(AppliedMuffleHz);
			}
		}
	}
}
