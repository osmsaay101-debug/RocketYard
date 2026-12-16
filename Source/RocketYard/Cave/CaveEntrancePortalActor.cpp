#include "Cave/CaveEntrancePortalActor.h"
#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/LatentActionManager.h"
#include "Engine/LevelStreaming.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "TimerManager.h"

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
}

void ACaveEntrancePortalActor::BeginPlay()
{
	Super::BeginPlay();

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
	EmptyTime = bInside ? 0.f : EmptyTime + InsideRefreshInterval;
	if (bInside && !bClientInteriorLoaded)
	{
		EnsureInteriorLoadedForPrisoner(Me);
	}
	else if (!bInside && bClientInteriorLoaded && EmptyTime >= UnloadAfterEmptySeconds)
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
	for (TActorIterator<ACH_Prisoner> It(World); It; ++It)
	{
		ACH_Prisoner* Prisoner = *It;
		if (!IsValid(Prisoner) || !IsInsideCaveZone(Prisoner->GetActorLocation()))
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
	EmptyTime = InsidePrisoners.Num() > 0 ? 0.f : EmptyTime + InsideRefreshInterval;

	if (bEnableLevelStreaming && !CaveInteriorLevelName.IsNone() && InsidePrisoners.Num() == 0 && bInteriorLoaded
		&& EmptyTime >= UnloadAfterEmptySeconds)
	{
		UGameplayStatics::UnloadStreamLevel(this, CaveInteriorLevelName, MakeLatentInfo(), false);
		bInteriorLoaded = false;
	}
}

bool ACaveEntrancePortalActor::IsInsideCaveZone(const FVector& Location) const
{
	const FVector Delta = Location - GetActorLocation();
	const float SideDot = FVector::DotProduct(Delta, GetActorForwardVector());
	const float Lateral = FMath::Abs(FVector::DotProduct(Delta, GetActorRightVector()));
	return SideDot >= -100.f && SideDot <= 9500.f && Lateral <= 2800.f && Location.Z <= 950.f;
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
		const bool bNeedsLoad = HasAuthority() ? !bInteriorLoaded : (Prisoner->IsLocallyControlled() && !bClientInteriorLoaded);
		if (bNeedsLoad)
		{
			// Synchronous load + flush so cave floor & walls exist immediately for Alt+P / inside spawns!
			if (ULevelStreaming* StreamingLevel = UGameplayStatics::GetStreamingLevel(this, CaveInteriorLevelName))
			{
				StreamingLevel->bShouldBlockOnLoad = true;
				StreamingLevel->SetShouldBeLoaded(true);
				StreamingLevel->SetShouldBeVisible(true);
			}
			else
			{
				UGameplayStatics::LoadStreamLevel(this, CaveInteriorLevelName, true, true, MakeLatentInfo());
			}
			if (UWorld* World = GetWorld())
			{
				World->FlushLevelStreaming(EFlushLevelStreamingType::Full);
			}
			if (HasAuthority())
			{
				bInteriorLoaded = true;
			}
			else
			{
				bClientInteriorLoaded = true;
			}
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

	if (Prisoner->IsLocallyControlled() && bHideVeilWhenInside && DarknessVeilMesh)
	{
		DarknessVeilMesh->SetVisibility(false, true);
	}

	if (bEnableLevelStreaming && !CaveInteriorLevelName.IsNone())
	{
		if (HasAuthority())
		{
			if (!bInteriorLoaded)
			{
				UGameplayStatics::LoadStreamLevel(this, CaveInteriorLevelName, true, false, MakeLatentInfo());
				bInteriorLoaded = true;
			}
		}
		else if (Prisoner->IsLocallyControlled() && !bClientInteriorLoaded)
		{
			UGameplayStatics::LoadStreamLevel(this, CaveInteriorLevelName, true, false, MakeLatentInfo());
			bClientInteriorLoaded = true;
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

	if (Prisoner->IsLocallyControlled() && bHideVeilWhenInside && DarknessVeilMesh)
	{
		DarknessVeilMesh->SetVisibility(true, true);
	}

	if (bEnableLevelStreaming && !CaveInteriorLevelName.IsNone())
	{
		if (HasAuthority())
		{
			if (InsidePrisoners.Num() == 0 && bInteriorLoaded)
			{
				UGameplayStatics::UnloadStreamLevel(this, CaveInteriorLevelName, MakeLatentInfo(), false);
				bInteriorLoaded = false;
			}
		}
		else if (Prisoner->IsLocallyControlled() && bClientInteriorLoaded)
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
