#include "Cave/CaveEntrancePortalActor.h"
#include "Cave/CaveSecretDoor.h" // G-49
#include "Components/BoxComponent.h"
#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/ExponentialHeightFogComponent.h" // G-174
#include "Components/PostProcessComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/Level.h"
#include "GameFramework/PlayerController.h"
#include "Engine/LatentActionManager.h"
#include "Engine/LevelStreaming.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "TimerManager.h"
#include "WorkStations/DailyCave.h" // G-46

namespace
{
	/** G-49: at the rocket silo the cave can be entered through the secret door, so the interior must be there */
	bool IsNearSecretDoor(const UWorld* World, const FVector& Location)
	{
		constexpr double Reach = 4800.0;
		const ACaveSecretDoor* Door = ACaveSecretDoor::Get(World);
		return Door && FVector::DistSquared(Location, Door->GetActorLocation()) <= FMath::Square(Reach);
	}
}

ACaveEntrancePortalActor::ACaveEntrancePortalActor()
{
	bReplicates = true;
	PrimaryActorTick.bCanEverTick = true;

	PortalMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("PortalMesh"));
	RootComponent = PortalMesh;
	PortalMesh->SetCollisionProfileName(TEXT("BlockAll"));

	DarknessVeilMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("DarknessVeilMesh"));
	DarknessVeilMesh->SetupAttachment(PortalMesh);
	DarknessVeilMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	DarknessVeilMesh->SetCastShadow(false);

	EntranceTrigger = CreateDefaultSubobject<UBoxComponent>(TEXT("EntranceTrigger"));
	EntranceTrigger->SetupAttachment(PortalMesh);
	EntranceTrigger->SetRelativeLocation(FVector(170.f, 0.f, 180.f));
	EntranceTrigger->SetBoxExtent(FVector(250.f, 360.f, 260.f));
	EntranceTrigger->SetCollisionProfileName(TEXT("OverlapAllDynamic"));
	EntranceTrigger->SetGenerateOverlapEvents(true);

	// F6-06: Preload sphere attached in C++ (no map save needed) to start async streaming on approach.
	ApproachPreloadSphere = CreateDefaultSubobject<USphereComponent>(TEXT("ApproachPreloadSphere"));
	ApproachPreloadSphere->SetupAttachment(PortalMesh);
	ApproachPreloadSphere->InitSphereRadius(ApproachPreloadRadius);
	ApproachPreloadSphere->SetCollisionProfileName(TEXT("OverlapAllDynamic"));
	ApproachPreloadSphere->SetGenerateOverlapEvents(true);

	// G-174: the eye's speed alone; how bright the picture ends up stays with the map's own volume
	QuickEye = CreateDefaultSubobject<UPostProcessComponent>(TEXT("QuickEye"));
	QuickEye->SetupAttachment(PortalMesh);
	QuickEye->bUnbound = true;
	QuickEye->BlendWeight = 0.f;
	QuickEye->Priority = 9.f; // below ADailyCave::SteadyEye
	QuickEye->Settings.bOverride_AutoExposureSpeedUp = true;
	QuickEye->Settings.bOverride_AutoExposureSpeedDown = true;

	MineEye = CreateDefaultSubobject<UPostProcessComponent>(TEXT("MineEye"));
	MineEye->SetupAttachment(PortalMesh);
	MineEye->bUnbound = true;
	MineEye->BlendWeight = 0.f;
	MineEye->Priority = 9.f;
	MineEye->Settings.bOverride_AutoExposureMinBrightness = true;
	MineEye->Settings.bOverride_AutoExposureMaxBrightness = true;
}

void ACaveEntrancePortalActor::BeginPlay()
{
	Super::BeginPlay();

	if (ApproachPreloadSphere)
	{
		ApproachPreloadSphere->SetSphereRadius(ApproachPreloadRadius);
		ApproachPreloadSphere->OnComponentBeginOverlap.AddDynamic(this, &ACaveEntrancePortalActor::HandleApproachBeginOverlap);
	}
	if (EntranceTrigger)
	{
		EntranceTrigger->OnComponentBeginOverlap.AddDynamic(this, &ACaveEntrancePortalActor::HandleTriggerBeginOverlap);
		EntranceTrigger->OnComponentEndOverlap.AddDynamic(this, &ACaveEntrancePortalActor::HandleTriggerEndOverlap);
	}

	QuickEye->Settings.AutoExposureSpeedUp = QuickEye->Settings.AutoExposureSpeedDown = MouthEyeSpeed;

	if (UWorld* World = GetWorld())
	{
		if (bKeepInteriorLoaded)
		{
			RequestAsyncInteriorLoad(HasAuthority()); // G-174: a guest asks for his own copy, also when he joins late
		}
		for (TActorIterator<ACH_Prisoner> It(World); It; ++It)
		{
			EnsureInteriorLoadedForPrisoner(*It);
		}
		if (HasAuthority())
		{
			World->GetTimerManager().SetTimer(InsideRefreshTimer, this, &ACaveEntrancePortalActor::RefreshInsideByLocation, InsideRefreshInterval, true, InsideRefreshInterval);
		}
		else
		{
			World->GetTimerManager().SetTimer(InsideRefreshTimer, this, &ACaveEntrancePortalActor::RefreshLocalInteriorByLocation, InsideRefreshInterval, true, InsideRefreshInterval);
		}
	}
}

void ACaveEntrancePortalActor::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	GetWorldTimerManager().ClearTimer(InsideRefreshTimer);
	Super::EndPlay(EndPlayReason);
}

float ACaveEntrancePortalActor::GetCaveAir(const FVector& Location) const
{
	if (const ADailyCave* Below = ADailyCave::Get(GetWorld()); Below && Below->IsInCave(Location, false))
	{
		return 1.f;
	}
	const FVector Delta = Location - GetActorLocation();
	const double Along = FVector::DotProduct(Delta, GetActorForwardVector());
	const double Aside = FMath::Abs(FVector::DotProduct(Delta, GetActorRightVector()));
	// G-262: from under the rock before the mouth (G-261) down the first tunnel, all of it before the first hall;
	// at the other end out again on the way to the silo, which is open to the sky
	const double In = FMath::SmoothStep(DarkenRange.X, DarkenRange.Y, Along);
	const double Out = 1.0 - FMath::SmoothStep(8000.0, 9000.0, Along);
	const double Below = 1.0 - FMath::SmoothStep(950.0, 1100.0, Location.Z); // not for somebody on the mountain
	return static_cast<float>(FMath::Min(In, Out) * Below * (1.0 - FMath::SmoothStep(1500.0, 1900.0, Aside)));
}

void ACaveEntrancePortalActor::BlendFog(const UWorld* World, float& Density, FLinearColor& Color)
{
	const APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
	if (!PC || !PC->PlayerCameraManager)
	{
		return;
	}
	for (TActorIterator<ACaveEntrancePortalActor> It(World); It; ++It)
	{
		if (It->CaveFogDensity > 0.f)
		{
			const float Air = It->GetCaveAir(PC->PlayerCameraManager->GetCameraLocation());
			Density = FMath::Lerp(Density, It->CaveFogDensity, Air);
			Color = FMath::Lerp(Color, It->CaveFogColor, Air);
		}
	}
}

float ACaveEntrancePortalActor::GetCameraCaveAir(const UWorld* World)
{
	const APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
	float Air = 0.f;
	if (PC && PC->PlayerCameraManager)
	{
		for (TActorIterator<ACaveEntrancePortalActor> It(World); It; ++It)
		{
			if (It->CaveFogDensity > 0.f)
			{
				Air = FMath::Max(Air, It->GetCaveAir(PC->PlayerCameraManager->GetCameraLocation()));
			}
		}
	}
	return Air;
}

void ACaveEntrancePortalActor::WatchInterior()
{
	const bool bThere = IsInteriorStreamingReady();
	if (bHideVeilWhenInside && DarknessVeilMesh && DarknessVeilMesh->IsVisible() == bThere)
	{
		DarknessVeilMesh->SetVisibility(!bThere, true);
	}
	if (!bThere || CaveFog.IsValid() || CaveInteriorLevelName.IsNone())
	{
		return;
	}
	const ULevelStreaming* Interior = UGameplayStatics::GetStreamingLevel(this, CaveInteriorLevelName);
	const ULevel* Level = Interior ? Interior->GetLoadedLevel() : nullptr;
	if (!Level)
	{
		return;
	}
	for (AActor* Actor : Level->Actors)
	{
		AExponentialHeightFog* Fog = Cast<AExponentialHeightFog>(Actor);
		if (UExponentialHeightFogComponent* Air = Fog ? Fog->GetComponent() : nullptr)
		{
			// The renderer draws one height fog for the whole world. With the cave's there as well the view of the island could take
			// on the cave's near-black one as soon as the tunnel was loaded.
			CaveFog = Fog;
			CaveFogDensity = Air->FogDensity;
			CaveFogColor = Air->FogInscatteringLuminance;
			Air->SetVisibility(false);
			break;
		}
	}
}

void ACaveEntrancePortalActor::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	UpdateEye();
}

void ACaveEntrancePortalActor::UpdateEye()
{
	const APlayerController* PC = GetWorld()->GetFirstPlayerController();
	if (!PC || !PC->IsLocalController() || !PC->PlayerCameraManager)
	{
		return;
	}
	const FVector Mouth = GetActorLocation() + GetActorForwardVector() * 300.0;
	const double Away = FVector::Dist(PC->PlayerCameraManager->GetCameraLocation(), Mouth);
	QuickEye->BlendWeight = static_cast<float>(1.0 - FMath::SmoothStep(900.0, 2200.0, Away));

	// G-262: the same value as ADailyCave::SteadyEye, which therefore no longer changes anything when it comes on in the hall
	const ADailyCave* Mine = ADailyCave::Get(GetWorld());
	const float SetTo = FMath::Max(0.05f, Mine ? Mine->GetSettings().EyeSetTo : FDailyCaveRow().EyeSetTo);
	MineEye->Settings.AutoExposureMinBrightness = MineEye->Settings.AutoExposureMaxBrightness = SetTo;
	MineEye->BlendWeight = GetCaveAir(PC->PlayerCameraManager->GetCameraLocation());
}

void ACaveEntrancePortalActor::RefreshLocalInteriorByLocation()
{
	WatchInterior();
	UWorld* World = GetWorld();
	if (HasAuthority() || !World || !bEnableLevelStreaming || CaveInteriorLevelName.IsNone())
	{
		return;
	}
	APlayerController* PC = World->GetFirstPlayerController();
	ACH_Prisoner* Me = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	if (!Me)
	{
		return;
	}
	const bool bInside = IsInsideCaveZone(Me->GetActorLocation());
	const bool bNear = IsNearCaveEntrance(Me->GetActorLocation());
	EmptyTime = (bInside || bNear) ? 0.f : EmptyTime + InsideRefreshInterval;
	if (bInside && !bClientInteriorLoaded)
	{
		EnsureInteriorLoadedForPrisoner(Me);
	}
	else if (bNear && !bClientInteriorLoaded)
	{
		RequestAsyncInteriorLoad(false);
	}
	else if (!bKeepInteriorLoaded && !bInside && !bNear && bClientInteriorLoaded && EmptyTime >= UnloadAfterEmptySeconds)
	{
		InsidePrisoners.Remove(Me);
		UGameplayStatics::UnloadStreamLevel(this, CaveInteriorLevelName, MakeLatentInfo(), false);
		bClientInteriorLoaded = false;
	}
}

void ACaveEntrancePortalActor::RefreshInsideByLocation()
{
	WatchInterior();
	UWorld* World = GetWorld();
	if (!HasAuthority() || !World)
	{
		return;
	}

	TSet<TWeakObjectPtr<ACH_Prisoner>> Now;
	bool bAnyNearEntrance = false;
	for (TActorIterator<ACH_Prisoner> It(World); It; ++It)
	{
		ACH_Prisoner* Prisoner = *It;
		if (!IsValid(Prisoner))
		{
			continue;
		}
		const FVector PLoc = Prisoner->GetActorLocation();
		if (IsNearCaveEntrance(PLoc))
		{
			bAnyNearEntrance = true;
			RequestAsyncInteriorLoad(true);
		}
		if (!IsInsideCaveZone(PLoc))
		{
			continue;
		}
		Now.Add(Prisoner);
		if (!InsidePrisoners.Contains(Prisoner))
		{
			// Arrived without crossing the entrance (spawned or teleported inside): load the interior for it
			EnsureInteriorLoadedForPrisoner(Prisoner);
			if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
			{
				Stash->SetInsideCave(true);
			}
		}
	}
	for (const TWeakObjectPtr<ACH_Prisoner>& Old : InsidePrisoners)
	{
		if (Old.IsValid() && !Now.Contains(Old))
		{
			if (UCOMP_PrisonerStash* Stash = Old->GetStashComponent())
			{
				Stash->SetInsideCave(false);
			}
		}
	}
	InsidePrisoners = MoveTemp(Now);
	EmptyTime = (InsidePrisoners.Num() > 0 || bAnyNearEntrance) ? 0.f : EmptyTime + InsideRefreshInterval;

	if (!bKeepInteriorLoaded && bEnableLevelStreaming && !CaveInteriorLevelName.IsNone() && InsidePrisoners.Num() == 0 && !bAnyNearEntrance && bInteriorLoaded
		&& EmptyTime >= UnloadAfterEmptySeconds)
	{
		UGameplayStatics::UnloadStreamLevel(this, CaveInteriorLevelName, MakeLatentInfo(), false);
		bInteriorLoaded = false;
	}
}

bool ACaveEntrancePortalActor::IsInsideCaveZone(const FVector& Location) const
{
	// G-46: the daily cave under the hall reaches further than the tunnel
	if (const ADailyCave* Below = ADailyCave::Get(GetWorld()); Below && Below->IsInCave(Location, false))
	{
		return true;
	}
	const FVector Delta = Location - GetActorLocation();
	const float SideDot = FVector::DotProduct(Delta, GetActorForwardVector());
	const float Lateral = FMath::Abs(FVector::DotProduct(Delta, GetActorRightVector()));
	return SideDot >= -100.f && SideDot <= 9500.f && Lateral <= 2800.f && Location.Z <= 950.f;
}

bool ACaveEntrancePortalActor::IsNearCaveEntrance(const FVector& Location) const
{
	return FVector::DistSquared(Location, GetActorLocation()) <= FMath::Square(ApproachPreloadRadius)
		|| IsNearSecretDoor(GetWorld(), Location);
}

bool ACaveEntrancePortalActor::IsInteriorStreamingReady() const
{
	if (!bEnableLevelStreaming || CaveInteriorLevelName.IsNone())
	{
		return true;
	}
	if (const ULevelStreaming* StreamingLevel = UGameplayStatics::GetStreamingLevel(this, CaveInteriorLevelName))
	{
		return StreamingLevel->IsLevelLoaded() && StreamingLevel->IsLevelVisible();
	}
	return HasAuthority() ? bInteriorLoaded : bClientInteriorLoaded;
}

void ACaveEntrancePortalActor::RequestAsyncInteriorLoad(bool bForServer)
{
	if (!bEnableLevelStreaming || CaveInteriorLevelName.IsNone())
	{
		return;
	}
	const bool bAlreadyRequested = bForServer ? bInteriorLoaded : bClientInteriorLoaded;
	if (bAlreadyRequested)
	{
		return;
	}

	// F6-06: Strictly non-blocking async level streaming (never call FlushLevelStreaming(Full)!).
	if (ULevelStreaming* StreamingLevel = UGameplayStatics::GetStreamingLevel(this, CaveInteriorLevelName))
	{
		StreamingLevel->bShouldBlockOnLoad = false;
		StreamingLevel->SetShouldBeLoaded(true);
		StreamingLevel->SetShouldBeVisible(true);
	}
	else
	{
		UGameplayStatics::LoadStreamLevel(this, CaveInteriorLevelName, true, false, MakeLatentInfo());
	}

	if (bForServer)
	{
		bInteriorLoaded = true;
	}
	else
	{
		bClientInteriorLoaded = true;
	}
}

void ACaveEntrancePortalActor::HandleApproachBeginOverlap(
	UPrimitiveComponent* OverlappedComp,
	AActor* OtherActor,
	UPrimitiveComponent* OtherComp,
	int32 OtherBodyIndex,
	bool bFromSweep,
	const FHitResult& SweepResult)
{
	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(OtherActor);
	if (!Prisoner)
	{
		return;
	}
	if (HasAuthority())
	{
		RequestAsyncInteriorLoad(true);
	}
	else if (Prisoner->IsLocallyControlled())
	{
		RequestAsyncInteriorLoad(false);
	}
}

void ACaveEntrancePortalActor::EnsureInteriorLoadedForPrisoner(ACH_Prisoner* Prisoner)
{
	if (!Prisoner)
	{
		return;
	}

	if (!IsInsideCaveZone(Prisoner->GetActorLocation()))
	{
		return;
	}

	PruneInvalidPrisoners();
	InsidePrisoners.Add(Prisoner);

	if (bEnableLevelStreaming && !CaveInteriorLevelName.IsNone())
	{
		if (HasAuthority())
		{
			RequestAsyncInteriorLoad(true);
		}
		else if (Prisoner->IsLocallyControlled())
		{
			RequestAsyncInteriorLoad(false);
		}
	}
}

void ACaveEntrancePortalActor::HandleTriggerBeginOverlap(
	UPrimitiveComponent* OverlappedComp,
	AActor* OtherActor,
	UPrimitiveComponent* OtherComp,
	int32 OtherBodyIndex,
	bool bFromSweep,
	const FHitResult& SweepResult)
{
	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(OtherActor);
	if (!Prisoner)
	{
		return;
	}

	PruneInvalidPrisoners();
	InsidePrisoners.Add(Prisoner);
	if (HasAuthority())
	{
		if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
		{
			Stash->SetInsideCave(true);
		}
	}

	if (bEnableLevelStreaming && !CaveInteriorLevelName.IsNone())
	{
		if (HasAuthority())
		{
			RequestAsyncInteriorLoad(true);
		}
		else if (Prisoner->IsLocallyControlled())
		{
			RequestAsyncInteriorLoad(false);
		}
	}
}

void ACaveEntrancePortalActor::HandleTriggerEndOverlap(
	UPrimitiveComponent* OverlappedComp,
	AActor* OtherActor,
	UPrimitiveComponent* OtherComp,
	int32 OtherBodyIndex)
{
	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(OtherActor);
	if (!Prisoner || !EntranceTrigger)
	{
		return;
	}

	// Only treat as exiting outside when the player moves past the exterior (-Forward) face of the trigger.
	const FVector Delta = Prisoner->GetActorLocation() - EntranceTrigger->GetComponentLocation();
	const float SideDot = FVector::DotProduct(Delta, GetActorForwardVector());
	if (SideDot >= 0.f)
	{
		return;
	}

	InsidePrisoners.Remove(Prisoner);
	PruneInvalidPrisoners();
	if (HasAuthority())
	{
		if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
		{
			Stash->SetInsideCave(false);
		}
	}

	if (!bKeepInteriorLoaded && bEnableLevelStreaming && !CaveInteriorLevelName.IsNone())
	{
		if (HasAuthority())
		{
			// G-49: not under somebody who stands at the secret door on the silo's side
			bool bNeededAtSecretDoor = false;
			for (TActorIterator<ACH_Prisoner> It(GetWorld()); It && !bNeededAtSecretDoor; ++It)
			{
				bNeededAtSecretDoor = IsNearSecretDoor(GetWorld(), It->GetActorLocation());
			}
			if (InsidePrisoners.Num() == 0 && bInteriorLoaded && !bNeededAtSecretDoor)
			{
				UGameplayStatics::UnloadStreamLevel(this, CaveInteriorLevelName, MakeLatentInfo(), false);
				bInteriorLoaded = false;
			}
		}
		else if (Prisoner->IsLocallyControlled() && bClientInteriorLoaded && !IsNearSecretDoor(GetWorld(), Prisoner->GetActorLocation()))
		{
			UGameplayStatics::UnloadStreamLevel(this, CaveInteriorLevelName, MakeLatentInfo(), false);
			bClientInteriorLoaded = false;
		}
	}
}

FLatentActionInfo ACaveEntrancePortalActor::MakeLatentInfo()
{
	FLatentActionInfo Info;
	Info.CallbackTarget = this;
	Info.ExecutionFunction = NAME_None;
	Info.Linkage = 0;
	Info.UUID = ++LatentUUID;
	return Info;
}

void ACaveEntrancePortalActor::PruneInvalidPrisoners()
{
	for (auto It = InsidePrisoners.CreateIterator(); It; ++It)
	{
		if (!It->IsValid())
		{
			It.RemoveCurrent();
		}
	}
}
