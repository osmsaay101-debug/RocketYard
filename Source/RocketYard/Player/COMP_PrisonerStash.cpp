#include "Player/COMP_PrisonerStash.h"
#include "Player/CashPickupActor.h"
#include "Player/CH_Prisoner.h"
#include "Player/ItemPickupActor.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RY_PersistTypes.h"
#include "GameFramework/Pawn.h"
#include "Net/UnrealNetwork.h"
#include "Environment/SeaWaterVolume.h"

namespace
{
	bool IsHeadBelowSea(const UObject* WorldContext, const FVector& PawnLocation)
	{
		constexpr float EyeHeight = 64.f;
		// F4-06: real sea water volumes; the volcano mine goes below sea level but is not covered, so it stays dry
		return USeaWaterLibrary::IsPointInWater(WorldContext, PawnLocation + FVector(0.f, 0.f, EyeHeight));
	}
}

UCOMP_PrisonerStash::UCOMP_PrisonerStash()
{
	SetIsReplicatedByDefault(true);
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.TickInterval = 0.25f;
}

void UCOMP_PrisonerStash::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);

	if (!GetOwner() || !GetOwner()->HasAuthority())
	{
		return;
	}

	if (PaceTimeRemaining > 0.f)
	{
		PaceTimeRemaining = FMath::Max(0.f, PaceTimeRemaining - DeltaTime * (bIsInsideCave ? 1.f : 2.f));
		if (PaceTimeRemaining <= 0.f)
		{
			BodyPace = 1.f;
		}
	}

	if (VoiceEffectTimeRemaining > 0.f)
	{
		// Outdoors in fresh oxygen air, voice pitch effects wear off 2x faster than inside the cave
		const float DecayMultiplier = bIsInsideCave ? 1.0f : 2.0f;
		VoiceEffectTimeRemaining = FMath::Max(0.f, VoiceEffectTimeRemaining - DeltaTime * DecayMultiplier);
		if (VoiceEffectTimeRemaining <= 0.f)
		{
			VoicePitchSemitones = 0.f;
			OnVoicePitchChanged.Broadcast(VoicePitchSemitones, 0.f);
		}
	}
}

void UCOMP_PrisonerStash::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	// F1-12: Stash arrays and personal cash replicate strictly to owning client (COND_OwnerOnly)
	DOREPLIFETIME_CONDITION(UCOMP_PrisonerStash, LegalBasket, COND_OwnerOnly);
	DOREPLIFETIME_CONDITION(UCOMP_PrisonerStash, SecretStash, COND_OwnerOnly);
	DOREPLIFETIME_CONDITION(UCOMP_PrisonerStash, PersonalBlackMarketCoins, COND_OwnerOnly);
	DOREPLIFETIME(UCOMP_PrisonerStash, SuspicionLevel);
	DOREPLIFETIME(UCOMP_PrisonerStash, bHasXRayProofBag);
	DOREPLIFETIME(UCOMP_PrisonerStash, bHasOxygenTank);
	DOREPLIFETIME(UCOMP_PrisonerStash, MaxOxygen);
	DOREPLIFETIME(UCOMP_PrisonerStash, bIsInSolitaryCell);
	DOREPLIFETIME(UCOMP_PrisonerStash, CurrentOxygen);
	DOREPLIFETIME(UCOMP_PrisonerStash, bIsUnderwater);
	DOREPLIFETIME(UCOMP_PrisonerStash, VoicePitchSemitones);
	DOREPLIFETIME(UCOMP_PrisonerStash, VoiceEffectTimeRemaining);
	DOREPLIFETIME(UCOMP_PrisonerStash, BodyPace);
	DOREPLIFETIME(UCOMP_PrisonerStash, bIsInsideCave);
}

int32 UCOMP_PrisonerStash::FindFirstFreeSlotIndex(const TArray<FInventoryItemData>& Items, int32 MaxSlots)
{
	TSet<int32> Used;
	for (const FInventoryItemData& It : Items)
	{
		if (It.SlotIndex >= 0 && It.SlotIndex < MaxSlots)
		{
			Used.Add(It.SlotIndex);
		}
	}
	for (int32 i = 0; i < MaxSlots; ++i)
	{
		if (!Used.Contains(i))
		{
			return i;
		}
	}
	return -1;
}

bool UCOMP_PrisonerStash::HasRoomFor(const FInventoryItemData& Item) const
{
	const bool bLegal = Item.Category == EItemCategory::LegalQuota;
	const TArray<FInventoryItemData>& Items = bLegal ? LegalBasket : SecretStash;
	return Items.Num() < (bLegal ? MaxLegalSlots : MaxContrabandSlots)
		|| Items.ContainsByPredicate([&Item](const FInventoryItemData& It) { return It.ItemId == Item.ItemId; });
}

void UCOMP_PrisonerStash::EnsureValidSlotIndices(TArray<FInventoryItemData>& Items, int32 MaxSlots)
{
	TSet<int32> Used;
	for (FInventoryItemData& It : Items)
	{
		if (It.SlotIndex >= 0 && It.SlotIndex < MaxSlots && !Used.Contains(It.SlotIndex))
		{
			Used.Add(It.SlotIndex);
		}
		else
		{
			It.SlotIndex = -1;
		}
	}
	for (FInventoryItemData& It : Items)
	{
		if (It.SlotIndex < 0)
		{
			for (int32 i = 0; i < MaxSlots; ++i)
			{
				if (!Used.Contains(i))
				{
					It.SlotIndex = i;
					Used.Add(i);
					break;
				}
			}
		}
	}
}

const FInventoryItemData* UCOMP_PrisonerStash::FindItemAtSlot(bool bIsContraband, int32 SlotIndex) const
{
	const TArray<FInventoryItemData>& Items = bIsContraband ? SecretStash : LegalBasket;
	const int32 MaxSlots = bIsContraband ? MaxContrabandSlots : MaxLegalSlots;
	if (SlotIndex < 0 || SlotIndex >= MaxSlots)
	{
		return nullptr;
	}

	// First match explicit SlotIndex
	for (const FInventoryItemData& It : Items)
	{
		if (It.SlotIndex == SlotIndex)
		{
			return &It;
		}
	}

	// Fallback for any legacy item with SlotIndex == -1
	int32 FallbackSlot = 0;
	TSet<int32> ExplicitUsed;
	for (const FInventoryItemData& It : Items)
	{
		if (It.SlotIndex >= 0 && It.SlotIndex < MaxSlots)
		{
			ExplicitUsed.Add(It.SlotIndex);
		}
	}
	for (const FInventoryItemData& It : Items)
	{
		if (It.SlotIndex < 0)
		{
			while (ExplicitUsed.Contains(FallbackSlot))
			{
				++FallbackSlot;
			}
			if (FallbackSlot == SlotIndex)
			{
				return &It;
			}
			++FallbackSlot;
		}
	}
	return nullptr;
}

void UCOMP_PrisonerStash::AddLegalItem(const FInventoryItemData& NewItem)
{
	if (!GetOwner() || !GetOwner()->HasAuthority())
	{
		return;
	}

	EnsureValidSlotIndices(LegalBasket, MaxLegalSlots);

	const bool bAllowStacking = (NewItem.HiddenContrabandId == NAME_None);
	if (bAllowStacking)
	{
		for (FInventoryItemData& Existing : LegalBasket)
		{
			if (Existing.ItemId == NewItem.ItemId && Existing.HiddenContrabandId == NAME_None)
			{
				Existing.Quantity += FMath::Max(1, NewItem.Quantity);
				return;
			}
		}
	}

	FInventoryItemData Copy = NewItem;
	Copy.Quantity = FMath::Max(1, Copy.Quantity);
	Copy.SlotIndex = FindFirstFreeSlotIndex(LegalBasket, MaxLegalSlots);
	if (Copy.SlotIndex >= 0)
	{
		LegalBasket.Add(Copy);
	}
	else
	{
		DropOverflow(Copy, false);
	}
}

void UCOMP_PrisonerStash::TellOwner(const FString& Message, ENotifySeverity Severity) const
{
	const APawn* OwnerPawn = Cast<APawn>(GetOwner());
	if (APC_PrisonerController* PC = OwnerPawn ? Cast<APC_PrisonerController>(OwnerPawn->GetController()) : nullptr)
	{
		PC->Client_ShowStatusMessage(FText::FromString(Message), Severity);
	}
}

void UCOMP_PrisonerStash::DropOverflow(const FInventoryItemData& Item, bool bContraband)
{
	AActor* OwnerActor = GetOwner();
	UWorld* World = GetWorld();
	if (!OwnerActor || !World)
	{
		return;
	}

	FActorSpawnParameters SpawnParams;
	SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
	const FVector SpawnLoc = OwnerActor->GetActorLocation() + OwnerActor->GetActorForwardVector() * 70.f;
	if (AItemPickupActor* Pickup = World->SpawnActor<AItemPickupActor>(AItemPickupActor::StaticClass(), SpawnLoc, FRotator::ZeroRotator, SpawnParams))
	{
		Pickup->InitDroppedItem(Item, bContraband, OwnerActor->GetActorForwardVector() * 60.f);
	}

	const FString Label = Item.DisplayName.IsEmpty() ? Item.ItemId.ToString() : Item.DisplayName.ToString();
	TellOwner(FString::Printf(TEXT("%s dolu! Yere dustu: %s x%d"), bContraband ? TEXT("Gizli zula") : TEXT("Sepet"), *Label, Item.Quantity), ENotifySeverity::Warning);
}

void UCOMP_PrisonerStash::EquipOxygenTank()
{
	if (GetOwner() && GetOwner()->HasAuthority() && !bHasOxygenTank)
	{
		bHasOxygenTank = true;
		MaxOxygen *= 2.f;
		CurrentOxygen = MaxOxygen;
	}
}

bool UCOMP_PrisonerStash::HasInfiniteItems() const
{
	const ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(GetOwner());
	return Prisoner && Prisoner->HasAdminCheat(EAdminCheat::InfiniteItems);
}

bool UCOMP_PrisonerStash::TryConsumeItem(bool bContraband, FName ItemId, int32 Count)
{
	if (!GetOwner() || !GetOwner()->HasAuthority() || Count < 0)
	{
		return false;
	}
	if (Count == 0 || HasInfiniteItems())
	{
		return true;
	}
	if (CountItem(bContraband, ItemId) < Count)
	{
		return false;
	}
	return TakeItem(bContraband, ItemId, Count) >= Count;
}

int32 UCOMP_PrisonerStash::CountItem(bool bContraband, FName ItemId) const
{
	if (HasInfiniteItems())
	{
		return InfiniteItemCount;
	}
	int32 Total = 0;
	for (const FInventoryItemData& Item : bContraband ? SecretStash : LegalBasket)
	{
		if (Item.ItemId == ItemId)
		{
			Total += FMath::Max(1, Item.Quantity);
		}
	}
	return Total;
}

int32 UCOMP_PrisonerStash::TakeItem(bool bContraband, FName ItemId, int32 Count)
{
	if (!GetOwner() || !GetOwner()->HasAuthority())
	{
		return 0;
	}

	if (HasInfiniteItems())
	{
		return Count;
	}

	TArray<FInventoryItemData>& Items = bContraband ? SecretStash : LegalBasket;
	int32 Taken = 0;
	for (int32 i = Items.Num() - 1; i >= 0 && Taken < Count; --i)
	{
		if (Items[i].ItemId != ItemId)
		{
			continue;
		}
		const int32 Have = FMath::Max(1, Items[i].Quantity);
		const int32 Take = FMath::Min(Have, Count - Taken);
		Taken += Take;
		if (Take >= Have)
		{
			Items.RemoveAt(i);
		}
		else
		{
			Items[i].Quantity = Have - Take;
		}
	}
	return Taken;
}

void UCOMP_PrisonerStash::AddContrabandItem(const FInventoryItemData& NewItem)
{
	if (!GetOwner() || !GetOwner()->HasAuthority())
	{
		return;
	}

	EnsureValidSlotIndices(SecretStash, MaxContrabandSlots);

	for (FInventoryItemData& Existing : SecretStash)
	{
		if (Existing.ItemId == NewItem.ItemId)
		{
			Existing.Quantity += FMath::Max(1, NewItem.Quantity);
			return;
		}
	}

	FInventoryItemData Copy = NewItem;
	Copy.Quantity = FMath::Max(1, Copy.Quantity);
	Copy.SlotIndex = FindFirstFreeSlotIndex(SecretStash, MaxContrabandSlots);
	if (Copy.SlotIndex >= 0)
	{
		SecretStash.Add(Copy);
	}
	else
	{
		DropOverflow(Copy, true);
	}
}

void UCOMP_PrisonerStash::AddSuspicion(float Amount)
{
	const ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(GetOwner());
	if (Prisoner && Prisoner->HasAdminCheat(EAdminCheat::NoSuspicion))
	{
		return;
	}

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

void UCOMP_PrisonerStash::RestoreFromRecord(const FRYPrisonerRecord& Record)
{
	if (!GetOwner() || !GetOwner()->HasAuthority())
	{
		return;
	}
	LegalBasket = Record.LegalBasket;
	SecretStash = Record.SecretStash;
	EnsureValidSlotIndices(LegalBasket, MaxLegalSlots);
	EnsureValidSlotIndices(SecretStash, MaxContrabandSlots);
	PersonalBlackMarketCoins = FMath::Max(0, Record.Coins);
	SuspicionLevel = FMath::Clamp(Record.Suspicion, 0.f, 100.f);
	bHasXRayProofBag = Record.bHasXRayProofBag;
	if (Record.bHasOxygenTank)
	{
		EquipOxygenTank(); // doubles the air once (a fresh pawn has none)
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
		bInWaterVolume = bNewUnderwater;
	}
}

void UCOMP_PrisonerStash::TickOxygen(float DeltaTime)
{
	if (!GetOwner() || !GetOwner()->HasAuthority())
	{
		return;
	}

	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(GetOwner());
	bIsUnderwater = IsHeadBelowSea(this, GetOwner()->GetActorLocation());
	if (bIsUnderwater && !(Prisoner && Prisoner->HasAdminCheat(EAdminCheat::InfiniteOxygen)))
	{
		if (CurrentOxygen > 0.f)
		{
			CurrentOxygen = FMath::Max(0.f, CurrentOxygen - OxygenDrainRate * DeltaTime);
			if (CurrentOxygen <= 0.f)
			{
				OnOxygenDepleted.Broadcast();
				TellOwner(TEXT("OKSIJENIN BITTI! Yuzeye cik."), ENotifySeverity::Danger);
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

void UCOMP_PrisonerStash::Server_MoveOrSplitItem_Implementation(bool bIsContraband, int32 FromSlot, int32 ToSlot, int32 QuantityToMove)
{
	if (!GetOwner() || !GetOwner()->HasAuthority() || FromSlot == ToSlot)
	{
		return;
	}

	TArray<FInventoryItemData>& Items = bIsContraband ? SecretStash : LegalBasket;
	const int32 MaxSlots = bIsContraband ? MaxContrabandSlots : MaxLegalSlots;
	if (FromSlot < 0 || FromSlot >= MaxSlots || ToSlot < 0 || ToSlot >= MaxSlots)
	{
		return;
	}

	EnsureValidSlotIndices(Items, MaxSlots);

	int32 FromIdx = INDEX_NONE;
	int32 ToIdx = INDEX_NONE;
	for (int32 i = 0; i < Items.Num(); ++i)
	{
		if (Items[i].SlotIndex == FromSlot) FromIdx = i;
		if (Items[i].SlotIndex == ToSlot)   ToIdx = i;
	}

	if (FromIdx == INDEX_NONE)
	{
		return;
	}

	const int32 SourceQty = FMath::Max(1, Items[FromIdx].Quantity);
	const int32 MoveQty = (QuantityToMove <= 0) ? SourceQty : FMath::Clamp(QuantityToMove, 1, SourceQty);

	if (ToIdx == INDEX_NONE)
	{
		// Target slot is empty
		if (MoveQty >= SourceQty)
		{
			Items[FromIdx].SlotIndex = ToSlot;
		}
		else
		{
			FInventoryItemData SplitStack = Items[FromIdx];
			SplitStack.Quantity = MoveQty;
			SplitStack.SlotIndex = ToSlot;
			Items[FromIdx].Quantity = SourceQty - MoveQty;
			Items.Add(SplitStack);
		}
		return;
	}

	// Target slot is occupied
	if (Items[ToIdx].ItemId == Items[FromIdx].ItemId)
	{
		// Merge into target stack
		Items[ToIdx].Quantity += MoveQty;
		if (MoveQty >= SourceQty)
		{
			Items.RemoveAt(FromIdx);
		}
		else
		{
			Items[FromIdx].Quantity = SourceQty - MoveQty;
		}
	}
	else if (MoveQty >= SourceQty)
	{
		// Swap slots when moving full stack onto a different item
		Items[FromIdx].SlotIndex = ToSlot;
		Items[ToIdx].SlotIndex = FromSlot;
	}
}

void UCOMP_PrisonerStash::Server_DropItemFromSlot_Implementation(bool bIsContraband, int32 FromSlot, int32 QuantityToDrop)
{
	if (!GetOwner() || !GetOwner()->HasAuthority() || !GetWorld())
	{
		return;
	}

	TArray<FInventoryItemData>& Items = bIsContraband ? SecretStash : LegalBasket;
	const int32 MaxSlots = bIsContraband ? MaxContrabandSlots : MaxLegalSlots;
	if (FromSlot < 0 || FromSlot >= MaxSlots)
	{
		return;
	}

	EnsureValidSlotIndices(Items, MaxSlots);

	int32 FromIdx = INDEX_NONE;
	for (int32 i = 0; i < Items.Num(); ++i)
	{
		if (Items[i].SlotIndex == FromSlot)
		{
			FromIdx = i;
			break;
		}
	}

	if (FromIdx == INDEX_NONE)
	{
		return;
	}

	const int32 SourceQty = FMath::Max(1, Items[FromIdx].Quantity);
	const int32 DropQty = (QuantityToDrop <= 0) ? SourceQty : FMath::Clamp(QuantityToDrop, 1, SourceQty);

	FInventoryItemData DroppedData = Items[FromIdx];
	DroppedData.Quantity = DropQty;
	DroppedData.SlotIndex = -1;

	if (DropQty >= SourceQty)
	{
		Items.RemoveAt(FromIdx);
	}
	else
	{
		Items[FromIdx].Quantity = SourceQty - DropQty;
	}

	AActor* OwnerActor = GetOwner();
	FVector AimDir = OwnerActor->GetActorForwardVector();
	if (APawn* OwnerPawn = Cast<APawn>(OwnerActor))
	{
		if (AController* Ctrl = OwnerPawn->GetController())
		{
			AimDir = Ctrl->GetControlRotation().Vector();
		}
	}
	const FVector SpawnLoc = OwnerActor->GetActorLocation() + AimDir * 85.f + FVector(0.f, 0.f, 45.f);
	const FVector TossVel = AimDir * 440.f + FVector(0.f, 0.f, 195.f);

	FActorSpawnParameters SpawnParams;
	SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
	if (AItemPickupActor* Pickup = GetWorld()->SpawnActor<AItemPickupActor>(AItemPickupActor::StaticClass(), SpawnLoc, FRotator::ZeroRotator, SpawnParams))
	{
		Pickup->InitDroppedItem(DroppedData, bIsContraband, TossVel);
	}

	if (APawn* OwnerPawn = Cast<APawn>(OwnerActor))
	{
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(OwnerPawn->GetController()))
		{
			const FString Label = DroppedData.DisplayName.IsEmpty() ? DroppedData.ItemId.ToString() : DroppedData.DisplayName.ToString();
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Yere birakildi: %s x%d"), *Label, DropQty)));
		}
	}
}

void UCOMP_PrisonerStash::Server_GutFishFromSlot_Implementation(int32 FromSlot)
{
	if (!GetOwner() || !GetOwner()->HasAuthority())
	{
		return;
	}

	if (FromSlot < 0 || FromSlot >= MaxLegalSlots)
	{
		return;
	}

	EnsureValidSlotIndices(LegalBasket, MaxLegalSlots);

	int32 FoundIdx = INDEX_NONE;
	for (int32 i = 0; i < LegalBasket.Num(); ++i)
	{
		if (LegalBasket[i].SlotIndex == FromSlot)
		{
			FoundIdx = i;
			break;
		}
	}

	if (FoundIdx == INDEX_NONE)
	{
		return;
	}

	const FString IdLower = LegalBasket[FoundIdx].ItemId.ToString().ToLower();
	const FString NameLower = LegalBasket[FoundIdx].DisplayName.ToString().ToLower();
	const bool bIsWholeFish = (IdLower == TEXT("fish") || NameLower.Contains(TEXT("uskumru")) || NameLower.Contains(TEXT("mercan"))) && !IdLower.Contains(TEXT("fishmeat"));
	if (!bIsWholeFish)
	{
		return;
	}

	const int32 CurrentQty = FMath::Max(1, LegalBasket[FoundIdx].Quantity);
	if (CurrentQty <= 1)
	{
		LegalBasket.RemoveAt(FoundIdx);
	}
	else
	{
		LegalBasket[FoundIdx].Quantity = CurrentQty - 1;
	}

	FInventoryItemData TallowItem;
	TallowItem.ItemId = FName(TEXT("Tallow"));
	TallowItem.DisplayName = FText::FromString(TEXT("Ic Yagi"));
	TallowItem.Category = EItemCategory::LegalQuota;
	TallowItem.BaseValue = 18;
	TallowItem.QuotaValue = 0;
	TallowItem.Quantity = 1;
	AddLegalItem(TallowItem);

	FInventoryItemData MeatItem;
	MeatItem.ItemId = FName(TEXT("FishMeat"));
	MeatItem.DisplayName = FText::FromString(TEXT("Balik Eti"));
	MeatItem.Category = EItemCategory::LegalQuota;
	MeatItem.BaseValue = 30;
	MeatItem.QuotaValue = 1;
	MeatItem.Quantity = 1;
	AddLegalItem(MeatItem);

	// Now and then there is a pearl inside
	const bool bFoundPearl = FMath::FRand() < 0.10f;
	if (bFoundPearl)
	{
		FInventoryItemData Pearl;
		Pearl.ItemId = FName(TEXT("RarePearl"));
		Pearl.DisplayName = FText::FromString(TEXT("Nadir Inci"));
		Pearl.Category = EItemCategory::Contraband;
		Pearl.BaseValue = 120;
		Pearl.QuotaValue = 2;
		AddContrabandItem(Pearl);
	}

	if (APawn* OwnerPawn = Cast<APawn>(GetOwner()))
	{
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(OwnerPawn->GetController()))
		{
			PC->Client_ShowStatusMessage(FText::FromString(bFoundPearl
				? TEXT("Baligin icinden NADIR INCI cikti! Gizli zulaya eklendi.")
				: TEXT("Baligin ici cikarildi: +1 Ic Yagi, +1 Balik Eti")), ENotifySeverity::Success);
		}
	}
}

void UCOMP_PrisonerStash::Server_HideContrabandInFish_Implementation(int32 FishSlot)
{
	if (!GetOwner() || !GetOwner()->HasAuthority())
	{
		return;
	}
	if (FishSlot < 0 || FishSlot >= MaxLegalSlots || SecretStash.Num() == 0)
	{
		return;
	}

	EnsureValidSlotIndices(LegalBasket, MaxLegalSlots);
	EnsureValidSlotIndices(SecretStash, MaxContrabandSlots);

	int32 FishIdx = INDEX_NONE;
	for (int32 i = 0; i < LegalBasket.Num(); ++i)
	{
		if (LegalBasket[i].SlotIndex == FishSlot)
		{
			FishIdx = i;
			break;
		}
	}
	if (FishIdx == INDEX_NONE)
	{
		return;
	}

	const FString IdLow = LegalBasket[FishIdx].ItemId.ToString().ToLower();
	const FString NameLow = LegalBasket[FishIdx].DisplayName.ToString().ToLower();
	const bool bIsWholeFish = (IdLow == TEXT("fish") || NameLow.Contains(TEXT("uskumru")) || NameLow.Contains(TEXT("mercan")))
		&& !IdLow.Contains(TEXT("fishmeat")) && LegalBasket[FishIdx].HiddenContrabandId == NAME_None;
	if (!bIsWholeFish)
	{
		return;
	}

	// Consume 1 contraband item from SecretStash[0]
	FInventoryItemData HiddenItem = SecretStash[0];
	if (SecretStash[0].Quantity > 1)
	{
		SecretStash[0].Quantity -= 1;
	}
	else
	{
		SecretStash.RemoveAt(0);
	}

	// Consume 1 fish
	if (LegalBasket[FishIdx].Quantity > 1)
	{
		LegalBasket[FishIdx].Quantity -= 1;
	}
	else
	{
		LegalBasket.RemoveAt(FishIdx);
	}

	const FString HiddenLabel = HiddenItem.DisplayName.IsEmpty() ? HiddenItem.ItemId.ToString() : HiddenItem.DisplayName.ToString();

	FInventoryItemData Stuffed;
	Stuffed.ItemId = FName(TEXT("StuffedFish"));
	Stuffed.DisplayName = FText::FromString(FString::Printf(TEXT("Dolu Balik [%s]"), *HiddenLabel));
	Stuffed.Category = EItemCategory::LegalQuota;
	Stuffed.BaseValue = 25;
	Stuffed.QuotaValue = 0;
	Stuffed.Quantity = 1;
	Stuffed.HiddenContrabandId = HiddenItem.ItemId;
	Stuffed.HiddenContrabandName = HiddenItem.DisplayName;
	Stuffed.HiddenContrabandValue = HiddenItem.BaseValue;
	AddLegalItem(Stuffed);

	if (APawn* OwnerPawn = Cast<APawn>(GetOwner()))
	{
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(OwnerPawn->GetController()))
		{
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(
				TEXT("%s baligin icine gizlendi! Artik X-Ray'den temiz gecebilirsin."), *HiddenLabel)), ENotifySeverity::Success);
		}
	}
}

void UCOMP_PrisonerStash::Server_ExtractContrabandFromFish_Implementation(int32 FishSlot)
{
	if (!GetOwner() || !GetOwner()->HasAuthority())
	{
		return;
	}
	if (FishSlot < 0 || FishSlot >= MaxLegalSlots)
	{
		return;
	}

	EnsureValidSlotIndices(LegalBasket, MaxLegalSlots);

	int32 FishIdx = INDEX_NONE;
	for (int32 i = 0; i < LegalBasket.Num(); ++i)
	{
		if (LegalBasket[i].SlotIndex == FishSlot)
		{
			FishIdx = i;
			break;
		}
	}
	if (FishIdx == INDEX_NONE || LegalBasket[FishIdx].HiddenContrabandId == NAME_None)
	{
		return;
	}

	FInventoryItemData Restored;
	Restored.ItemId = LegalBasket[FishIdx].HiddenContrabandId;
	Restored.DisplayName = LegalBasket[FishIdx].HiddenContrabandName;
	Restored.Category = EItemCategory::Contraband;
	Restored.BaseValue = FMath::Max(50, LegalBasket[FishIdx].HiddenContrabandValue);
	Restored.QuotaValue = 1;
	Restored.Quantity = 1;

	if (LegalBasket[FishIdx].Quantity > 1)
	{
		LegalBasket[FishIdx].Quantity -= 1;
	}
	else
	{
		LegalBasket.RemoveAt(FishIdx);
	}

	AddContrabandItem(Restored);

	if (APawn* OwnerPawn = Cast<APawn>(GetOwner()))
	{
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(OwnerPawn->GetController()))
		{
			const FString Label = Restored.DisplayName.IsEmpty() ? Restored.ItemId.ToString() : Restored.DisplayName.ToString();
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(
				TEXT("Baliktan cikarildi: %s (Gizli Zulaya eklendi)"), *Label)), ENotifySeverity::Success);
		}
	}
}

void UCOMP_PrisonerStash::ApplyVoicePitchEffect(float Semitones, float DurationSeconds)
{
	if (!GetOwner() || !GetOwner()->HasAuthority())
	{
		return;
	}

	const bool bSamePolarity = (VoicePitchSemitones * Semitones) > 0.f;
	VoicePitchSemitones = FMath::Clamp(Semitones, -12.f, 12.f);
	if (bSamePolarity)
	{
		VoiceEffectTimeRemaining = FMath::Max(VoiceEffectTimeRemaining, DurationSeconds);
	}
	else
	{
		VoiceEffectTimeRemaining = FMath::Max(1.f, DurationSeconds);
	}
	OnVoicePitchChanged.Broadcast(VoicePitchSemitones, VoiceEffectTimeRemaining);
}

void UCOMP_PrisonerStash::ApplyGasEffect(float Semitones, float Pace, float DurationSeconds)
{
	if (!GetOwner() || !GetOwner()->HasAuthority())
	{
		return;
	}
	ApplyVoicePitchEffect(Semitones, DurationSeconds);
	BodyPace = FMath::Clamp(Pace, 0.4f, 2.f);
	PaceTimeRemaining = FMath::Max(1.f, DurationSeconds);
}

void UCOMP_PrisonerStash::SetInsideCave(bool bNewInsideCave)
{
	if (GetOwner() && GetOwner()->HasAuthority())
	{
		bIsInsideCave = bNewInsideCave;
	}
}

float UCOMP_PrisonerStash::GetVoicePitchMultiplier() const
{
	return FMath::Pow(2.f, VoicePitchSemitones / 12.f);
}

void UCOMP_PrisonerStash::OnRep_VoicePitchState()
{
	OnVoicePitchChanged.Broadcast(VoicePitchSemitones, VoiceEffectTimeRemaining);
}
