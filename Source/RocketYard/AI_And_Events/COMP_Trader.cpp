#include "AI_And_Events/COMP_Trader.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYMatchStats.h"
#include "Core/RYTrade.h"
#include "Engine/World.h"
#include "GameFramework/PlayerState.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_Avatar.h"
#include "Player/COMP_PrisonerStash.h"

UCOMP_Trader::UCOMP_Trader()
{
	SetIsReplicatedByDefault(true);
}

void UCOMP_Trader::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(UCOMP_Trader, Moods);
	DOREPLIFETIME(UCOMP_Trader, Grudges);
}

void UCOMP_Trader::SetOpen(bool bNowOpen)
{
	if (bNowOpen && !bOpen && GetOwner()->HasAuthority())
	{
		Moods.Reset();
		Grudges.Reset();
	}
	bOpen = bNowOpen;
}

float UCOMP_Trader::GetPatience(const APlayerState* Who) const
{
	const int32 Id = Who ? Who->GetPlayerId() : INDEX_NONE;
	const FRYTraderMood* Mood = Moods.FindByPredicate([Id](const FRYTraderMood& M) { return M.PlayerId == Id; });
	return Mood ? Mood->Patience : 1.f;
}

int32 UCOMP_Trader::GetPrice(const FInventoryItemData& Item) const
{
	const int32 Price = FRYTrade::GetPriceToday(GetWorld(), BuyerId, Item);
	const int32 Strikes = GetStrikes(Item.ItemId);
	return Strikes > 0 && Price > 0 ? FMath::Max(1, FMath::RoundToInt(Price * FRYTrade::GetPriceLeft(Strikes))) : Price;
}

float UCOMP_Trader::GetChance(const APlayerState* Who, const FInventoryItemData& Item, int32 Asked) const
{
	return RefusesGood(Item.ItemId) ? 0.f : FRYTrade::GetChance(Asked, GetPrice(Item), GetPatience(Who), FRYTrade::GetMostOver(BuyerId, Item.ItemId));
}

int32 UCOMP_Trader::GetMostAsked(const FInventoryItemData& Item) const
{
	const int32 Price = GetPrice(Item);
	return FMath::Max(Price, FMath::FloorToInt(Price * (1.f + FRYTrade::GetMostOver(BuyerId, Item.ItemId))));
}

int32 UCOMP_Trader::GetStrikes(FName ItemId) const
{
	const FRYTraderGrudge* Grudge = Grudges.FindByPredicate([ItemId](const FRYTraderGrudge& G) { return G.ItemId == ItemId; });
	return Grudge ? Grudge->Strikes : 0;
}

bool UCOMP_Trader::RefusesGood(FName ItemId) const
{
	return Grudges.ContainsByPredicate([ItemId](const FRYTraderGrudge& G) { return G.ItemId == ItemId && G.bRefused; });
}

ERYSaleAnswer UCOMP_Trader::TakeOffence(FName ItemId)
{
	FRYTraderGrudge* Grudge = Grudges.FindByPredicate([ItemId](const FRYTraderGrudge& G) { return G.ItemId == ItemId; });
	if (!Grudge)
	{
		Grudge = &Grudges.AddDefaulted_GetRef();
		Grudge->ItemId = ItemId;
	}
	++Grudge->Strikes;
	const FRYHaggleRow& Haggle = FRYTrade::GetHaggle();
	Grudge->bRefused = Grudge->Strikes > Haggle.AbsurdCuts.Num() || (Grudge->Strikes > 1 && FMath::FRand() < Haggle.AbsurdRefuse);
	return Grudge->bRefused ? ERYSaleAnswer::NotThis : ERYSaleAnswer::Offended;
}

TArray<FInventoryItemData> UCOMP_Trader::GetGoodsOf(const UCOMP_PrisonerStash* Stash)
{
	TArray<FInventoryItemData> Goods;
	if (!Stash)
	{
		return Goods;
	}
	for (const FInventoryItemData& Item : Stash->SecretStash)
	{
		if (FRYTrade::CanSell(Item) && !Goods.ContainsByPredicate([&Item](const FInventoryItemData& G) { return G.ItemId == Item.ItemId; }))
		{
			FInventoryItemData& Sum = Goods.Add_GetRef(Item);
			Sum.Quantity = Stash->CountItem(true, Item.ItemId);
			Sum.Cracks = 0; // G-156: of all his stacks of it, as the quantity
			for (const FInventoryItemData& Stack : Stash->SecretStash)
			{
				Sum.Cracks += Stack.ItemId == Item.ItemId ? Stack.Cracks : 0;
			}
		}
	}
	if (Stash->HasInfiniteItems())
	{
		for (const FName& Id : FRYTrade::GetSellableIds())
		{
			if (!Goods.ContainsByPredicate([&Id](const FInventoryItemData& G) { return G.ItemId == Id; }))
			{
				FInventoryItemData& Lent = Goods.AddDefaulted_GetRef();
				Lent.ItemId = Id;
				Lent.Category = EItemCategory::Contraband;
				Lent.Quantity = UCOMP_PrisonerStash::InfiniteItemCount;
			}
		}
	}
	return Goods;
}

ERYSaleAnswer UCOMP_Trader::Offer(APC_PrisonerController* Seller, FName ItemId, int32 Quantity, int32 Asked, bool bToVault, int32& OutPaid)
{
	OutPaid = 0;
	const ACH_Prisoner* Prisoner = Seller ? Cast<ACH_Prisoner>(Seller->GetPawn()) : nullptr;
	UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr;
	if (!GetOwner()->HasAuthority() || !bOpen || !Stash || !Seller->PlayerState || Quantity <= 0 || Asked <= 0)
	{
		return ERYSaleAnswer::NoDeal;
	}
	const TArray<FInventoryItemData> Goods = GetGoodsOf(Stash);
	const FInventoryItemData* Item = Goods.FindByPredicate([ItemId](const FInventoryItemData& G) { return G.ItemId == ItemId; });
	if (!Item || Quantity > Item->Quantity)
	{
		return ERYSaleAnswer::NoDeal;
	}

	const int32 Id = Seller->PlayerState->GetPlayerId();
	FRYTraderMood* Mood = Moods.FindByPredicate([Id](const FRYTraderMood& M) { return M.PlayerId == Id; });
	if (Mood && Mood->Patience <= 0.f)
	{
		return ERYSaleAnswer::FedUp;
	}
	if (RefusesGood(ItemId))
	{
		return ERYSaleAnswer::NotThis;
	}

	const int32 Price = GetPrice(*Item);
	const float Chance = FRYTrade::GetChance(Asked, Price, Mood ? Mood->Patience : 1.f, FRYTrade::GetMostOver(BuyerId, ItemId));
	if (Chance < 1.f && FMath::FRand() >= Chance) // FRand can give 1 itself: a sure "yes" is not rolled
	{
		if (!Mood)
		{
			Mood = &Moods.AddDefaulted_GetRef();
			Mood->PlayerId = Id;
		}
		Mood->Patience = FMath::Max(0.f, Mood->Patience - FRYTrade::GetPatienceLoss(Asked, Price, Chance));
		const ERYSaleAnswer No = FRYTrade::IsAbsurd(Chance) ? TakeOffence(ItemId) : ERYSaleAnswer::TooDear;
		GetOwner()->ForceNetUpdate();
		return Mood->Patience <= 0.f ? ERYSaleAnswer::FedUp : No;
	}

	// With a yes the price is below the end of the haggling (FRYTrade::GetMostOver), so this fits an int
	OutPaid = Asked * Stash->TakeItem(true, ItemId, Quantity);
	RYStats::AddSale(Seller, ItemId, OutPaid / Asked, OutPaid); // G-173
	if (!bToVault)
	{
		Stash->AddPersonalCoins(OutPaid);
	}
	else if (AGM_PrisonIsland* GM = GetWorld()->GetAuthGameMode<AGM_PrisonIsland>())
	{
		GM->ContributeToSharedVault(OutPaid);
	}
	return ERYSaleAnswer::Sold;
}

void UCOMP_Trader::Multicast_React_Implementation(ERYSaleAnswer Answer)
{
	TArray<UCOMP_Avatar*> Dressed;
	GetOwner()->GetComponents(Dressed);
	for (UCOMP_Avatar* Him : Dressed)
	{
		switch (Answer)
		{
		case ERYSaleAnswer::Sold:    Him->Show(ERYAvatarMood::Laugh, 1.8f, .75f); break;
		case ERYSaleAnswer::TooDear: Him->Show(ERYAvatarMood::Angry, 1.8f, .7f); break;
		case ERYSaleAnswer::FedUp:   Him->Show(ERYAvatarMood::Angry, 6.f); break;
		default: break;
		}
	}
}
