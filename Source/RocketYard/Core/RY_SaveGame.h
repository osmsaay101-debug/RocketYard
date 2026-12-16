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

	UPROPERTY()
	int32 QuotaFailStreak = 0;

	/** Missing amounts carried into this day's targets */
	UPROPERTY()
	TMap<FName, int32> CarriedDeficit;

	UPROPERTY()
	TArray<FRYPrisonerRecord> Players;
};
