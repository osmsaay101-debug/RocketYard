#include "Core/PS_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_PrisonerTools.h"
#include "Player/COMP_Smoking.h"
#include "Net/UnrealNetwork.h"

void APS_Prisoner::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(APS_Prisoner, PrisonerNumber);
	DOREPLIFETIME(APS_Prisoner, bKnowsLocks);
	DOREPLIFETIME(APS_Prisoner, Stats); // G-173. Not in CopyProperties: the next match begins at 0; a rejoin gets them in AGM_PrisonIsland::AttachRecord
}

FString APS_Prisoner::GetPlayerKey() const
{
	const FUniqueNetIdRepl& Id = GetUniqueId();
	if (Id.IsValid())
	{
		return Id.GetType().ToString() + TEXT(":") + Id->ToString();
	}
	return TEXT("NAME:") + GetPlayerName();
}

bool APS_Prisoner::HasStableOnlineId() const
{
	const FUniqueNetIdRepl& Id = GetUniqueId();
	return Id.IsValid() && Id.GetType() == FName(TEXT("STEAM"));
}

void APS_Prisoner::SetPendingRecord(const FRYPrisonerRecord& InRecord)
{
	Record = InRecord;
	bRecordPending = true;
	PrisonerNumber = InRecord.PrisonerNumber;
	LookIndex = InRecord.LookIndex;
	CellNumber = InRecord.CellNumber;
	bKnowsLocks |= InRecord.bKnowsLocks;
}

FRYPrisonerRecord APS_Prisoner::BuildRecord(const UCOMP_PrisonerStash* LiveStash) const
{
	FRYPrisonerRecord Out = Record;
	Out.PlayerKey = GetPlayerKey();
	Out.DisplayName = GetPlayerName();
	Out.JoinSlot = JoinSlot;
	Out.PrisonerNumber = PrisonerNumber;
	Out.LookIndex = LookIndex;
	Out.CellNumber = CellNumber;
	Out.bKnowsLocks = bKnowsLocks;
	Out.Stats = Stats; // G-173
	if (LiveStash && !bRecordPending)
	{
		Out.Coins = LiveStash->PersonalBlackMarketCoins;
		Out.LegalBasket.Reset(); // goods are pieces in the world: an old save's basket was emptied before him, once
		Out.SecretStash = LiveStash->SecretStash;
		Out.bHasXRayProofBag = LiveStash->bHasXRayProofBag;
		Out.bHasOxygenTank = LiveStash->bHasOxygenTank;
		Out.bHasSoilVacuum = LiveStash->bHasSoilVacuum;
		Out.bHasChainSaw = LiveStash->bHasChainSaw;
		Out.bHasFishingNet = LiveStash->bHasFishingNet;
		Out.bHasFeltSoles = LiveStash->bHasFeltSoles;
		Out.bHasPass = LiveStash->bHasPass;
		if (const UCOMP_PrisonerTools* Tools = LiveStash->GetOwner() ? LiveStash->GetOwner()->FindComponentByClass<UCOMP_PrisonerTools>() : nullptr)
		{
			Out.ToolLevels = Tools->GetToolLevels();
			Out.ToolLevels.SetNum(UCOMP_PrisonerTools::Bag); // the bag has a number of its own (G-238)
			Out.BagLevel = Tools->GetToolLevel(UCOMP_PrisonerTools::Bag);
			Out.OwnedTools = Tools->GetTakenTools(); // G-150
		}
		if (const UCOMP_Smoking* Smoking = LiveStash->GetOwner() ? LiveStash->GetOwner()->FindComponentByClass<UCOMP_Smoking>() : nullptr)
		{
			Out.Cigarettes = Smoking->GetPacks(); // G-126
		}
	}
	return Out;
}

void APS_Prisoner::CaptureFromStash(const UCOMP_PrisonerStash* Stash)
{
	if (!Stash || bRecordPending)
	{
		return; // a pending record was never put on this pawn: it is still the truth
	}
	Record = BuildRecord(Stash);
	bRecordPending = true;
}

bool APS_Prisoner::ApplyPendingRecord(UCOMP_PrisonerStash* Stash)
{
	if (!Stash || !bRecordPending)
	{
		return false;
	}
	Stash->RestoreFromRecord(Record);
	if (UCOMP_PrisonerTools* Tools = Stash->GetOwner() ? Stash->GetOwner()->FindComponentByClass<UCOMP_PrisonerTools>() : nullptr)
	{
		Tools->RestoreLevels(Record.ToolLevels, Record.BagLevel);
		Tools->RestoreTaken(Record.OwnedTools); // G-150
	}
	if (UCOMP_Smoking* Smoking = Stash->GetOwner() ? Stash->GetOwner()->FindComponentByClass<UCOMP_Smoking>() : nullptr)
	{
		Smoking->RestorePacks(Record.Cigarettes);
	}
	bRecordPending = false;
	return true;
}

void APS_Prisoner::CopyProperties(APlayerState* PlayerState)
{
	Super::CopyProperties(PlayerState);
	if (APS_Prisoner* Target = Cast<APS_Prisoner>(PlayerState))
	{
		// seamless travel (F6-03) and inactive copies keep the prisoner; the pawn's live stash was captured on unpossess
		Target->Record = Record;
		Target->bRecordPending = bRecordPending;
		Target->PrisonerNumber = PrisonerNumber;
		Target->LookIndex = LookIndex;
		Target->CellNumber = CellNumber;
		Target->bKnowsLocks = bKnowsLocks;
		Target->Avatar = Avatar;
		Target->JoinSlot = JoinSlot;
	}
}

void APS_Prisoner::OverrideWith(APlayerState* PlayerState)
{
	Super::OverrideWith(PlayerState);
	if (APS_Prisoner* Source = Cast<APS_Prisoner>(PlayerState))
	{
		Record = Source->Record;
		bRecordPending = Source->bRecordPending;
		PrisonerNumber = Source->PrisonerNumber;
		LookIndex = Source->LookIndex;
		CellNumber = Source->CellNumber;
		bKnowsLocks = Source->bKnowsLocks;
		Avatar = Source->Avatar;
		JoinSlot = Source->JoinSlot;
	}
}
