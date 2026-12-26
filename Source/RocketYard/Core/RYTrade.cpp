#include "Core/RYTrade.h"
#include "Core/GS_IslandState.h"
#include "Engine/World.h"

const FName FRYTrade::BlackMarket(TEXT("BlackMarket"));

namespace
{
	const UDataTable* LoadTable(TWeakObjectPtr<UDataTable>& Kept, const TCHAR* Path)
	{
		if (!Kept.IsValid())
		{
			Kept = LoadObject<UDataTable>(nullptr, Path);
			if (Kept.IsValid())
			{
				Kept->AddToRoot(); // read at every price: it stays loaded
			}
		}
		return Kept.Get();
	}

	const UDataTable* GoodsTable()
	{
		static TWeakObjectPtr<UDataTable> Table;
		return LoadTable(Table, TEXT("/Game/Data/DT_TradeGoods.DT_TradeGoods"));
	}
}

const FRYTradeGoodsRow* FRYTrade::FindGoods(FName ItemId)
{
	const UDataTable* Table = GoodsTable();
	return Table && !ItemId.IsNone() ? Table->FindRow<FRYTradeGoodsRow>(ItemId, TEXT("FRYTrade"), false) : nullptr;
}

const FRYHaggleRow& FRYTrade::GetHaggle()
{
	static TWeakObjectPtr<UDataTable> Kept;
	static const FRYHaggleRow Plain;
	const UDataTable* Table = LoadTable(Kept, TEXT("/Game/Data/DT_Haggle.DT_Haggle"));
	const FRYHaggleRow* Row = Table ? Table->FindRow<FRYHaggleRow>(TEXT("Default"), TEXT("FRYTrade"), false) : nullptr;
	return Row ? *Row : Plain;
}

TArray<FName> FRYTrade::GetSellableIds()
{
	TArray<FName> Ids;
	if (const UDataTable* Table = GoodsTable())
	{
		for (const TPair<FName, uint8*>& Row : Table->GetRowMap())
		{
			if (reinterpret_cast<const FRYTradeGoodsRow*>(Row.Value)->Value > 0)
			{
				Ids.Add(Row.Key);
			}
		}
	}
	return Ids;
}

bool FRYTrade::CanSell(const FInventoryItemData& Item)
{
	return Item.Category == EItemCategory::Contraband && GetPrice(BlackMarket, Item) > 0;
}

FText FRYTrade::GetName(const FInventoryItemData& Item)
{
	const FRYTradeGoodsRow* Row = FindGoods(Item.ItemId);
	return Row && !Row->DisplayName.IsEmpty() ? Row->DisplayName : !Item.DisplayName.IsEmpty() ? Item.DisplayName : FText::FromName(Item.ItemId);
}

FText FRYTrade::GetBuyerName(FName Buyer)
{
	static TWeakObjectPtr<UDataTable> Kept;
	const UDataTable* Boats = Buyer == BlackMarket ? nullptr : LoadTable(Kept, TEXT("/Game/Data/DT_NightBoats.DT_NightBoats"));
	const FNightBoatRow* Row = Boats ? Boats->FindRow<FNightBoatRow>(Buyer, TEXT("FRYTrade"), false) : nullptr;
	return Row ? Row->BoatDisplayName : FText::FromString(TEXT("Kara Borsa"));
}

int32 FRYTrade::GetPrice(FName Buyer, const FInventoryItemData& Item)
{
	const FRYTradeGoodsRow* Row = FindGoods(Item.ItemId);
	if (!Row)
	{
		return Item.BaseValue;
	}
	const int32* More = Row->BuyerPrices.Find(Buyer);
	// G-156: every crack takes a quarter off, a stack is worth its average
	const float Wear = FMath::Clamp(static_cast<float>(Item.Cracks) / FMath::Max(1, Item.Quantity), 0.f, 3.f);
	return FMath::RoundToInt((More ? *More : Row->Value) * (1.f - 0.25f * Wear));
}

int32 FRYTrade::GetPriceToday(const UWorld* World, FName Buyer, const FInventoryItemData& Item)
{
	const int32 Price = GetPrice(Buyer, Item);
	const AGS_IslandState* Island = World ? World->GetGameState<AGS_IslandState>() : nullptr;
	const float Pay = Island ? FMath::Clamp(Island->NightBoatPayMultiplier, 0.f, 1.f) : 1.f;
	return Pay < 1.f && Price > 0 ? FMath::Max(1, FMath::RoundToInt(Price * Pay)) : Price;
}

float FRYTrade::GetMostOver(FName Buyer, FName ItemId)
{
	const FRYHaggleRow& Haggle = GetHaggle();
	const FRYTradeGoodsRow* Row = FindGoods(ItemId);
	const int32* More = Row ? Row->BuyerPrices.Find(Buyer) : nullptr;
	const float Pays = More && Row->Value > 0 ? static_cast<float>(*More) / Row->Value : 1.f;
	return FMath::Max(0.f, FMath::Min(Haggle.MostOver, Haggle.MostTimesValue / FMath::Max(0.01f, Pays) - 1.f));
}

float FRYTrade::GetChance(int32 Asked, int32 Price, float Patience, float MostOver)
{
	if (Price <= 0 || Patience <= 0.f)
	{
		return 0.f;
	}
	const FRYHaggleRow& Haggle = GetHaggle();
	const float Over = static_cast<float>(Asked) / Price - 1.f;
	if (Over <= 0.f)
	{
		return 1.f;
	}
	const float Left = 1.f - Over / FMath::Max(0.001f, MostOver);
	return Left <= 0.f ? 0.f : FMath::Pow(Left, Haggle.Fall) * (1.f - Haggle.MoodShare * (1.f - FMath::Min(1.f, Patience)));
}

float FRYTrade::GetRefusalCost(int32 Asked, int32 Price)
{
	const FRYHaggleRow& Haggle = GetHaggle();
	return Haggle.RefusalCost + Haggle.RefusalCostOver * FMath::Max(0.f, static_cast<float>(Asked) / FMath::Max(1, Price) - 1.f);
}

bool FRYTrade::IsAbsurd(float Chance)
{
	return Chance < GetHaggle().AbsurdBelow;
}

float FRYTrade::GetPatienceLoss(int32 Asked, int32 Price, float Chance)
{
	return GetRefusalCost(Asked, Price) + (IsAbsurd(Chance) ? GetHaggle().AbsurdPatience : 0.f);
}

float FRYTrade::GetPriceLeft(int32 Strikes)
{
	const TArray<float>& Cuts = GetHaggle().AbsurdCuts;
	float Left = 1.f;
	for (int32 i = 0; i < FMath::Min(Strikes, Cuts.Num()); ++i)
	{
		Left *= 1.f - FMath::Clamp(Cuts[i], 0.f, 1.f);
	}
	return Left;
}
