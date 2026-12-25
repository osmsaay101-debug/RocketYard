#include "Cave/CaveRubbleBlocker.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RocketYardScaling.h"
#include "Net/UnrealNetwork.h"

ACaveRubbleBlocker::ACaveRubbleBlocker()
{
	bReplicates = true;
	RubbleMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("RubbleMesh"));
	RootComponent = RubbleMesh;
}

void ACaveRubbleBlocker::BeginPlay()
{
	Super::BeginPlay();
	ApplyRubbleVisuals();
}

void ACaveRubbleBlocker::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ACaveRubbleBlocker, bIsBlocking);
	DOREPLIFETIME(ACaveRubbleBlocker, HitsRemaining);
}

void ACaveRubbleBlocker::SetCollapsed(bool bCollapsed)
{
	if (!HasAuthority())
	{
		return;
	}

	bIsBlocking = bCollapsed;
	const int32 ScaledHits = URocketYardScalingLibrary::GetRubbleHitsToClear(URocketYardScalingLibrary::GetActivePlayerCount(this));
	HitsRemaining = bCollapsed ? FMath::Max(1, ScaledHits) : 0;
	ApplyRubbleVisuals();
}

void ACaveRubbleBlocker::Interact_Implementation(AController* Interactor)
{
	if (!HasAuthority() || !bIsBlocking)
	{
		return;
	}

	HitsRemaining = FMath::Max(0, HitsRemaining - 1);
	if (HitsRemaining == 0)
	{
		SetCollapsed(false);
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor))
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Göçük açıldı! Yol temiz.")), ENotifySeverity::Success);
		}
	}
	else if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor))
	{
		PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Göçük kazılıyor (%d vuruş kaldı)"), HitsRemaining)));
	}
}

FText ACaveRubbleBlocker::GetInteractPrompt_Implementation() const
{
	if (!bIsBlocking)
	{
		return FText::GetEmpty();
	}
	return FText::FromString(FString::Printf(TEXT("[E] Göçüğü Kaz (%d vuruş kaldı)"), HitsRemaining));
}

void ACaveRubbleBlocker::OnRep_RubbleState()
{
	ApplyRubbleVisuals();
}

void ACaveRubbleBlocker::ApplyRubbleVisuals()
{
	if (!RubbleMesh)
	{
		return;
	}
	RubbleMesh->SetVisibility(bIsBlocking, true);
	RubbleMesh->SetCollisionProfileName(bIsBlocking ? TEXT("BlockAll") : TEXT("NoCollision"));
}
