#include "AI_And_Events/WatchRules.h"

const FWatchRulesRow& FWatchRulesRow::Get()
{
	static TWeakObjectPtr<const UDataTable> Kept;
	if (!Kept.IsValid())
	{
		Kept = LoadObject<UDataTable>(nullptr, TEXT("/Game/Data/DT_Watch.DT_Watch"));
	}
	const UDataTable* Table = Kept.Get();
	const FWatchRulesRow* Row = Table && Table->GetRowStruct() == StaticStruct() ? Table->FindRow<FWatchRulesRow>(TEXT("Default"), TEXT("WatchRules"), false) : nullptr;
	static const FWatchRulesRow Built;
	return Row ? *Row : Built;
}

float FWatchRulesRow::LoudnessOf(ERYNoise Kind) const
{
	switch (Kind)
	{
	case ERYNoise::MineHit:    return MineHit;
	case ERYNoise::MineMiss:   return MineMiss;
	case ERYNoise::LineSnap:   return LineSnap;
	case ERYNoise::CornYank:   return CornYank;
	case ERYNoise::RocketWork: return RocketWork;
	case ERYNoise::RocketMiss: return RocketMiss;
	case ERYNoise::GoodsBreak: return GoodsBreak;
	case ERYNoise::Throw:      return Throw;
	}
	return 0.f;
}
