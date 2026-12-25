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
	NoDeal		// he has cast off, or the goods are gone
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

	/** What he pays for one piece today (with the F6-02 reward cut) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Trade")
	int32 GetPrice(const FInventoryItemData& Item) const;

	/** 0..1: he takes one piece at Asked from this prisoner */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Trade")
	float GetChance(const APlayerState* Who, const FInventoryItemData& Item, int32 Asked) const;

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
	UPROPERTY(Replicated)
	TArray<FRYTraderMood> Moods;

	bool bOpen = false;
};
