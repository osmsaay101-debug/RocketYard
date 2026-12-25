#include "Cave/CaveMinecart.h"
#include "Components/StaticMeshComponent.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYUseKeys.h"
#include "Core/RocketYardScaling.h"
#include "Engine/World.h"
#include "Net/UnrealNetwork.h"
#include "Cave/CaveStateSubsystem.h"
#include "Engine/Level.h"

ACaveMinecart::ACaveMinecart()
{
	bReplicates = true;
	CartMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("CartMesh"));
	RootComponent = CartMesh;
	CartMesh->SetCollisionProfileName(TEXT("BlockAll"));
}

void ACaveMinecart::BeginPlay()
{
	Super::BeginPlay();
	if (HasAuthority() && TrackStartLocation.IsNearlyZero() && TrackEndLocation.IsNearlyZero())
	{
		TrackStartLocation = GetActorLocation();
		TrackEndLocation = TrackStartLocation + FVector(-1800.f, 0.f, 0.f);
	}
	// F4-05: the cave level was unloaded while nobody was inside; take back what this cart held
	if (HasAuthority())
	{
		if (const UCaveStateSubsystem* Mem = GetWorld() ? GetWorld()->GetSubsystem<UCaveStateSubsystem>() : nullptr)
		{
			int32 Ore = 0;
			float Progress = 0.f;
			if (Mem->RestoreCart(GetSaveKey(), Ore, Progress))
			{
				StoredOreCount = Ore;
				TrackProgress = Progress;
			}
		}
	}
	UpdateCartTransform();
}

void ACaveMinecart::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (HasAuthority() && EndPlayReason == EEndPlayReason::RemovedFromWorld)
	{
		if (UCaveStateSubsystem* Mem = GetWorld() ? GetWorld()->GetSubsystem<UCaveStateSubsystem>() : nullptr)
		{
			Mem->SaveCart(GetSaveKey(), StoredOreCount, TrackProgress);
		}
	}
	Super::EndPlay(EndPlayReason);
}

FName ACaveMinecart::GetSaveKey() const
{
	const ULevel* Level = GetLevel();
	const FString LevelName = Level && Level->GetOuter() ? Level->GetOuter()->GetName() : FString();
	return FName(*FString::Printf(TEXT("%s.%s"), *LevelName, *GetName()));
}

void ACaveMinecart::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ACaveMinecart, StoredOreCount);
	DOREPLIFETIME(ACaveMinecart, TrackProgress);
}

void ACaveMinecart::AddOre(int32 Amount)
{
	if (!HasAuthority() || Amount <= 0)
	{
		return;
	}
	StoredOreCount = FMath::Clamp(StoredOreCount + Amount, 0, MaxOreCapacity);
}

void ACaveMinecart::Interact_Implementation(AController* Interactor)
{
	if (!HasAuthority() || !Interactor)
	{
		return;
	}

	const double Now = GetWorld()->GetTimeSeconds();
	const bool bCoopBoost = (Now - LastPushServerTime <= 2.5) && LastPusher.IsValid() && (LastPusher.Get() != Interactor);
	const float Step = URocketYardScalingLibrary::GetMinecartPushStep(URocketYardScalingLibrary::GetActivePlayerCount(this), bCoopBoost);

	LastPushServerTime = Now;
	LastPusher = Interactor;

	TrackProgress = FMath::Clamp(TrackProgress + Step, 0.f, 1.f);
	UpdateCartTransform();

	if (TrackProgress >= 1.f)
	{
		// F4-05: only what is in the cart counts; pushing an empty cart gives nothing
		const int32 Delivered = StoredOreCount;
		if (Delivered > 0)
		{
			if (AGM_PrisonIsland* GM = GetWorld()->GetAuthGameMode<AGM_PrisonIsland>())
			{
				GM->AddResourceToQuota(FName(TEXT("Stone")), Delivered);
			}
		}
		StoredOreCount = 0;
		TrackProgress = 0.f;
		UpdateCartTransform();

		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor))
		{
			if (Delivered > 0)
			{
				PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Maden arabası teslim edildi! (+%d Taş Kota)"), Delivered)), ENotifySeverity::Success);
			}
			else
			{
				PC->Client_ShowStatusMessage(FText::FromString(TEXT("Araba boş geldi; önce içine cevher koy.")), ENotifySeverity::Warning);
			}
		}
	}
	else if (bCoopBoost)
	{
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor))
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("2x Co-op itiş hızı!")));
		}
	}
}

FText ACaveMinecart::GetInteractPrompt_Implementation() const
{
	return RYUseKeys::Line(ERYUse::Hold, FString::Printf(TEXT("Maden Arabasini It (%d/%d Cevher | %%%d)"), StoredOreCount, MaxOreCapacity, FMath::RoundToInt(TrackProgress * 100.f)));
}

void ACaveMinecart::OnRep_TrackProgress()
{
	UpdateCartTransform();
}

void ACaveMinecart::UpdateCartTransform()
{
	if (!TrackStartLocation.IsNearlyZero() || !TrackEndLocation.IsNearlyZero())
	{
		SetActorLocation(FMath::Lerp(TrackStartLocation, TrackEndLocation, TrackProgress));
	}
}
