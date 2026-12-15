#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "RocketYardScaling.generated.h"

UCLASS()
class ROCKETYARD_API URocketYardScalingLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	/** Most prisoners one match supports (GDD: 1-10). Lobby, session and all scaling use this. */
	static constexpr int32 MaxPlayers = 10;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Scaling")
	static int32 GetMaxPlayers() { return MaxPlayers; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Scaling", meta = (WorldContext = "WorldContextObject"))
	static int32 GetActivePlayerCount(const UObject* WorldContextObject);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Scaling")
	static float GetQuotaMultiplier(int32 PlayerCount);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Scaling")
	static int32 GetDefaultRocketSeatCapacity(int32 PlayerCount);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Scaling")
	static float GetCaveNoiseScale(int32 PlayerCount);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Scaling")
	static int32 GetRubbleHitsToClear(int32 PlayerCount);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Scaling")
	static float GetMinecartPushStep(int32 PlayerCount, bool bCoopBoost);
};
