#include "Player/COMP_PrisonerStash.h"
#include "Player/CashPickupActor.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerTools.h"
#include "Player/ItemPickupActor.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RY_PersistTypes.h"
#include "GameFramework/Pawn.h"
#include "Net/UnrealNetwork.h"
#include "Environment/SeaWaterVolume.h"
#include "WorkStations/CaveOddity.h"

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
	DOREPLIFETIME_CONDITION(UCOMP_PrisonerStash, SecretStash, COND_OwnerOnly);
	DOREPLIFETIME_CONDITION(UCOMP_PrisonerStash, PersonalBlackMarketCoins, COND_OwnerOnly);
	DOREPLIFETIME_CONDITION(UCOMP_PrisonerStash, bHasXRayProofBag, COND_OwnerOnly);
	DOREPLIFETIME(UCOMP_PrisonerStash, bHasOxygenTank);
	DOREPLIFETIME(UCOMP_PrisonerStash, bHasSoilVacuum);
	DOREPLIFETIME(UCOMP_PrisonerStash, bHasChainSaw);
	DOREPLIFETIME(UCOMP_PrisonerStash, bHasFishingNet);
	DOREPLIFETIME(UCOMP_PrisonerStash, bHasFeltSoles);
	DOREPLIFETIME(UCOMP_PrisonerStash, bHasPass);
	DOREPLIFETIME(UCOMP_PrisonerStash, MaxOxygen);
	DOREPLIFETIME(UCOMP_PrisonerStash, bIsInSolitaryCell);
	DOREPLIFETIME(UCOMP_PrisonerStash, CurrentOxygen);
	DOREPLIFETIME(UCOMP_PrisonerStash, bIsUnderwater);
	DOREPLIFETIME(UCOMP_PrisonerStash, VoicePitchSemitones);
	DOREPLIFETIME(UCOMP_PrisonerStash, VoiceEffectTimeRemaining);
	DOREPLIFETIME(UCOMP_PrisonerStash, BodyPace);
	DOREPLIFETIME(UCOMP_PrisonerStash, bIsInsideCave);
}

bool UCOMP_PrisonerStash::HasRoomFor(const FInventoryItemData& Item) const
{
	if (ACaveOddity::IsGoods(Item))
	{
		return true; // G-89: into the hands or before his feet
	}
	return RoomFor(Item.ItemId) >= FMath::Max(1, Item.Quantity);
}

int32 UCOMP_PrisonerStash::GetBagDepth() const
{
	const ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(GetOwner());
	return UCOMP_PrisonerTools::GetBagDepth(Prisoner ? Prisoner->GetToolLevel(UCOMP_PrisonerTools::Bag) : 1);
}

int32 UCOMP_PrisonerStash::RoomFor(FName ItemId) const
{
	const int32 Depth = GetBagDepth();
	int32 Room = FMath::Max(0, MaxContrabandSlots - SecretStash.Num()) * Depth;
	for (const FInventoryItemData& It : SecretStash)
	{
		Room += It.ItemId == ItemId ? FMath::Max(0, Depth - FMath::Max(1, It.Quantity)) : 0;
	}
	return Room;
}

void UCOMP_PrisonerStash::EnsureValidSlots()
{
	const int32 MaxSlots = GetBagSlots();
	TSet<int32> Used;
	for (FInventoryItemData& It : SecretStash)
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
	for (FInventoryItemData& It : SecretStash)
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

const FInventoryItemData* UCOMP_PrisonerStash::FindItemAtSlot(int32 SlotIndex) const
{
	const TArray<FInventoryItemData>& Items = SecretStash;
	const int32 MaxSlots = GetBagSlots();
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

	// An item without a slot, or whose slot is gone since the bag got smaller: the same free slot EnsureValidSlots will give it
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
		if (It.SlotIndex < 0 || It.SlotIndex >= MaxSlots)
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

	if (ACaveOddity::IsGoods(NewItem))
	{
		ACaveOddity::GiveGoods(Cast<ACH_Prisoner>(GetOwner()), NewItem); // G-89: every one is a piece to carry
	}
	else
	{
		PutInBag(NewItem, false);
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

void UCOMP_PrisonerStash::DropOverflow(const FInventoryItemData& Item)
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
		Pickup->InitDroppedItem(Item, true, OwnerActor->GetActorForwardVector() * 60.f);
	}

	const FString Label = Item.DisplayName.IsEmpty() ? Item.ItemId.ToString() : Item.DisplayName.ToString();
	TellOwner(FString::Printf(TEXT("Çantan dolu! Yere düştü: %s x%d"), *Label, Item.Quantity), ENotifySeverity::Warning);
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
	if (!bContraband)
	{
		return ACaveOddity::CountGoods(Cast<ACH_Prisoner>(GetOwner()), ItemId, GoodsReach);
	}
	int32 Total = 0;
	for (const FInventoryItemData& Item : SecretStash)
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

	if (!bContraband)
	{
		return ACaveOddity::TakeGoodsFrom(Cast<ACH_Prisoner>(GetOwner()), ItemId, Count, GoodsReach);
	}

	TArray<FInventoryItemData>& Items = SecretStash;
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
			Items[i].Cracks -= FMath::RoundToInt(static_cast<float>(Items[i].Cracks) * Take / Have);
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

	if (ACaveOddity::IsGoods(NewItem))
	{
		AddLegalItem(NewItem);
	}
	else
	{
		PutInBag(NewItem, false);
	}
}

void UCOMP_PrisonerStash::PutInBag(const FInventoryItemData& Item, bool bEvenWhenFull)
{
	FInventoryItemData Rest = Item;
	Rest.Quantity = FMath::Max(1, Rest.Quantity);
	Rest.SlotIndex = -1;
	// G-238: so many of the rest as a place takes, with their share of the cracks
	auto Split = [&Rest](int32 Count)
	{
		FInventoryItemData Part = Rest;
		Part.Quantity = FMath::Min(Count, Rest.Quantity);
		Part.Cracks = FMath::RoundToInt(static_cast<float>(Rest.Cracks) * Part.Quantity / Rest.Quantity);
		Rest.Quantity -= Part.Quantity;
		Rest.Cracks -= Part.Cracks;
		return Part;
	};
	const int32 Depth = bEvenWhenFull ? MAX_int32 : GetBagDepth();
	for (FInventoryItemData& It : SecretStash)
	{
		if (Rest.Quantity > 0 && It.ItemId == Item.ItemId && It.Quantity < Depth)
		{
			const FInventoryItemData Part = Split(Depth - FMath::Max(1, It.Quantity));
			It.Quantity = FMath::Max(1, It.Quantity) + Part.Quantity;
			It.Cracks += Part.Cracks;
		}
	}
	while (Rest.Quantity > 0 && (bEvenWhenFull || SecretStash.Num() < MaxContrabandSlots))
	{
		SecretStash.Add(Split(Depth));
	}
	EnsureValidSlots();
	if (Rest.Quantity > 0)
	{
		DropOverflow(Rest);
	}
}

void UCOMP_PrisonerStash::RestoreFromRecord(const FRYPrisonerRecord& Record)
{
	if (!GetOwner() || !GetOwner()->HasAuthority())
	{
		return;
	}
	// G-77: a save from before can hold nine kinds: they all stay until he takes them out, only nothing new fits
	SecretStash = Record.SecretStash;
	EnsureValidSlots();
	// and a basket as well: its goods lie before him now, the contraband of a stuffed fish comes out
	for (const FInventoryItemData& Item : Record.LegalBasket)
	{
		if (ACaveOddity::IsGoods(Item))
		{
			AddLegalItem(Item);
			continue;
		}
		FInventoryItemData Kept = Item;
		if (!Item.HiddenContrabandId.IsNone())
		{
			Kept = FInventoryItemData();
			Kept.ItemId = Item.HiddenContrabandId;
			Kept.DisplayName = Item.HiddenContrabandName;
			Kept.Category = EItemCategory::Contraband;
			Kept.BaseValue = FMath::Max(50, Item.HiddenContrabandValue);
			Kept.QuotaValue = 1;
			Kept.Quantity = Item.Quantity;
		}
		if (!Kept.ItemId.IsNone())
		{
			PutInBag(Kept, true);
		}
	}
	PersonalBlackMarketCoins = FMath::Max(0, Record.Coins);
	bHasXRayProofBag = Record.bHasXRayProofBag;
	bHasSoilVacuum = Record.bHasSoilVacuum;
	bHasChainSaw = Record.bHasChainSaw;
	bHasFishingNet = Record.bHasFishingNet;
	bHasFeltSoles = Record.bHasFeltSoles;
	bHasPass = Record.bHasPass;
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

int32 UCOMP_PrisonerStash::ConfiscatePieces(TFunctionRef<bool(int32)> Which)
{
	if (!GetOwner() || !GetOwner()->HasAuthority() || bHasXRayProofBag)
	{
		return 0;
	}
	int32 Piece = 0, Taken = 0;
	for (int32 i = 0; i < SecretStash.Num(); ++i)
	{
		const int32 Had = FMath::Max(1, SecretStash[i].Quantity);
		int32 Gone = 0;
		for (int32 n = 0; n < Had; ++n)
		{
			Gone += Which(Piece++) ? 1 : 0;
		}
		SecretStash[i].Quantity = Had - Gone;
		Taken += Gone;
	}
	SecretStash.RemoveAll([](const FInventoryItemData& Item) { return Item.Quantity <= 0; });
	return Taken;
}

int32 UCOMP_PrisonerStash::ClearAllInventoryForShark()
{
	if (!GetOwner() || !GetOwner()->HasAuthority())
	{
		return 0;
	}
	int32 Removed = 0;
	for (const FInventoryItemData& Item : SecretStash)
	{
		Removed += FMath::Max(1, Item.Quantity);
	}
	SecretStash.Empty();
	return Removed;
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
				TellOwner(TEXT("OKSİJENİN BİTTİ! Yüzeye çık."), ENotifySeverity::Danger);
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

void UCOMP_PrisonerStash::Server_MoveOrSplitItem_Implementation(int32 FromSlot, int32 ToSlot, int32 QuantityToMove)
{
	if (!GetOwner() || !GetOwner()->HasAuthority() || FromSlot == ToSlot)
	{
		return;
	}

	TArray<FInventoryItemData>& Items = SecretStash;
	const int32 MaxSlots = GetBagSlots();
	if (FromSlot < 0 || FromSlot >= MaxSlots || ToSlot < 0 || ToSlot >= MaxSlots)
	{
		return;
	}

	EnsureValidSlots();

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
	int32 MoveQty = (QuantityToMove <= 0) ? SourceQty : FMath::Clamp(QuantityToMove, 1, SourceQty);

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
			SplitStack.Cracks = FMath::RoundToInt(static_cast<float>(SplitStack.Cracks) * MoveQty / SourceQty); // G-156: each part takes its share
			Items[FromIdx].Cracks -= SplitStack.Cracks;
			SplitStack.SlotIndex = ToSlot;
			Items[FromIdx].Quantity = SourceQty - MoveQty;
			Items.Add(SplitStack);
		}
		return;
	}

	// Target slot is occupied
	if (Items[ToIdx].ItemId == Items[FromIdx].ItemId)
	{
		// Merge into target stack, as far as it has room (G-238)
		MoveQty = FMath::Min(MoveQty, GetBagDepth() - FMath::Max(1, Items[ToIdx].Quantity));
		if (MoveQty <= 0)
		{
			return;
		}
		const int32 MovedCracks = FMath::RoundToInt(static_cast<float>(Items[FromIdx].Cracks) * MoveQty / SourceQty);
		Items[ToIdx].Cracks += MovedCracks;
		Items[FromIdx].Cracks -= MovedCracks;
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

void UCOMP_PrisonerStash::Server_DropItemFromSlot_Implementation(int32 FromSlot, int32 QuantityToDrop)
{
	if (!GetOwner() || !GetOwner()->HasAuthority() || !GetWorld())
	{
		return;
	}

	// G-176: knocked down or searched he cannot throw it away before the guard has it
	if (const ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(GetOwner()); Prisoner && (Prisoner->IsTased() || Prisoner->IsGettingUp() || Prisoner->IsHandsUp()))
	{
		return;
	}

	TArray<FInventoryItemData>& Items = SecretStash;
	if (FromSlot < 0 || FromSlot >= GetBagSlots())
	{
		return;
	}

	EnsureValidSlots();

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
	DroppedData.Cracks = FMath::RoundToInt(static_cast<float>(DroppedData.Cracks) * DropQty / SourceQty);
	Items[FromIdx].Cracks -= DroppedData.Cracks;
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
	FVector SpawnLoc = OwnerActor->GetActorLocation() + AimDir * 85.f + FVector(0.f, 0.f, 45.f);
	{
		// G-174: not out of his hand through a wall or a fence
		FCollisionQueryParams Params(SCENE_QUERY_STAT(DropFromSlot), false, OwnerActor);
		FCollisionResponseParams Solid(ECR_Block);
		Solid.CollisionResponse.SetResponse(ECC_Pawn, ECR_Ignore);
		Solid.CollisionResponse.SetResponse(ECC_PhysicsBody, ECR_Ignore);
		const FVector Hand = OwnerActor->GetActorLocation() + FVector(0.f, 0.f, 45.f);
		FHitResult Wall;
		if (GetWorld()->SweepSingleByChannel(Wall, Hand, SpawnLoc, FQuat::Identity, ECC_PhysicsBody, FCollisionShape::MakeSphere(24.f), Params, Solid))
		{
			SpawnLoc = Wall.bStartPenetrating ? Hand : Wall.Location;
		}
	}
	const FVector TossVel = AimDir * 440.f + FVector(0.f, 0.f, 195.f);

	FActorSpawnParameters SpawnParams;
	SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
	if (AItemPickupActor* Pickup = GetWorld()->SpawnActor<AItemPickupActor>(AItemPickupActor::StaticClass(), SpawnLoc, FRotator::ZeroRotator, SpawnParams))
	{
		Pickup->InitDroppedItem(DroppedData, true, TossVel);
	}

	if (APawn* OwnerPawn = Cast<APawn>(OwnerActor))
	{
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(OwnerPawn->GetController()))
		{
			const FString Label = DroppedData.DisplayName.IsEmpty() ? DroppedData.ItemId.ToString() : DroppedData.DisplayName.ToString();
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Yere bırakıldı: %s x%d"), *Label, DropQty)));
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
