#pragma once

#include "CoreMinimal.h"
#include "Engine/DataTable.h"
#include "Core/RocketYardTypes.h"
#include "RYTrade.generated.h"

class UStaticMesh;

/** G-98, DT_TradeGoods: a thing on the counter, for sale or in a prisoner's pocket. The row's name is its ItemId */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FRYTradeGoodsRow : public FTableRowBase
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	FText DisplayName;

	/** What anybody pays for one piece, the black market too; 0 = nobody buys it */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	int32 Value = 0;

	/** Those who pay more (BoatId of DT_NightBoats) and how much for one piece */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	TMap<FName, int32> BuyerPrices;

	/** Its model in the window; several pieces share one origin */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	TArray<TSoftObjectPtr<UStaticMesh>> Models;

	/** How it stands there, seen along +X */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	FRotator ModelTurn = FRotator::ZeroRotator;

	/** The part of its place that it fills (0.8 = with a little air round it) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	float ModelFill = 0.8f;
};

/** G-98, DT_Haggle (one row): how a trader takes an asked price */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FRYHaggleRow : public FTableRowBase
{
	GENERATED_BODY()

	/** Asked this much more than he pays (1 = twice the price), the chance is gone */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	float MostOver = 1.f;

	/** How fast the chance falls on the way there (1 = in a straight line) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	float Fall = 2.3f;

	/** Without any patience left the chance is this much smaller */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	float MoodShare = 0.4f;

	/** What a refused offer costs of his patience (1 = all of it): always this ... */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	float RefusalCost = 0.15f;

	/** ... and this much more for each 100 % that was asked over his price */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	float RefusalCostOver = 0.4f;
};

/** G-98: prices and haggling. The server decides with these, the window shows the same numbers */
struct ROCKETYARD_API FRYTrade
{
	/** Everybody else pays the plain value: he is not in DT_NightBoats */
	static const FName BlackMarket;

	/** Null for a thing without a row */
	static const FRYTradeGoodsRow* FindGoods(FName ItemId);
	static const FRYHaggleRow& GetHaggle();

	/** All things that somebody buys */
	static TArray<FName> GetSellableIds();

	/** The belt bag's things have a trader; goods of the quota do not */
	static bool CanSell(const FInventoryItemData& Item);

	/** Its name in the window */
	static FText GetName(const FInventoryItemData& Item);

	/** "Kara Borsa", or the boat's name in DT_NightBoats */
	static FText GetBuyerName(FName Buyer);

	/** What this buyer pays for one piece, before the quota's reward cut */
	static int32 GetPrice(FName Buyer, const FInventoryItemData& Item);

	/** The same with the F6-02 reward cut of today */
	static int32 GetPriceToday(const UWorld* World, FName Buyer, const FInventoryItemData& Item);

	/** 0..1: he says yes to Asked where he would pay Price; Patience 0..1 */
	static float GetChance(int32 Asked, int32 Price, float Patience);

	/** What a "no" to this offer takes from his patience */
	static float GetRefusalCost(int32 Asked, int32 Price);
};
