#include "AI_And_Events/AI_GuardPatrol.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Core/PC_PrisonerController.h"
#include "Net/UnrealNetwork.h"

AAI_GuardPatrol::AAI_GuardPatrol()
{
	bReplicates = true;
}

void AAI_GuardPatrol::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	DOREPLIFETIME(AAI_GuardPatrol, bIsAlerted);
}

bool AAI_GuardPatrol::PerformInspectionOnPrisoner(ACH_Prisoner* TargetPrisoner)
{
	if (!HasAuthority() || !TargetPrisoner || !TargetPrisoner->GetStashComponent())
	{
		return false;
	}

	UCOMP_PrisonerStash* Stash = TargetPrisoner->GetStashComponent();
	const int32 ConfiscatedCount = Stash->ConfiscateContraband();

	if (ConfiscatedCount > 0)
	{
		Stash->bIsInSolitaryCell = true;
		bIsAlerted = true;

		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(TargetPrisoner->GetController()))
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Üst aramasında kaçak mal yakalandı! Hücre cezası.")));
		}
		return true;
	}

	return false;
}
