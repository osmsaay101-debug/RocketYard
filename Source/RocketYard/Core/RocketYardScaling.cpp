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

int32 URocketYardScalingLibrary::GetDefaultRocketSeatCapacity(int32 PlayerCount)
{
	return FMath::Max(1, FMath::Clamp(PlayerCount, 1, MaxPlayers) / 2);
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
