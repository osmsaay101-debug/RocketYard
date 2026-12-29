#include "Core/RocketYardScaling.h"
#include "Core/GS_IslandState.h"
#include "Core/RYEconomy.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"

int32 URocketYardScalingLibrary::GetActivePlayerCount(const UObject* WorldContextObject)
{
	const UWorld* World = WorldContextObject ? WorldContextObject->GetWorld() : nullptr;
	const AGameStateBase* GS = World ? World->GetGameState() : nullptr;
	if (!GS)
	{
		return 1;
	}
	return FMath::Clamp(GS->PlayerArray.Num(), 1, MaxPlayers);
}

int32 URocketYardScalingLibrary::GetTeamSize(const UObject* WorldContextObject)
{
	const UWorld* World = WorldContextObject ? WorldContextObject->GetWorld() : nullptr;
	const AGS_IslandState* Island = World ? World->GetGameState<AGS_IslandState>() : nullptr;
	return Island ? FMath::Clamp(Island->PeakPlayers, 1, MaxPlayers) : GetActivePlayerCount(WorldContextObject);
}

int32 URocketYardScalingLibrary::GetTeamPrice(const UObject* WorldContextObject, int32 TablePrice)
{
	return FRYEconomyRow::Get().GetTeamPrice(TablePrice, GetTeamSize(WorldContextObject));
}

float URocketYardScalingLibrary::GetTeamQuotaMultiplier(const FQuotaDayScalingRow& Scaling, int32 Prisoners)
{
	const int32 Known = Scaling.TeamFactors.Num();
	return Known == 0 ? static_cast<float>(FMath::Clamp(Prisoners, 1, MaxPlayers)) : Scaling.TeamFactors[FMath::Clamp(Prisoners, 1, Known) - 1];
}

float URocketYardScalingLibrary::GetDayQuotaMultiplier(const FQuotaDayScalingRow& Scaling, int32 Day)
{
	const int32 Known = Scaling.FirstDays.Num();
	const int32 Index = FMath::Max(Day, 1) - 1;
	const float Multiplier = Known == 0 ? 1.f + Index * Scaling.LaterDayStep
		: Scaling.FirstDays[FMath::Min(Index, Known - 1)] + FMath::Max(0, Index - Known + 1) * Scaling.LaterDayStep;
	return FMath::Min(Multiplier, Scaling.MaxMultiplier);
}

float URocketYardScalingLibrary::GetToolQuotaMultiplier(const FQuotaDayScalingRow& Scaling, float AverageToolLevel)
{
	return AverageToolLevel < Scaling.ToolsFromLevel ? 1.f : 1.f + (AverageToolLevel - Scaling.ToolsFromLevel + 1.f) * Scaling.ToolLevelStep;
}

float URocketYardScalingLibrary::GetCaveNoiseScale(int32 PlayerCount)
{
	const float Clamped = static_cast<float>(FMath::Clamp(PlayerCount, 1, MaxPlayers));
	return 1.f / FMath::Sqrt(FMath::Max(1.f, Clamped * 0.5f));
}

int32 URocketYardScalingLibrary::GetRubbleHitsToClear(int32 PlayerCount)
{
	return FMath::Clamp(2 + (FMath::Clamp(PlayerCount, 1, MaxPlayers) / 2), 3, 6);
}

float URocketYardScalingLibrary::GetMinecartPushStep(int32 PlayerCount, bool bCoopBoost)
{
	if (PlayerCount <= 3)
	{
		return bCoopBoost ? 0.38f : 0.22f;
	}
	return bCoopBoost ? 0.28f : 0.12f;
}
