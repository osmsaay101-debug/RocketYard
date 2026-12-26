#include "Core/RYEconomy.h"

const FRYEconomyRow& FRYEconomyRow::Get()
{
	static TWeakObjectPtr<UDataTable> Kept;
	if (!Kept.IsValid())
	{
		Kept = LoadObject<UDataTable>(nullptr, TEXT("/Game/Data/DT_Economy.DT_Economy"));
		if (Kept.IsValid())
		{
			Kept->AddToRoot(); // asked for all the time: it stays loaded
		}
	}
	const UDataTable* Table = Kept.Get();
	const FRYEconomyRow* Row = Table && Table->GetRowStruct() == StaticStruct() ? Table->FindRow<FRYEconomyRow>(TEXT("Default"), TEXT("FRYEconomyRow"), false) : nullptr;
	static const FRYEconomyRow Plain;
	return Row ? *Row : Plain;
}

float FRYEconomyRow::GetTeamFactor(int32 Players) const
{
	return TeamFactors.Num() > 0 ? TeamFactors[FMath::Clamp(Players, 1, TeamFactors.Num()) - 1] : 1.f;
}

int32 FRYEconomyRow::GetTeamPrice(int32 TablePrice, int32 Players) const
{
	const int32 Step = FMath::Max(1, PriceStep);
	return TablePrice <= 0 ? 0 : FMath::Max(Step, FMath::RoundToInt(TablePrice * GetTeamFactor(Players) / Step) * Step);
}

int32 FRYEconomyRow::GetStagesOnOffer(int32 Day) const
{
	return FMath::Max(1, StagesFirstNight + FMath::Max(0, Day - 1) * StagesMoreEachNight);
}
