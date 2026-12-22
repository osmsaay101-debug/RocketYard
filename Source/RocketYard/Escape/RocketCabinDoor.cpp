#include "Escape/RocketCabinDoor.h"
#include "Escape/RocketSiteBase.h"
#include "Components/BoxComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Player/CH_Prisoner.h"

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

ERYHandGesture ARocketCabinDoor::GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const
{
	switch (Spot)
	{
	case ERocketCabinSpot::Launch: return ERYHandGesture::Press;
	case ERocketCabinSpot::Enter:  return ERYHandGesture::Pull;
	case ERocketCabinSpot::Exit:   return ERYHandGesture::Push;
	default:                       return ERYHandGesture::None; // a seat
	}
}

FText ARocketCabinDoor::GetInteractPrompt_Implementation() const
{
	// The prompt is only drawn on the looking player's own machine
	const APlayerController* Local = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
	const ACH_Prisoner* Me = Local ? Cast<ACH_Prisoner>(Local->GetPawn()) : nullptr;
	const bool bSeated = Me && Me->IsSeated();
	switch (Spot)
	{
	case ERocketCabinSpot::Exit:
		return FText::FromString(bSeated ? TEXT("[E] Koltuktan Kalk") : TEXT("[E] Roketten Cik"));
	case ERocketCabinSpot::Seat:
		return FText::FromString(bSeated ? TEXT("[E] Koltuktan Kalk") : TEXT("[E] Koltuga Otur"));
	case ERocketCabinSpot::Launch:
		return FText::FromString(TEXT("[E] Kalkis Dugmesi"));
	default:
		return FText::FromString(TEXT("[E] Roketin Icine Gir"));
	}
}
