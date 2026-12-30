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
