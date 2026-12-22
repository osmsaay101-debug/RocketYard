#include "Cave/CaveEntrancePortalActor.h"
#include "Cave/CaveSecretDoor.h" // G-49
#include "Components/BoxComponent.h"
#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Camera/PlayerCameraManager.h"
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
		constexpr double Reach = 3200.0;
		const ACaveSecretDoor* Door = ACaveSecretDoor::Get(World);
		return Door && FVector::DistSquared(Location, Door->GetActorLocation()) <= FMath::Square(Reach);
	}
}

ACaveEntrancePortalActor::ACaveEntrancePortalActor()
{
	bReplicates = true;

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

	if (UWorld* World = GetWorld())
	{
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

void ACaveEntrancePortalActor::RefreshLocalInteriorByLocation()
{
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
	else if (!bInside && !bNear && bClientInteriorLoaded && EmptyTime >= UnloadAfterEmptySeconds)
	{
		InsidePrisoners.Remove(Me);
		if (bHideVeilWhenInside && DarknessVeilMesh)
		{
			DarknessVeilMesh->SetVisibility(true, true);
		}
		UGameplayStatics::UnloadStreamLevel(this, CaveInteriorLevelName, MakeLatentInfo(), false);
		bClientInteriorLoaded = false;
	}
}

void ACaveEntrancePortalActor::RefreshInsideByLocation()
{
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

	if (bEnableLevelStreaming && !CaveInteriorLevelName.IsNone() && InsidePrisoners.Num() == 0 && !bAnyNearEntrance && bInteriorLoaded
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

void ACaveEntrancePortalActor::TriggerLocalTransitionFade(ACH_Prisoner* Prisoner)
{
	if (!Prisoner || !Prisoner->IsLocallyControlled())
	{
		return;
	}
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	const double Now = World->GetTimeSeconds();
	if ((Now - LastFadeWorldTime) < 1.5)
	{
		return;
	}
	if (APlayerController* PC = Cast<APlayerController>(Prisoner->GetController()))
	{
		if (APlayerCameraManager* CamMgr = PC->PlayerCameraManager)
		{
			CamMgr->StartCameraFade(0.85f, 0.0f, 0.45f, FLinearColor::Black, false, false);
			LastFadeWorldTime = Now;
			++LocalFadeCount;
		}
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

	if (Prisoner->IsLocallyControlled() && bHideVeilWhenInside && DarknessVeilMesh)
	{
		DarknessVeilMesh->SetVisibility(false, true);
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

	if (Prisoner->IsLocallyControlled())
	{
		if (bHideVeilWhenInside && DarknessVeilMesh)
		{
			DarknessVeilMesh->SetVisibility(false, true);
		}
		TriggerLocalTransitionFade(Prisoner);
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

	if (Prisoner->IsLocallyControlled())
	{
		if (bHideVeilWhenInside && DarknessVeilMesh)
		{
			DarknessVeilMesh->SetVisibility(true, true);
		}
		TriggerLocalTransitionFade(Prisoner);
	}

	if (bEnableLevelStreaming && !CaveInteriorLevelName.IsNone())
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
