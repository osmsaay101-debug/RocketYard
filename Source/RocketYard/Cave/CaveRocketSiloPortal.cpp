#include "Cave/CaveRocketSiloPortal.h"
#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/LatentActionManager.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"

ACaveRocketSiloPortal::ACaveRocketSiloPortal()
{
	bReplicates = true;

	PortalMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("PortalMesh"));
	RootComponent = PortalMesh;
	PortalMesh->SetCollisionProfileName(TEXT("BlockAll"));

	DarknessVeilMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("DarknessVeilMesh"));
	DarknessVeilMesh->SetupAttachment(RootComponent);
	DarknessVeilMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	DarknessVeilMesh->SetCastShadow(false);

	InteractBox = CreateDefaultSubobject<UBoxComponent>(TEXT("InteractBox"));
	InteractBox->SetupAttachment(RootComponent);
	InteractBox->SetBoxExtent(FVector(220.f, 220.f, 200.f));
	InteractBox->SetRelativeLocation(FVector(0.f, 0.f, 150.f));
	InteractBox->SetCollisionProfileName(TEXT("BlockAllDynamic"));
	InteractBox->SetCollisionResponseToChannel(ECC_Pawn, ECR_Overlap);
}

FLatentActionInfo ACaveRocketSiloPortal::MakeLatentInfo()
{
	FLatentActionInfo Info;
	Info.CallbackTarget = this;
	Info.UUID = ++LatentUUID;
	Info.Linkage = 0;
	return Info;
}

void ACaveRocketSiloPortal::Interact_Implementation(AController* Interactor)
{
	if (!HasAuthority() || !Interactor)
	{
		return;
	}

	APawn* Pawn = Interactor->GetPawn();
	if (!Pawn)
	{
		return;
	}

	if (FVector::DistSquared(Pawn->GetActorLocation(), GetActorLocation()) > FMath::Square(MaxInteractDistance))
	{
		return;
	}

	if (bIsReturnToCavePortal && bStreamCaveOnReturn && !CaveInteriorLevelName.IsNone())
	{
		UGameplayStatics::LoadStreamLevel(this, CaveInteriorLevelName, true, false, MakeLatentInfo());
	}

	FVector DestLoc = TargetWorldLocation;
	FRotator DestRot = TargetWorldRotation;
	AActor* ResolvedTarget = TargetPortalActor.Get();
	if (!ResolvedTarget)
	{
		if (UWorld* World = GetWorld())
		{
			for (TActorIterator<ACaveRocketSiloPortal> It(World); It; ++It)
			{
				ACaveRocketSiloPortal* Candidate = *It;
				if (Candidate && Candidate != this && Candidate->bIsReturnToCavePortal != bIsReturnToCavePortal)
				{
					ResolvedTarget = Candidate;
					break;
				}
			}
		}
	}

	if (ResolvedTarget)
	{
		DestRot = ResolvedTarget->GetActorRotation();
		DestLoc = ResolvedTarget->GetActorLocation()
			+ ResolvedTarget->GetActorForwardVector() * ArrivalForwardOffset
			+ FVector(0.f, 0.f, 95.f);
	}

	if (ACharacter* Char = Cast<ACharacter>(Pawn))
	{
		if (UCharacterMovementComponent* MoveComp = Char->GetCharacterMovement())
		{
			MoveComp->StopMovementImmediately();
		}
	}

	Pawn->TeleportTo(DestLoc, DestRot, false, true);
	Interactor->SetControlRotation(DestRot);

	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor))
	{
		const FText Msg = bIsReturnToCavePortal
			? FText::FromString(TEXT("Madenin derin kristal odasina dondun."))
			: FText::FromString(TEXT("Gizli Roket Silosuna gectin!"));
		PC->Client_ShowStatusMessage(Msg);
	}
}

FText ACaveRocketSiloPortal::GetInteractPrompt_Implementation() const
{
	return bIsReturnToCavePortal
		? FText::FromString(TEXT("[E] Maden Magarasina Don"))
		: FText::FromString(TEXT("[E] Gizli Roket Silosuna Gec"));
}
