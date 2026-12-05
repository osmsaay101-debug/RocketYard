#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "RocketYardScaling.generated.h"

UCLASS()
class ROCKETYARD_API URocketYardScalingLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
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
