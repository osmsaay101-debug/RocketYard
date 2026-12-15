#include "Activities/PrisonMiniGameActor.h"
#include "Core/PC_PrisonerController.h"
#include "Player/CH_Prisoner.h"

APrisonMiniGameActor::APrisonMiniGameActor()
{
	bReplicates = true;
	bAlwaysRelevant = true;
}

ACH_Prisoner* APrisonMiniGameActor::GetPrisoner(const APC_PrisonerController* Player)
{
	return Player ? Cast<ACH_Prisoner>(Player->GetPawn()) : nullptr;
}

bool APrisonMiniGameActor::CanPlay(const APC_PrisonerController* Player) const
{
	const ACH_Prisoner* Prisoner = GetPrisoner(Player);
	return Prisoner && !Prisoner->IsTased()
		&& FVector::Dist(Prisoner->GetActorLocation(), GetActorLocation()) <= PlayRange;
}

void APrisonMiniGameActor::Tell(APC_PrisonerController* Player, const FString& Message, ENotifySeverity Severity)
{
	if (Player)
	{
		Player->Client_ShowStatusMessage(FText::FromString(Message), Severity);
	}
}
