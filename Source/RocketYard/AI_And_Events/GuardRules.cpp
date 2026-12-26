#include "AI_And_Events/GuardRules.h"

const FGuardRulesRow& FGuardRulesRow::Get()
{
	static TWeakObjectPtr<const UDataTable> Kept;
	if (!Kept.IsValid())
	{
		Kept = LoadObject<UDataTable>(nullptr, TEXT("/Game/Data/DT_GuardRules.DT_GuardRules"));
	}
	const UDataTable* Table = Kept.Get();
	const FGuardRulesRow* Row = Table && Table->GetRowStruct() == StaticStruct() ? Table->FindRow<FGuardRulesRow>(TEXT("Default"), TEXT("GuardRules"), false) : nullptr;
	static const FGuardRulesRow Built;
	return Row ? *Row : Built;
}

float FGuardRulesRow::GetFuseSeconds(int32 PullsBefore) const
{
	return FMath::Max(1.f, FuseSeconds * FMath::Pow(FMath::Clamp(FuseFade, 0.f, 1.f), static_cast<float>(FMath::Max(0, PullsBefore))));
}

float FGuardRulesRow::GetHeat(float Suspicion) const
{
	return FMath::Clamp((Suspicion - WatchFrom) / FMath::Max(1.f, 100.f - WatchFrom), 0.f, 1.f);
}

EGuardBand FGuardRulesRow::GetBand(float Suspicion) const
{
	return Suspicion >= FollowFrom - 0.5f ? EGuardBand::Full : (Suspicion >= HighFrom ? EGuardBand::High : (Suspicion >= MidFrom ? EGuardBand::Mid : EGuardBand::Low));
}
