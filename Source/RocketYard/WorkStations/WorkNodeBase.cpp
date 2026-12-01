#include "WorkStations/WorkNodeBase.h"
#include "Core/PC_PrisonerController.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"

AWorkNodeBase::AWorkNodeBase()
{
	bReplicates = true;
}

void AWorkNodeBase::Interact_Implementation(AController* Interactor)
{
	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor))
	{
		BP_StartWorkMiniGame(PC);
	}
}

FText AWorkNodeBase::GetInteractPrompt_Implementation() const
{
	return FText::FromString(TEXT("[E] Çalış"));
}

void AWorkNodeBase::CompleteWorkMiniGame(APC_PrisonerController* Worker, bool bIsCoopAssisted)
{
	if (!HasAuthority() || !Worker)
	{
		return;
	}

	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Worker->GetPawn());
	if (!Prisoner || !Prisoner->GetStashComponent())
	{
		return;
	}

	const float TotalChance = BaseContrabandChance + (bIsCoopAssisted ? CoopBonusChance : 0.f);
	if (ContrabandDrops.Num() > 0 && FMath::FRand() <= TotalChance)
	{
		const int32 Index = FMath::RandRange(0, ContrabandDrops.Num() - 1);
		Worker->Client_OpenContrabandChoiceUI(ContrabandDrops[Index]);
		return;
	}

	Prisoner->GetStashComponent()->AddLegalItem(NormalDrop);
}
