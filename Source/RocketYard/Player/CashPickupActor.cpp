#include "Player/CashPickupActor.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Net/UnrealNetwork.h"

ACashPickupActor::ACashPickupActor()
{
	bReplicates = true;
	SetReplicateMovement(true);

	PickupCollision = CreateDefaultSubobject<USphereComponent>(TEXT("PickupCollision"));
	PickupCollision->InitSphereRadius(40.f);
	PickupCollision->SetCollisionProfileName(TEXT("BlockAllDynamic"));
	RootComponent = PickupCollision;

	CashMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("CashMesh"));
	CashMesh->SetupAttachment(RootComponent);
	CashMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
}

void ACashPickupActor::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	DOREPLIFETIME(ACashPickupActor, CashAmount);
}

void ACashPickupActor::Interact_Implementation(AController* Interactor)
{
	if (!HasAuthority() || !Interactor)
	{
		return;
	}

	if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Interactor->GetPawn()))
	{
		if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
		{
			Stash->AddPersonalCoins(CashAmount);
			Destroy();
		}
	}
}

FText ACashPickupActor::GetInteractPrompt_Implementation() const
{
	return FText::Format(FText::FromString(TEXT("[E] Parayı Al (${0})")), FText::AsNumber(CashAmount));
}
