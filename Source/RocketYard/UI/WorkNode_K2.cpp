#include "UI/WorkNode_K2.h"
#include "Components/StaticMeshComponent.h"
#include "UI/PC_PrisonerController_K2.h"

AWorkNode_K2::AWorkNode_K2()
{
	StationMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("StationMesh"));
	RootComponent = StationMesh;
	StationMesh->SetCollisionProfileName(TEXT("BlockAll"));
}

void AWorkNode_K2::Interact_Implementation(AController* Interactor)
{
	Super::Interact_Implementation(Interactor);

	if (APC_PrisonerController_K2* PC = Cast<APC_PrisonerController_K2>(Interactor))
	{
		const int32 SessionId = BeginWorkSession(PC);
		if (SessionId > 0)
		{
			PC->Client_OpenWorkMiniGame(this, SessionId);
		}
	}
}

FText AWorkNode_K2::GetInteractPrompt_Implementation() const
{
	switch (JobType)
	{
	case EWorkJobType::Woodcutting:
		return FText::FromString(TEXT("[E] Odun Kes"));
	case EWorkJobType::Mining:
		return FText::FromString(TEXT("[E] Maden Kaz"));
	case EWorkJobType::Farming:
		return FText::FromString(TEXT("[E] Tarla Bic"));
	case EWorkJobType::Fishing:
		return FText::FromString(TEXT("[E] Balik Tut"));
	default:
		return FText::FromString(TEXT("[E] Calis"));
	}
}
