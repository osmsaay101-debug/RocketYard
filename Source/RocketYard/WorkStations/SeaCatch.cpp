#include "WorkStations/SeaCatch.h"
#include "Core/RYTrade.h"
#include "Engine/StaticMesh.h"

const FName FRYSeaCatch::FishId(TEXT("Fish"));
const FName FRYSeaCatch::SpoiledId(TEXT("SpoiledFish"));

namespace
{
	const UDataTable* LoadOnce(TWeakObjectPtr<UDataTable>& Kept, const TCHAR* Path, const UScriptStruct* RowStruct)
	{
		if (!Kept.IsValid())
		{
			UDataTable* Table = LoadObject<UDataTable>(nullptr, Path);
			if (Table && Table->GetRowStruct() == RowStruct)
			{
				Table->AddToRoot(); // its fish are held in the hand all day: they are not loaded again and again
				Kept = Table;
			}
		}
		return Kept.Get();
	}

	const UDataTable* Catches()
	{
		static TWeakObjectPtr<UDataTable> Kept;
		return LoadOnce(Kept, TEXT("/Game/Data/DT_SeaCatch.DT_SeaCatch"), FSeaCatchRow::StaticStruct());
	}

	const UDataTable* Gems()
	{
		static TWeakObjectPtr<UDataTable> Kept;
		return LoadOnce(Kept, TEXT("/Game/Data/DT_FishGems.DT_FishGems"), FFishGemRow::StaticStruct());
	}
}

FName FRYSeaCatch::RowName(ESeaCatchType Type)
{
	return FName(*StaticEnum<ESeaCatchType>()->GetNameStringByValue(static_cast<int64>(Type)));
}

const FSeaCatchRow& FRYSeaCatch::Get(ESeaCatchType Type)
{
	static const FSeaCatchRow Empty;
	const UDataTable* Table = Catches();
	const FSeaCatchRow* Row = Table && Type < ESeaCatchType::Count ? Table->FindRow<FSeaCatchRow>(RowName(Type), TEXT("SeaCatch"), false) : nullptr;
	return Row ? *Row : Empty;
}

const FSeaCatchRow* FRYSeaCatch::Of(const FInventoryItemData& Item)
{
	if (Item.ItemId != FishId && Item.ItemId != SpoiledId)
	{
		return nullptr;
	}
	const UDataTable* Table = Catches();
	const FName Name = !Item.Variant.IsNone() ? Item.Variant : RowName(Item.DisplayName.ToString().Contains(TEXT("Uskumru")) ? ESeaCatchType::Mackerel : ESeaCatchType::Snapper);
	return Table ? Table->FindRow<FSeaCatchRow>(Name, TEXT("SeaCatch"), false) : nullptr;
}

bool FRYSeaCatch::IsFish(ESeaCatchType Type)
{
	return Type == ESeaCatchType::Mackerel || Type == ESeaCatchType::Snapper || (Type >= ESeaCatchType::HorseMackerel && Type <= ESeaCatchType::Tuna);
}

bool FRYSeaCatch::IsJunk(ESeaCatchType Type)
{
	return Type == ESeaCatchType::YellowBoot || (Type >= ESeaCatchType::Soap && Type < ESeaCatchType::Count);
}

ESeaCatchType FRYSeaCatch::Pick(ESeaTier Tier, float Roll)
{
	float Sum = 0.f;
	for (int32 i = 0; i < static_cast<int32>(ESeaCatchType::Count); ++i)
	{
		const FSeaCatchRow& Row = Get(static_cast<ESeaCatchType>(i));
		Sum += Row.Tier == Tier ? Row.Share : 0.f;
	}
	float Left = FMath::Clamp(Roll, 0.f, 0.9999f) * Sum;
	for (int32 i = 0; i < static_cast<int32>(ESeaCatchType::Count) && Sum > 0.f; ++i)
	{
		const FSeaCatchRow& Row = Get(static_cast<ESeaCatchType>(i));
		if (Row.Tier == Tier && Row.Share > 0.f)
		{
			Left -= Row.Share;
			if (Left < 0.f)
			{
				return static_cast<ESeaCatchType>(i);
			}
		}
	}
	return ESeaCatchType::Mackerel;
}

float FRYSeaCatch::RollKg(ESeaCatchType Type)
{
	const FSeaCatchRow& Row = Get(Type);
	// Two rolls make a bell; as many are lighter than the average as heavier
	const float Bell = FMath::Sqrt(-2.f * FMath::Loge(FMath::Max(FMath::FRand(), 1.e-4f))) * FMath::Cos(2.f * PI * FMath::FRand());
	const float Kg = Row.AverageKg * FMath::Clamp(FMath::Exp(Bell * Row.Spread), 0.55f, 2.f);
	const float Step = Kg < 10.f ? 0.05f : 0.5f;
	return FMath::Max(Step, FMath::RoundToFloat(Kg / Step) * Step); // what the scale shows is what it weighs
}

float FRYSeaCatch::SizeOf(ESeaCatchType Type, float Kg)
{
	const float Average = Get(Type).AverageKg;
	return Average > 0.f && Kg > 0.f ? FMath::Clamp(FMath::Pow(Kg / Average, 1.f / 3.f), 0.8f, 1.3f) : 1.f;
}

float FRYSeaCatch::SizeOf(const FInventoryItemData& Item)
{
	const FSeaCatchRow* Row = Of(Item);
	return Row && Row->AverageKg > 0.f && Item.WeightKg > 0.f ? FMath::Clamp(FMath::Pow(Item.WeightKg / Row->AverageKg, 1.f / 3.f), 0.8f, 1.3f) : 1.f;
}

FString FRYSeaCatch::KgText(float Kg)
{
	return (Kg < 10.f ? FString::Printf(TEXT("%.2f kg"), Kg) : FString::Printf(TEXT("%.1f kg"), Kg)).Replace(TEXT("."), TEXT(","));
}

FString FRYSeaCatch::WeightLine(const FInventoryItemData& Item, bool& bOutHeavy)
{
	const FSeaCatchRow* Row = Item.ItemId == FishId ? Of(Item) : nullptr;
	bOutHeavy = Row && Item.bWeighed && Item.WeightKg > Row->AverageKg;
	if (!Row || Row->AverageKg <= 0.f)
	{
		return FString();
	}
	const FString Average = FString::SanitizeFloat(FMath::RoundToFloat(Row->AverageKg * 100.f) / 100.0, 0).Replace(TEXT("."), TEXT(",")); // as on the board
	return Item.bWeighed && Item.WeightKg > 0.f ? FString::Printf(TEXT("%s · %s (Ort. %s)"), *Row->DisplayName, *KgText(Item.WeightKg), *Average)
		: FString::Printf(TEXT("%s · Ort. ~%s kg"), *Row->DisplayName, *Average);
}

FInventoryItemData FRYSeaCatch::FishItem(ESeaCatchType Type, float Kg)
{
	const FSeaCatchRow& Row = Get(Type);
	FInventoryItemData Item;
	Item.ItemId = FishId;
	Item.Variant = RowName(Type);
	Item.DisplayName = FText::FromString(Row.DisplayName.IsEmpty() ? FString(TEXT("Balık")) : Row.DisplayName);
	Item.Category = EItemCategory::LegalQuota;
	Item.BaseValue = Row.BaseValue;
	Item.QuotaValue = FMath::Max(1, Row.QuotaValue);
	Item.WeightKg = Kg > 0.f ? Kg : Row.AverageKg;
	Item.GemSeed = FMath::RandRange(1, MAX_int32 - 1);
	Item.Quantity = 1;
	return Item;
}

FInventoryItemData FRYSeaCatch::Spoiled(const FInventoryItemData& Fish)
{
	FInventoryItemData Item = Fish;
	Item.ItemId = SpoiledId;
	Item.DisplayName = FText::FromString(TEXT("Mundar ") + Fish.DisplayName.ToString());
	Item.BaseValue = Item.QuotaValue = 0;
	Item.Quantity = 1;
	return Item;
}

float FRYSeaCatch::GemChance(float Ratio)
{
	return Ratio <= 1.f ? 0.f : FMath::Min(0.95f, 0.15f + (Ratio - 1.f) * 1.25f);
}

void FRYSeaCatch::RollGems(const FInventoryItemData& Fish, TArray<FInventoryItemData>& Out)
{
	Out.Reset();
	const FSeaCatchRow* Found = Of(Fish);
	const UDataTable* Table = Gems();
	if (!Found || !Table)
	{
		return;
	}
	const FSeaCatchRow& Row = *Found;
	FRandomStream Luck(Fish.GemSeed ? Fish.GemSeed : FMath::Rand());
	const float Ratio = Row.AverageKg > 0.f ? Fish.WeightKg / Row.AverageKg : 0.f;
	int32 Num = 0;
	if (Row.LeastGems > 0)
	{
		Num = Luck.RandRange(Row.LeastGems, FMath::Max(Row.LeastGems, Row.MostGems)); // the shark has eaten everything
	}
	else if (Luck.FRand() < GemChance(Ratio))
	{
		Num = FMath::Min(Row.MostGems, Ratio >= 1.6f ? 3 : Ratio >= 1.3f ? 2 : 1);
	}
	float Sum = 0.f;
	for (const FName Id : GemIds())
	{
		Sum += FMath::Max(0.f, Table->FindRow<FFishGemRow>(Id, TEXT("FishGems"))->Share);
	}
	for (int32 i = 0; i < Num && Sum > 0.f; ++i)
	{
		float Left = Luck.FRand() * Sum;
		FName Kind = GemIds()[0];
		for (const FName Id : GemIds())
		{
			Kind = Id;
			Left -= FMath::Max(0.f, Table->FindRow<FFishGemRow>(Id, TEXT("FishGems"))->Share);
			if (Left < 0.f)
			{
				break;
			}
		}
		const FRYTradeGoodsRow* Goods = FRYTrade::FindGoods(Kind);
		FInventoryItemData& Gem = Out.AddDefaulted_GetRef();
		Gem.ItemId = Kind;
		Gem.DisplayName = Goods ? Goods->DisplayName : FText::FromName(Kind);
		Gem.Category = EItemCategory::Contraband;
		Gem.BaseValue = Goods ? Goods->Value : 100;
		Gem.QuotaValue = 1;
	}
}

const TArray<FName>& FRYSeaCatch::GemIds()
{
	static TArray<FName> Ids;
	if (Ids.IsEmpty())
	{
		if (const UDataTable* Table = Gems())
		{
			Ids = Table->GetRowNames();
			Ids.Sort(FNameLexicalLess());
		}
	}
	return Ids;
}
