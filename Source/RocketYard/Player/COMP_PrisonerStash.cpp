#include "Player/COMP_PrisonerStash.h"
#include "Player/CashPickupActor.h"
#include "Core/GM_PrisonIsland.h"
#include "Net/UnrealNetwork.h"

UCOMP_PrisonerStash::UCOMP_PrisonerStash()
{
	SetIsReplicatedByDefault(true);
}

void UCOMP_PrisonerStash::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	DOREPLIFETIME(UCOMP_PrisonerStash, LegalBasket);
	DOREPLIFETIME(UCOMP_PrisonerStash, SecretStash);
	DOREPLIFETIME(UCOMP_PrisonerStash, PersonalBlackMarketCoins);
	DOREPLIFETIME(UCOMP_PrisonerStash, SuspicionLevel);
	DOREPLIFETIME(UCOMP_PrisonerStash, bHasXRayProofBag);
	DOREPLIFETIME(UCOMP_PrisonerStash, bIsInSolitaryCell);
	DOREPLIFETIME(UCOMP_PrisonerStash, CurrentOxygen);
	DOREPLIFETIME(UCOMP_PrisonerStash, bIsUnderwater);
}

void UCOMP_PrisonerStash::AddLegalItem(const FInventoryItemData& NewItem)
{
	if (!GetOwner() || !GetOwner()->HasAuthority())
	{
		return;
	}

	for (FInventoryItemData& Existing : LegalBasket)
	{
		if (Existing.ItemId == NewItem.ItemId)
		{
			Existing.Quantity += FMath::Max(1, NewItem.Quantity);
			return;
		}
	}

	LegalBasket.Add(NewItem);
}

void UCOMP_PrisonerStash::AddContrabandItem(const FInventoryItemData& NewItem)
{
	if (!GetOwner() || !GetOwner()->HasAuthority())
	{
		return;
	}

	for (FInventoryItemData& Existing : SecretStash)
	{
		if (Existing.ItemId == NewItem.ItemId)
		{
			Existing.Quantity += FMath::Max(1, NewItem.Quantity);
			return;
		}
	}

	SecretStash.Add(NewItem);
}

void UCOMP_PrisonerStash::AddSuspicion(float Amount)
{
	if (GetOwner() && GetOwner()->HasAuthority())
	{
		SuspicionLevel = FMath::Clamp(SuspicionLevel + Amount, 0.f, 100.f);
	}
}

void UCOMP_PrisonerStash::ReduceSuspicion(float Amount)
{
	if (GetOwner() && GetOwner()->HasAuthority())
	{
		SuspicionLevel = FMath::Clamp(SuspicionLevel - Amount, 0.f, 100.f);
	}
}

void UCOMP_PrisonerStash::ResetSuspicion()
{
	if (GetOwner() && GetOwner()->HasAuthority())
	{
		SuspicionLevel = 0.f;
	}
}

int32 UCOMP_PrisonerStash::ConfiscateContraband()
{
	if (!GetOwner() || !GetOwner()->HasAuthority() || bHasXRayProofBag)
	{
		return 0;
	}

	int32 TotalConfiscated = 0;
	for (const FInventoryItemData& Item : SecretStash)
	{
		TotalConfiscated += FMath::Max(1, Item.Quantity);
	}

	SecretStash.Empty();
	return TotalConfiscated;
}

bool UCOMP_PrisonerStash::HasContraband() const
{
	return SecretStash.Num() > 0;
}

void UCOMP_PrisonerStash::AddPersonalCoins(int32 Amount)
{
	if (GetOwner() && GetOwner()->HasAuthority() && Amount > 0)
	{
		PersonalBlackMarketCoins += Amount;
	}
}

bool UCOMP_PrisonerStash::SpendPersonalCoins(int32 Amount)
{
	if (!GetOwner() || !GetOwner()->HasAuthority() || Amount <= 0 || PersonalBlackMarketCoins < Amount)
	{
		return false;
	}

	PersonalBlackMarketCoins -= Amount;
	return true;
}

int32 UCOMP_PrisonerStash::DropPersonalCash(float DropPercent, const FVector& SpawnLocation)
{
	if (!GetOwner() || !GetOwner()->HasAuthority() || PersonalBlackMarketCoins <= 0 || !GetWorld())
	{
		return 0;
	}

	const int32 DropAmount = FMath::Clamp(FMath::RoundToInt(PersonalBlackMarketCoins * FMath::Clamp(DropPercent, 0.f, 1.f)), 1, PersonalBlackMarketCoins);
	PersonalBlackMarketCoins -= DropAmount;

	FActorSpawnParameters SpawnParams;
	SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
	if (ACashPickupActor* CashActor = GetWorld()->SpawnActor<ACashPickupActor>(ACashPickupActor::StaticClass(), SpawnLocation, FRotator::ZeroRotator, SpawnParams))
	{
		CashActor->CashAmount = DropAmount;
	}

	return DropAmount;
}

void UCOMP_PrisonerStash::SetUnderwater(bool bNewUnderwater)
{
	if (GetOwner() && GetOwner()->HasAuthority())
	{
		bIsUnderwater = bNewUnderwater;
	}
}

void UCOMP_PrisonerStash::TickOxygen(float DeltaTime)
{
	if (!GetOwner() || !GetOwner()->HasAuthority())
	{
		return;
	}

	if (bIsUnderwater)
	{
		if (CurrentOxygen > 0.f)
		{
			CurrentOxygen = FMath::Max(0.f, CurrentOxygen - OxygenDrainRate * DeltaTime);
			if (CurrentOxygen <= 0.f)
			{
				OnOxygenDepleted.Broadcast();
			}
		}
	}
	else
	{
		CurrentOxygen = FMath::Min(MaxOxygen, CurrentOxygen + OxygenRecoverRate * DeltaTime);
	}
}

void UCOMP_PrisonerStash::Server_DepositToSharedVault_Implementation(int32 Amount)
{
	if (SpendPersonalCoins(Amount))
	{
		if (AGM_PrisonIsland* GM = GetWorld()->GetAuthGameMode<AGM_PrisonIsland>())
		{
			GM->ContributeToSharedVault(Amount);
		}
	}
}
