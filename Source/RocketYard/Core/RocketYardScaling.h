#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "Core/RocketYardTypes.h"
#include "RocketYardScaling.generated.h"

UCLASS()
class ROCKETYARD_API URocketYardScalingLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	/** Most prisoners one match supports (GDD: 1-8). Lobby, session and all scaling use this. */
	static constexpr int32 MaxPlayers = 8;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Scaling")
	static int32 GetMaxPlayers() { return MaxPlayers; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Scaling", meta = (WorldContext = "WorldContextObject"))
	static int32 GetActivePlayerCount(const UObject* WorldContextObject);

	/** G-172: the size of the team that its goals go by: the most prisoners seen at once in this game (AGS_IslandState::PeakPlayers) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Scaling", meta = (WorldContext = "WorldContextObject"))
	static int32 GetTeamSize(const UObject* WorldContextObject);

	/** G-172: what one of the team's goals costs this team, from its price in the tables (rocket parts). Personal things are not scaled */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Scaling", meta = (WorldContext = "WorldContextObject"))
	static int32 GetTeamPrice(const UObject* WorldContextObject, int32 TablePrice);

	/** G-289: what the daily quota is multiplied by for so many prisoners */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Scaling")
	static float GetTeamQuotaMultiplier(const FQuotaDayScalingRow& Scaling, int32 Prisoners);

	/** G-119: how much more the quota asks for on this day (1 = day 1) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Scaling")
	static float GetDayQuotaMultiplier(const FQuotaDayScalingRow& Scaling, int32 Day);

	/** G-119: how much more it asks of a team whose tools are at this level on average */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Scaling")
	static float GetToolQuotaMultiplier(const FQuotaDayScalingRow& Scaling, float AverageToolLevel);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Scaling")
	static float GetCaveNoiseScale(int32 PlayerCount);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Scaling")
	static int32 GetRubbleHitsToClear(int32 PlayerCount);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Scaling")
	static float GetMinecartPushStep(int32 PlayerCount, bool bCoopBoost);
};
