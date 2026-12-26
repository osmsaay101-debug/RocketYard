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

	/** Asked this much more than he pays (1 = twice the price), the chance is gone ... */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	float MostOver = 0.7f;

	/** ... and G-202: nobody ever pays this many times the plain value (FRYTradeGoodsRow::Value), however much he likes the good */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	float MostTimesValue = 1.7f;

	/** How fast the chance falls on the way there (1 = in a straight line) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	float Fall = 1.3f;

	/** Without any patience left the chance is this much smaller */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	float MoodShare = 0.4f;

	/** What a refused offer costs of his patience (1 = all of it): always this ... */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	float RefusalCost = 0.15f;

	/** ... and this much more for each 100 % that was asked over his price */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	float RefusalCostOver = 0.4f;

	/** G-172: a refused offer whose chance was below this was absurd: he pays less for this good for the rest of the night (0 = never) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	float AbsurdBelow = 0.f;

	/** ... and this much more of his patience is gone */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	float AbsurdPatience = 0.f;

	/** What the first, the second ... absurd offer for a good takes off his price for it, each from what was left */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	TArray<float> AbsurdCuts;

	/** 0..1: from the second one on he may just as well stop buying this good for the night; after the last cut he does for sure */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DataTable")
	float AbsurdRefuse = 0.f;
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

	/** G-202: asked this much more than he pays for this good (0.2 = a fifth), the chance is gone */
	static float GetMostOver(FName Buyer, FName ItemId);

	/** 0..1: he says yes to Asked where he would pay Price; Patience 0..1, MostOver from GetMostOver */
	static float GetChance(int32 Asked, int32 Price, float Patience, float MostOver);

	/** What a "no" to this offer takes from his patience */
	static float GetRefusalCost(int32 Asked, int32 Price);

	/** G-172: an offer with this chance is out of all reason */
	static bool IsAbsurd(float Chance);

	/** G-172: what a "no" to this offer takes from his patience, with the extra for an absurd one */
	static float GetPatienceLoss(int32 Asked, int32 Price, float Chance);

	/** G-172: the part of his price that is left after so many absurd offers for a good */
	static float GetPriceLeft(int32 Strikes);
};
