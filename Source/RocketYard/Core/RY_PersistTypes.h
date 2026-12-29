#pragma once

#include "CoreMinimal.h"
#include "Engine/DataTable.h"
#include "Core/RocketYardTypes.h"
#include "Core/RYMatchStats.h"
#include "RY_PersistTypes.generated.h"

/** G-126: cigarettes of one brand in somebody's pocket */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FRYPocketPack
{
	GENERATED_BODY()

	/** Row of DT_Canteen */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Persist")
	FName Brand;

	/** All he has of it, an unlit one in his hand too: one goes when it is lit (G-174) */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Persist")
	int32 Count = 0;

	/** G-174: so many are in a new pack of it. 0 = saved before that, when a pack held only a few: it becomes one full pack */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Persist")
	int32 PackSize = 0;
};

/** F6-01: what a prisoner keeps when they leave and come back (and what the morning save writes for them) */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FRYPrisonerRecord
{
	GENERATED_BODY()

	/** Steam id, or the player name when there is no online id (PIE, LAN) */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Persist")
	FString PlayerKey;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Persist")
	FString DisplayName;

	/** Order of the first join in the session (0 = host); the fallback match when the online id is not stable */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Persist")
	int32 JoinSlot = -1;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Persist")
	int32 PrisonerNumber = 0;

	/** G-286: which of the dorm's eight cells is his (1..8); 0: a save from before, the server gives him one */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Persist")
	int32 CellNumber = 0;

	/** G-310: he has learnt to pick the lock of his cell */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Persist")
	bool bKnowsLocks = false;

	/** G-50: which body (row Prisoner_<n+1> of DT_CharacterLooks); -1: a save from before, the server picks one */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Persist")
	int32 LookIndex = -1;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Persist")
	int32 Coins = 0;

	/** The basket for goods. Only saves written before G-77 still hold one (UCOMP_PrisonerStash::RestoreFromRecord) */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Persist")
	TArray<FInventoryItemData> LegalBasket;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Persist")
	TArray<FInventoryItemData> SecretStash;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Persist")
	bool bHasXRayProofBag = false;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Persist")
	bool bHasOxygenTank = false;

	/** G-83: the soil vacuum (older saves: not bought) */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Persist")
	bool bHasSoilVacuum = false;

	/** G-84: the chainsaw (older saves: not bought) */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Persist")
	bool bHasChainSaw = false;

	/** G-87: the throw net (older saves: not bought) */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Persist")
	bool bHasFishingNet = false;

	/** G-240: felt soles and a pass (older saves: not bought) */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Persist")
	bool bHasFeltSoles = false;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Persist")
	bool bHasPass = false;

	/** G-82: what he paid for (UCOMP_PrisonerTools::ToolLevels); empty in a save from before: everything at the first level */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Persist")
	TArray<int32> ToolLevels;

	/** G-238: the level of the belt bag, kept apart: six ToolLevels are a save from before G-91 (older saves: the first level) */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Persist")
	int32 BagLevel = 1;

	/** G-150: the tools he took from a stand (a bit for each of UCOMP_PrisonerTools::Pick...). 0 = a new game, he has none yet; for a save from
	 *  before (version 2 and older) URY_SaveGame::Upgrade puts all of them in */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Persist")
	uint8 OwnedTools = 0;

	/** G-126: cigarettes (older saves: none) */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Persist")
	TArray<FRYPocketPack> Cigarettes;

	/** G-173: what he did in this match (older saves: nothing yet) */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Persist")
	FRYMatchStats Stats;

	/** Server time it was stored as offline (not saved to disk) */
	double OfflineSince = 0.0;

	/** G-175: he left while he sat in the solitary cell or was being taken there: so many seconds wait for him (not saved to disk) */
	float SolitaryLeft = 0.f;
};

/** F6-02: one row of DT_QuotaPenalty (row "Default"); what a missed daily quota costs (GDD section 2, decision K3) */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FQuotaPenaltyRow : public FTableRowBase
{
	GENERATED_BODY()

	/** Share of the missing amount that is added to the next day's target (1 = all of it) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Quota")
	float CarryOverFraction = 1.f;

	/** The carried amount is at most this share of the resource's own target that day */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Quota")
	float CarryOverCapFraction = 1.f;

	/** From this many missed days in a row, the night boats pay less that night */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Quota")
	int32 RewardCutStreak = 2;

	/** What the night boats pay while the reward is cut (0.75 = 25% less) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Quota")
	float RewardCutBoatPayMultiplier = 0.75f;

	/** From this many missed days in a row, everyone's maximum energy is lower the next day */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Quota")
	int32 EnergyCutStreak = 3;

	/** Maximum energy while it is cut (0.8 = 20% less) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Quota")
	float EnergyCutMultiplier = 0.8f;

	/** This many missed days in a row loses the game (0 = never) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Quota")
	int32 LoseStreak = 5;
};

/** G-219: a rocket part that hangs in its place and is not fitted yet (RYFit::FGame::Keep) */
USTRUCT()
struct ROCKETYARD_API FRYSavedFit
{
	GENERATED_BODY()

	UPROPERTY()
	uint8 Number = 0;

	UPROPERTY()
	TArray<uint8> Work;
};

/** G-217: a rocket part that is paid for; the helicopter brings it in the night of DueDay */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FRocketOrder
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|State")
	FName PartId = NAME_None;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|State")
	int32 DueDay = 0;
};

/** G-53: a chair the team has bought */
USTRUCT()
struct ROCKETYARD_API FRYSavedChair
{
	GENERATED_BODY()

	/** Which of the eight worn chairs it is */
	UPROPERTY()
	uint8 Look = 0;

	/** 0..7: tied down in the rocket; -1: loose, it waits beside the rocket again */
	UPROPERTY()
	int32 Slot = INDEX_NONE;
};

/** G-89: one piece of goods that lies on the island */
USTRUCT()
struct ROCKETYARD_API FRYSavedGoods
{
	GENERATED_BODY()

	UPROPERTY()
	FInventoryItemData Item;

	/** In the world, or on the bed of the tuktuk */
	UPROPERTY()
	FTransform At;

	UPROPERTY()
	bool bOnTuktuk = false;

	/** G-78: a basket for Item.ItemId (corn; G-118: fish) with Item.Quantity in it, 0 = empty */
	UPROPERTY()
	bool bBasket = false;

	/** G-118: what is in the basket, kind by kind; empty in a save from before: Item */
	UPROPERTY()
	TArray<FInventoryItemData> Inside;

	/** G-82: how good a basket it is */
	UPROPERTY()
	uint8 BasketLevel = 1;

	/** G-103: a bought tool somebody let go of (its slot); 0 = goods or a basket */
	UPROPERTY()
	uint8 ToolSlot = 0;

	/** G-175: a find that is no goods (row of DT_CaveOddities: the drum, the disco ball, a diamond); none = goods. Older saves have none of them */
	UPROPERTY()
	FName FindRow = NAME_None;

	/** ... which one of DT_CaveLuck it is; 255 = not from there */
	UPROPERTY()
	uint8 FindLuck = 255;

	/** ... and its cracks (G-156) */
	UPROPERTY()
	uint8 FindWear = 0;
};

/** F6-02: what the main menu shows about the save (Kişi 2, F6-05) */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FRYSaveSummary
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Save")
	bool bValid = false;

	/** G-96: its file, for URY_SaveSubsystem::StartSavedGame */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Save")
	FString Slot;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Save")
	FDateTime SavedAt = FDateTime(0);

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Save")
	int32 Day = 1;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Save")
	int32 SharedVaultCoins = 0;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Save")
	int32 RocketPartsBuilt = 0;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Save")
	int32 PlayerCount = 0;

	/** Local time of the save, "2026-12-16 19:40" */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Save")
	FString SavedAtText;
};
