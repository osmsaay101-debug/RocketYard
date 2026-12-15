#include "Cave/CaveMinecart.h"
#include "Components/StaticMeshComponent.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RocketYardScaling.h"
#include "Engine/World.h"
#include "Net/UnrealNetwork.h"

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
	UpdateCartTransform();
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
		const int32 Delivered = FMath::Max(1, StoredOreCount);
		if (AGM_PrisonIsland* GM = GetWorld()->GetAuthGameMode<AGM_PrisonIsland>())
		{
			GM->AddResourceToQuota(FName(TEXT("Stone")), Delivered);
		}
		StoredOreCount = 0;
		TrackProgress = 0.f;
		UpdateCartTransform();

		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor))
		{
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Maden arabasi teslim edildi! (+%d Tas Kota)"), Delivered)), ENotifySeverity::Success);
		}
	}
	else if (bCoopBoost)
	{
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor))
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("2x Co-op itis hizi!")));
		}
	}
}

FText ACaveMinecart::GetInteractPrompt_Implementation() const
{
	return FText::FromString(FString::Printf(TEXT("[E] Maden Arabasini It (%d/%d Cevher | %%%d)"), StoredOreCount, MaxOreCapacity, FMath::RoundToInt(TrackProgress * 100.f)));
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
