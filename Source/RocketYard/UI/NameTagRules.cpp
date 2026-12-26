#include "UI/NameTagRules.h"

const FNameTagRulesRow& FNameTagRulesRow::Get()
{
	static TWeakObjectPtr<const UDataTable> Kept;
	if (!Kept.IsValid())
	{
		Kept = LoadObject<UDataTable>(nullptr, TEXT("/Game/Data/DT_NameTags.DT_NameTags"));
	}
	const UDataTable* Table = Kept.Get();
	const FNameTagRulesRow* Row = Table && Table->GetRowStruct() == StaticStruct() ? Table->FindRow<FNameTagRulesRow>(TEXT("Default"), TEXT("NameTagRules"), false) : nullptr;
	static const FNameTagRulesRow Built;
	return Row ? *Row : Built;
}

float FNameTagRulesRow::FadeAt(float Distance) const
{
	return 1.f - FMath::SmoothStep(FadeFrom, FMath::Max(GoneAt, FadeFrom + 1.f), Distance);
}

float FNameTagRulesRow::Step(float Alpha, float Wanted, float Dt) const
{
	const float Seconds = Wanted > Alpha ? ShowSeconds : HideSeconds;
	return FMath::Clamp(FMath::FInterpConstantTo(Alpha, Wanted, Dt, 1.f / FMath::Max(0.01f, Seconds)), 0.f, 1.f);
}

FString FNameTagRulesRow::Fit(const FString& Name) const
{
	const FString Whole = Name.TrimStartAndEnd();
	const int32 Most = FMath::Max(4, LongestName);
	return Whole.Len() <= Most ? Whole : Whole.Left(Most - 1).TrimEnd() + TEXT("…");
}
