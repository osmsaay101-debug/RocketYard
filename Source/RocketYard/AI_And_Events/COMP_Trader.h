#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Core/RocketYardTypes.h"
#include "COMP_Trader.generated.h"

class APC_PrisonerController;
class APlayerState;
class UCOMP_PrisonerStash;

/** G-98: what a trader says to an offer */
UENUM(BlueprintType)
enum class ERYSaleAnswer : uint8
{
	Sold,
	TooDear,	// no, and he lost some patience
	FedUp,		// he buys nothing more from this prisoner tonight
	NoDeal,		// he has cast off, or the goods are gone
	Offended,	// G-172: no, and he pays less for this good from now on
	NotThis		// G-172: he does not buy this good any more tonight, from nobody
};

/** The trader's patience with one prisoner, for tonight */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FRYTraderMood
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Trade")
	int32 PlayerId = INDEX_NONE;

	/** 1 = all of it, 0 = fed up */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Trade")
	float Patience = 1.f;
};

/** G-172: a good that somebody has asked an absurd price for: he is hard on it with everybody for tonight, so a friend can not
 *  sell it dearer after all */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FRYTraderGrudge
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Trade")
	FName ItemId = NAME_None;

	/** The absurd offers he has had for it (DT_Haggle, AbsurdCuts) */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Trade")
	int32 Strikes = 0;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Trade")
	bool bRefused = false;
};

/** G-98: buys out of the prisoners' belt bags. The black market ship and every night boat have one; prices and haggling are in
 *  FRYTrade. A prisoner names a price, the server rolls the dice; each "no" costs patience with him alone (F5-03) */
UCLASS(ClassGroup = (RocketYard), meta = (BlueprintSpawnableComponent))
class ROCKETYARD_API UCOMP_Trader : public UActorComponent
{
	GENERATED_BODY()

public:
	UCOMP_Trader();
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** Who buys: a BoatId of DT_NightBoats, or FRYTrade::BlackMarket. The ship sets it on every machine */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Trade")
	FName BuyerId = NAME_None;

	/** The ship says so on every machine; a new night starts with full patience (server) */
	void SetOpen(bool bNowOpen);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Trade")
	bool IsOpen() const { return bOpen; }

	/** 0..1 with this prisoner, tonight */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Trade")
	float GetPatience(const APlayerState* Who) const;

	/** What he pays for one piece today (with the F6-02 reward cut, and less after an absurd offer: G-172) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Trade")
	int32 GetPrice(const FInventoryItemData& Item) const;

	/** 0..1: he takes one piece at Asked from this prisoner */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Trade")
	float GetChance(const APlayerState* Who, const FInventoryItemData& Item, int32 Asked) const;

	/** G-202: the highest price for one piece that is worth asking him for: at the next dollar he never says yes */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Trade")
	int32 GetMostAsked(const FInventoryItemData& Item) const;

	/** G-172: the absurd offers he has had for this good tonight */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Trade")
	int32 GetStrikes(FName ItemId) const;

	/** G-172: he has had enough of this good for tonight */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Trade")
	bool RefusesGood(FName ItemId) const;

	/** What this prisoner can sell, one entry for each kind with all its pieces; with the "all items" cheat everything there is */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Trade")
	static TArray<FInventoryItemData> GetGoodsOf(const UCOMP_PrisonerStash* Stash);

	/** Server: Quantity pieces for Asked each. The caller has checked who asks, from how far and how often */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Trade")
	ERYSaleAnswer Offer(APC_PrisonerController* Seller, FName ItemId, int32 Quantity, int32 Asked, bool bToVault, int32& OutPaid);

	/** G-167: everybody can read on his face what he thinks of the offer */
	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_React(ERYSaleAnswer Answer);

private:
	/** Server: one more absurd offer for this good; what he says to it */
	ERYSaleAnswer TakeOffence(FName ItemId);

	UPROPERTY(Replicated)
	TArray<FRYTraderMood> Moods;

	UPROPERTY(Replicated)
	TArray<FRYTraderGrudge> Grudges;

	bool bOpen = false;
};
