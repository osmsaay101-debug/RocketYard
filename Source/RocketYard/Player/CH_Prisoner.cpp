#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Core/InteractableInterface.h"
#include "Core/PC_PrisonerController.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Net/UnrealNetwork.h"

ACH_Prisoner::ACH_Prisoner()
{
	bReplicates = true;
	PrimaryActorTick.bCanEverTick = true;

	FirstPersonCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("FirstPersonCamera"));
	FirstPersonCamera->SetupAttachment(GetCapsuleComponent());
	FirstPersonCamera->SetRelativeLocation(FVector(0.f, 0.f, 64.f));
	FirstPersonCamera->bUsePawnControlRotation = true;

	StashComponent = CreateDefaultSubobject<UCOMP_PrisonerStash>(TEXT("StashComponent"));

	CarryAttachPoint = CreateDefaultSubobject<USceneComponent>(TEXT("CarryAttachPoint"));
	CarryAttachPoint->SetupAttachment(FirstPersonCamera);
	CarryAttachPoint->SetRelativeLocation(FVector(90.f, 0.f, -20.f));
}

void ACH_Prisoner::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (HasAuthority() && StashComponent)
	{
		StashComponent->TickOxygen(DeltaSeconds);
	}
}

void ACH_Prisoner::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	DOREPLIFETIME(ACH_Prisoner, CarriedActor);
}

void ACH_Prisoner::Server_TryInteract_Implementation()
{
	if (!FirstPersonCamera)
	{
		return;
	}

	const FVector Start = FirstPersonCamera->GetComponentLocation();
	const FVector End = Start + (GetControlRotation().Vector() * InteractRange);

	FHitResult HitResult;
	FCollisionQueryParams Params;
	Params.AddIgnoredActor(this);

	if (GetWorld()->LineTraceSingleByChannel(HitResult, Start, End, ECC_Visibility, Params))
	{
		AActor* HitActor = HitResult.GetActor();
		if (HitActor && HitActor->Implements<UInteractableInterface>())
		{
			IInteractableInterface::Execute_Interact(HitActor, GetController());
		}
	}
}

void ACH_Prisoner::Server_MeleeShove_Implementation()
{
	if (!FirstPersonCamera)
	{
		return;
	}

	const FVector Start = FirstPersonCamera->GetComponentLocation();
	const FVector End = Start + (GetControlRotation().Vector() * ShoveRange);

	FHitResult HitResult;
	FCollisionQueryParams Params;
	Params.AddIgnoredActor(this);

	if (GetWorld()->LineTraceSingleByChannel(HitResult, Start, End, ECC_Pawn, Params))
	{
		if (ACH_Prisoner* TargetPrisoner = Cast<ACH_Prisoner>(HitResult.GetActor()))
		{
			if (UCOMP_PrisonerStash* TargetStash = TargetPrisoner->GetStashComponent())
			{
				const FVector DropLoc = TargetPrisoner->GetActorLocation() + TargetPrisoner->GetActorForwardVector() * 60.f;
				const int32 Dropped = TargetStash->DropPersonalCash(0.35f, DropLoc);
				if (Dropped > 0)
				{
					if (APC_PrisonerController* TargetPC = Cast<APC_PrisonerController>(TargetPrisoner->GetController()))
					{
						TargetPC->Client_ShowStatusMessage(FText::FromString(TEXT("Biri sana vurdu! Cebinden para düştü!")));
					}
					if (APC_PrisonerController* MyPC = Cast<APC_PrisonerController>(GetController()))
					{
						MyPC->Client_ShowStatusMessage(FText::FromString(TEXT("Darbe! Rakibin cebinden para düştü!")));
					}
				}
			}
		}
	}
}

void ACH_Prisoner::Server_AttachCarriedActor_Implementation(AActor* TargetActor)
{
	if (!TargetActor || CarriedActor || !CarryAttachPoint)
	{
		return;
	}

	CarriedActor = TargetActor;
	TargetActor->SetReplicateMovement(false);
	TargetActor->AttachToComponent(CarryAttachPoint, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
}

void ACH_Prisoner::Server_DropCarriedActor_Implementation()
{
	if (!CarriedActor)
	{
		return;
	}

	CarriedActor->DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
	CarriedActor->SetReplicateMovement(true);
	CarriedActor = nullptr;
}
