#pragma once

#include "CoreMinimal.h"
#include "GameFramework/SaveGame.h"
#include "Core/RY_PersistTypes.h"
#include "RY_SaveGame.generated.h"

/** F6-02: the island at the start of a day; written every morning by the host */
UCLASS()
class ROCKETYARD_API URY_SaveGame : public USaveGame
{
	GENERATED_BODY()

public:
	static constexpr int32 CurrentVersion = 5;

	/** Stays 1 here: values equal to the class default are not written, so a file without a version is version 1.
	 *  WriteSave puts CurrentVersion in */
	UPROPERTY()
	int32 SaveVersion = 1;

	UPROPERTY()
	FDateTime SavedAt;

	UPROPERTY()
	int32 Day = 1;

	UPROPERTY()
	int32 SharedVaultCoins = 0;

	/** G-172: the most prisoners that were on the island at once (older saves: 0, then the number of its prisoners counts) */
	UPROPERTY()
	int32 PeakPlayers = 0;

	/** G-53: parts fitted to the rocket, 0..12 */
	UPROPERTY()
	int32 RocketPartsBuilt = 0;

	/** G-218: which of them (ARocketSiteBase::PartsMask); saves before version 4 had always the first ones */
	UPROPERTY()
	int32 RocketPartsMask = 0;

	/** Delivered, not on the rocket yet */
	UPROPERTY()
	TArray<FName> RocketPartsOwned;

	/** G-217: ordered, not delivered yet */
	UPROPERTY()
	TArray<FRocketOrder> RocketPartsOrdered;

	UPROPERTY()
	TArray<FRYSavedChair> RocketChairs;

	/** G-219: the parts that hang in their places, as far as they are fitted, and what the fitting games look like (older saves: -1, a new one) */
	UPROPERTY()
	TArray<FRYSavedFit> RocketFits;

	UPROPERTY()
	int32 RocketTaskLook = -1;

	/** Version 1 (the five-part rocket) only: its stage, seats and tasks done in the stage. Upgrade() reads them */
	UPROPERTY()
	ERocketStage RocketStage = ERocketStage::Stage0_Empty;

	UPROPERTY()
	int32 RocketSeatCapacity = 0;

	UPROPERTY()
	int32 RocketTasksDone = 0;

	UPROPERTY()
	int32 QuotaFailStreak = 0;

	/** G-287: the last night each boat came (older saves: empty) */
	UPROPERTY()
	TMap<FName, int32> BoatNights;

	/** G-289: so many prisoners the quota was for (older saves: 0, then PeakPlayers counts), and what it was multiplied by for them (0: a morning) */
	UPROPERTY()
	int32 QuotaTeam = 0;

	UPROPERTY()
	float QuotaTeamFactor = 0.f;

	/** G-119: what that morning's quota was multiplied by for the team's tools (old saves: 1) */
	UPROPERTY()
	float QuotaToolMultiplier = 1.f;

	/** G-175: saved in the middle of a day: what was delivered already and which of the goods have paid. Empty: a morning, or an older save */
	UPROPERTY()
	TArray<FResourceQuotaEntry> Delivered;

	/** Missing amounts carried into this day's targets */
	UPROPERTY()
	TMap<FName, int32> CarriedDeficit;

	UPROPERTY()
	TArray<FRYPrisonerRecord> Players;

	/** G-89: every piece of goods outside the mine */
	UPROPERTY()
	TArray<FRYSavedGoods> Goods;

	/** G-80: what is in the tub of the mine cart: stone, and finds as rows of DT_CaveLuck */
	UPROPERTY()
	int32 CartStone = 0;

	UPROPERTY()
	TArray<uint8> CartFinds;

	/** G-156: the cracks of each of them, 0..3; older saves have none: they load whole */
	UPROPERTY()
	TArray<uint8> CartFindWear;

	/** G-79: what lay on the bed of the tuktuk; only saves from before G-89 have it */
	UPROPERTY()
	TArray<FInventoryItemData> TuktukLoad;

	/** G-268: the blows the stones before the hidden workshop still take (ACaveRubbleBlocker::GetBlowsLeft); empty: nobody has touched them, one 0 alone: all are gone */
	UPROPERTY()
	TArray<uint8> TunnelStones;

	/** After loading: turns an older version into this one */
	void Upgrade();
};
