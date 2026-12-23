#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "CasinoShipBase.generated.h"

class ACasinoGame;
class UCOMP_BoatVoyage;

/**
 * The map's casino ship (SM_Boat_Casino with its games and gangplank). G-09: it is one of the night's boats; its dice
 * tables (ADiceDealer) and its other games (ACasinoGame: slot machines, wheel, blackjack, roulette) stand on board, sail with
 * it and are open while it is moored.
 */
UCLASS(Blueprintable)
class ROCKETYARD_API ACasinoShipBase : public AActor
{
	GENERATED_BODY()

public:
	ACasinoShipBase();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	/** Server: the casino is one of tonight's boats (or not any more) */
	void SetTonight(bool bTonight);

	/** Every machine: takes the dice tables aboard, each on its own place (ADiceDealer::TableIndex) */
	void TakeTablesAboard();
	/** Every machine: one of the other games, on its place in DT_CasinoGames */
	void TakeAboard(ACasinoGame* Game);

	/** The map has the ship model */
	bool HasShip() const;

	static constexpr int32 NumDiceTables = 2;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UCOMP_BoatVoyage> Voyage;

	/** The ship leaves this many seconds (plus its sailing time) before the night ends */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Casino")
	float LeaveBeforeDawnSeconds = 8.f;

	/** Where the actor stands (on the pier, the land side of the ship); the sea side points from here to the ship */
	static const FVector PierSpot;

private:
	/** G-50: DT_ShipFits row "Casino"; null: the old places and croupiers */
	const struct FRYShipFitRow* Fit = nullptr;

	bool bWantedTonight = false;
};
