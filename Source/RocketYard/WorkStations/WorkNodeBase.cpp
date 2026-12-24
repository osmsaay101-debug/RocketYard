#include "WorkStations/WorkNodeBase.h"
#include "Core/PC_PrisonerController.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_PrisonerTools.h"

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

int32 AWorkNodeBase::BeginWorkSession(APC_PrisonerController* Worker)
{
	if (!HasAuthority() || !Worker || !GetWorld())
	{
		return 0;
	}

	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Worker->GetPawn());
	if (!Prisoner || Prisoner->IsTased())
	{
		Worker->Client_ShowStatusMessage(FText::FromString(TEXT("Sok halindeyken calisamazsin.")), ENotifySeverity::Warning);
		return 0;
	}
	if (FVector::Dist(Prisoner->GetActorLocation(), GetActorLocation()) > 420.f)
	{
		Worker->Client_ShowStatusMessage(FText::FromString(TEXT("Is noktasina cok uzaksin.")), ENotifySeverity::Warning);
		return 0;
	}
	// G-150: the work is done with his own tool
	const int32 Needed = JobType == EWorkJobType::Mining ? UCOMP_PrisonerTools::Pick : JobType == EWorkJobType::Woodcutting ? UCOMP_PrisonerTools::Axe
		: JobType == EWorkJobType::Fishing ? UCOMP_PrisonerTools::Rod : INDEX_NONE;
	if (Needed != INDEX_NONE && !Prisoner->GetToolsComponent()->RequireTool(Needed))
	{
		return 0;
	}

	const double Now = GetWorld()->GetTimeSeconds();
	ActiveWorkSessions.PruneExpired(Now);

	if (const double* CooldownUntil = PlayerCooldownEndTimes.Find(Worker))
	{
		if (Now < *CooldownUntil)
		{
			Worker->Client_ShowStatusMessage(FText::FromString(TEXT("Biraz bekle, yeni ise hemen baslanamaz.")), ENotifySeverity::Warning);
			return 0;
		}
	}

	ActiveWorkSessions.RemoveByOwner(Worker, this);
	return ActiveWorkSessions.Create(Worker, this, Now, MinWorkDuration, WorkSessionTimeout);
}

void AWorkNodeBase::CancelWorkSession(APC_PrisonerController* Worker)
{
	if (HasAuthority() && Worker)
	{
		ActiveWorkSessions.RemoveByOwner(Worker, this);
	}
}

bool AWorkNodeBase::CompleteWorkMiniGame(APC_PrisonerController* Worker, int32 SessionId)
{
	if (!HasAuthority() || !Worker || !GetWorld())
	{
		return false;
	}

	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Worker->GetPawn());
	if (!Prisoner || !Prisoner->GetStashComponent() || Prisoner->IsTased())
	{
		Worker->Client_ShowStatusMessage(FText::FromString(TEXT("Su an bu isi tamamlayamazsin.")), ENotifySeverity::Warning);
		return false;
	}

	const double Now = GetWorld()->GetTimeSeconds();
	ActiveWorkSessions.PruneExpired(Now);

	RocketYardSessions::FWorkNodeSession* SessionPtr = nullptr;
	const RocketYardSessions::ERejectReason Reason = ActiveWorkSessions.Validate(SessionId, Worker, this, Now, SessionPtr);
	if (Reason != RocketYardSessions::ERejectReason::None)
	{
		Worker->Client_ShowStatusMessage(FText::FromString(RocketYardSessions::RejectReasonToTurkish(Reason)), ENotifySeverity::Warning);
		return false;
	}

	const bool bIsCoopAssisted = ActiveWorkSessions.CountActiveForSource(this, Worker, Now) > 0;

	RocketYardSessions::FWorkNodeSession Consumed;
	if (!ActiveWorkSessions.Consume(SessionId, Consumed))
	{
		Worker->Client_ShowStatusMessage(FText::FromString(TEXT("Oturum zaten tamamlandi.")), ENotifySeverity::Warning);
		return false;
	}

	PlayerCooldownEndTimes.Add(Worker, Now + static_cast<double>(WorkCooldownSeconds));

	const float TotalChance = BaseContrabandChance + (bIsCoopAssisted ? CoopBonusChance : 0.f);
	if (ContrabandDrops.Num() > 0 && FMath::FRand() <= TotalChance)
	{
		const int32 Index = FMath::RandRange(0, ContrabandDrops.Num() - 1);
		Worker->OfferContrabandFind(ContrabandDrops[Index], this);
		return true;
	}

	FInventoryItemData Drop = NormalDrop;
	if (Drop.ItemId.IsNone())
	{
		switch (JobType)
		{
		case EWorkJobType::Woodcutting:
			Drop.ItemId = FName(TEXT("Wood"));
			Drop.DisplayName = FText::FromString(TEXT("Odun"));
			break;
		case EWorkJobType::Mining:
			Drop.ItemId = FName(TEXT("IronOre"));
			Drop.DisplayName = FText::FromString(TEXT("Maden Cevheri"));
			break;
		case EWorkJobType::Farming:
			Drop.ItemId = FName(TEXT("Crop"));
			Drop.DisplayName = FText::FromString(TEXT("Tarla Mahsulu"));
			break;
		case EWorkJobType::Fishing:
		default:
			Drop.ItemId = FName(TEXT("Fish"));
			Drop.DisplayName = FText::FromString(TEXT("Balik"));
			break;
		}
		Drop.Quantity = 1;
		Drop.QuotaValue = 1;
	}

	if (bIsCoopAssisted)
	{
		Drop.Quantity = FMath::Max(1, Drop.Quantity) + 1;
	}

	UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent();
	Stash->AddLegalItem(Drop);
	const FString ItemLabel = Drop.DisplayName.IsEmpty() ? Drop.ItemId.ToString() : Drop.DisplayName.ToString();
	const FString CoopSuffix = bIsCoopAssisted ? TEXT(" [CO-OP BONUSU!]") : TEXT("");
	Worker->Client_ShowStatusMessage(FText::FromString(FString::Printf(
		TEXT("+%d %s toplandi!%s"), FMath::Max(1, Drop.Quantity), *ItemLabel, *CoopSuffix)), ENotifySeverity::Success);
	return true;
}
