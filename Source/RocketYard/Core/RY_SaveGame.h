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
	static constexpr int32 CurrentVersion = 1;

	UPROPERTY()
	int32 SaveVersion = CurrentVersion;

	UPROPERTY()
	FDateTime SavedAt;

	UPROPERTY()
	int32 Day = 1;

	UPROPERTY()
	int32 SharedVaultCoins = 0;

	UPROPERTY()
	ERocketStage RocketStage = ERocketStage::Stage0_Empty;

	UPROPERTY()
	float RocketProgressPercent = 0.f;

	UPROPERTY()
	TArray<FName> RocketPartsOwned;

	/** Seats on the rocket (extra seats are bought) */
	UPROPERTY()
	int32 RocketSeatCapacity = 0;

	/** G-24: assembly tasks done in the rocket's current stage (older saves read 0) */
	UPROPERTY()
	int32 RocketTasksDone = 0;

	UPROPERTY()
	int32 QuotaFailStreak = 0;

	/** G-02: nights in a row without the black market (older saves read 1: it comes the next night) */
	UPROPERTY()
	int32 NightsSinceBlackMarket = 1;

	/** Missing amounts carried into this day's targets */
	UPROPERTY()
	TMap<FName, int32> CarriedDeficit;

	UPROPERTY()
	TArray<FRYPrisonerRecord> Players;
};
