#include "Escape/RocketCabinDoor.h"
#include "Escape/RocketSiteBase.h"
#include "Components/BoxComponent.h"
#include "Core/PC_PrisonerController.h"

ARocketCabinDoor::ARocketCabinDoor()
{
	bReplicates = false;
	PrimaryActorTick.bCanEverTick = false;

	InteractBox = CreateDefaultSubobject<UBoxComponent>(TEXT("InteractBox"));
	RootComponent = InteractBox;
	InteractBox->SetMobility(EComponentMobility::Movable);
	InteractBox->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	InteractBox->SetCollisionResponseToAllChannels(ECR_Ignore);
	InteractBox->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	InteractBox->SetCanEverAffectNavigation(false);
}

void ARocketCabinDoor::Setup(ARocketSiteBase* InSite, ERocketCabinSpot InSpot, int32 InSeatIndex, const FVector& Extent)
{
	Site = InSite;
	Spot = InSpot;
	SeatIndex = InSeatIndex;
	InteractBox->SetBoxExtent(Extent);
}

void ARocketCabinDoor::SetUsable(bool bUsable)
{
	InteractBox->SetCollisionEnabled(bUsable ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
}

bool ARocketCabinDoor::IsUsable() const
{
	return InteractBox->GetCollisionEnabled() != ECollisionEnabled::NoCollision;
}

void ARocketCabinDoor::Interact_Implementation(AController* Interactor)
{
	if (!HasAuthority() || !Site.IsValid() || !IsUsable())
	{
		return;
	}
	Site->UseCabinSpot(Cast<APC_PrisonerController>(Interactor), this);
}

FText ARocketCabinDoor::GetInteractPrompt_Implementation() const
{
	switch (Spot)
	{
	case ERocketCabinSpot::Exit:
		return FText::FromString(TEXT("[E] Roketten Cik"));
	case ERocketCabinSpot::Seat:
		return FText::FromString(TEXT("[E] Koltuga Otur"));
	default:
		return FText::FromString(TEXT("[E] Roketin Icine Gir"));
	}
}
