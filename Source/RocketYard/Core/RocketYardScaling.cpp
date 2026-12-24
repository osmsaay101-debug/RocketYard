#include "Core/RocketYardScaling.h"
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

float URocketYardScalingLibrary::GetQuotaMultiplier(int32 PlayerCount)
{
	if (PlayerCount <= 1)
	{
		return 0.50f;
	}
	return 0.35f + 0.15f * static_cast<float>(FMath::Clamp(PlayerCount, 2, MaxPlayers));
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
