#include "WorkStations/CornCartRules.h"

const FRYCornCartRules& FRYCornCartRules::Get()
{
	static TWeakObjectPtr<const UDataTable> Kept;
	if (!Kept.IsValid())
	{
		Kept = LoadObject<UDataTable>(nullptr, TEXT("/Game/Data/DT_CornCart.DT_CornCart"));
	}
	const UDataTable* Table = Kept.Get();
	const FRYCornCartRules* Row = Table && Table->GetRowStruct() == StaticStruct() ? Table->FindRow<FRYCornCartRules>(TEXT("Default"), TEXT("CornCart"), false) : nullptr;
	static const FRYCornCartRules Built;
	return Row ? *Row : Built;
}

bool FRYCornCage::Step(const FRYCornCartRules& Rules, float Seconds)
{
	const int32 Over = Cobs - Rules.Full;
	Strain += Over > 0 ? Seconds / FMath::Max(0.5f, Rules.StrainSeconds) * (1.f + Rules.StrainMore * (Over - 1)) : -Seconds / FMath::Max(0.1f, Rules.CalmSeconds);
	Strain = FMath::Clamp(Strain, 0.f, 1.f);
	return Strain < 1.f && Cobs < Rules.Most;
}

bool FRYCornCage::TakeOne()
{
	Cobs = FMath::Max(0, Cobs - 1);
	const bool bGold = Gold > 0;
	Gold = FMath::Min(FMath::Max(0, Gold - 1), Cobs);
	return bGold;
}

float CornCartRules::Heading(float Yaw, const FVector& Walks, float TurnRate, float Seconds)
{
	const FVector Way = Walks.GetSafeNormal2D();
	if (Walks.SizeSquared2D() < FMath::Square(35.0) || Way.IsNearlyZero())
	{
		return Yaw;
	}
	const bool bPulls = (Way | FRotator(0.f, Yaw, 0.f).Vector()) < -0.45;
	return FMath::FixedTurn(Yaw, static_cast<float>((bPulls ? -Way : Way).Rotation().Yaw), TurnRate * Seconds);
}

CornCartRules::FSquare CornCartRules::InSquare(const FRYCornCartRules& Rules, int32 FieldSeed, int32 Day, int32 Index)
{
	FRandomStream Rng(static_cast<int32>(HashCombineFast(HashCombineFast(GetTypeHash(FieldSeed), GetTypeHash(Day * 7919)), GetTypeHash(Index * 104729 + 13))));
	Rng.FRand(); // the first number of neighbouring seeds is much the same
	Rng.FRand();
	FSquare Out;
	Out.bCob = Rng.FRand() < Rules.CobShare;
	const float What = Rng.FRand();
	Out.bStone = What < Rules.StoneShare;
	Out.bMole = !Out.bStone && What < Rules.StoneShare + Rules.MoleShare;
	return Out;
}
