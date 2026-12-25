#include "Escape/RocketLaunchButton.h"
#include "Escape/RocketSiteBase.h"
#include "Components/BoxComponent.h"
#include "Core/PC_PrisonerController.h"

ARocketLaunchButton::ARocketLaunchButton()
{
	bReplicates = false;
	PrimaryActorTick.bCanEverTick = false;

	InteractBox = CreateDefaultSubobject<UBoxComponent>(TEXT("InteractBox"));
	RootComponent = InteractBox;
	InteractBox->SetMobility(EComponentMobility::Movable);
	InteractBox->SetBoxExtent(FVector(15.f, 15.f, 13.f));
	InteractBox->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	InteractBox->SetCollisionResponseToAllChannels(ECR_Ignore);
	InteractBox->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	InteractBox->SetCanEverAffectNavigation(false);
}

void ARocketLaunchButton::SetUsable(bool bUsable)
{
	InteractBox->SetCollisionEnabled(bUsable ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
}

bool ARocketLaunchButton::IsUsable() const
{
	return InteractBox->GetCollisionEnabled() != ECollisionEnabled::NoCollision;
}

void ARocketLaunchButton::Interact_Implementation(AController* Interactor)
{
	ARocketSiteBase* Site = Cast<ARocketSiteBase>(GetOwner());
	if (Site && Site->HasAuthority() && IsUsable())
	{
		Site->UseLaunchButton(Cast<APC_PrisonerController>(Interactor));
	}
}

FText ARocketLaunchButton::GetInteractPrompt_Implementation() const
{
	return FText::FromString(TEXT("[E] Kalkış Düğmesi"));
}
