// Rocket Yard - G-174: the absurd finds of the mine in the belt bag. Until now only ores had a way in (ACaveOddity::Pocket asked for a
// row of DT_CaveLuck), so the duck, the horn and the others could only be carried.
#include "WorkStations/CaveOddity.h"
#include "Engine/World.h"
#include "Player/CH_Prisoner.h"
#include "WorkStations/OddityLocal.h"

namespace
{
	/** Before the row's name in the bag, so that no find is mistaken for another item ("Horn", "Disco") */
	const FString BagPrefix(TEXT("Find_"));
	/** What a belt bag takes: longest side (cm), room (cm3), weight (kg). The gnome, the disco ball and the golden toilet are too big */
	constexpr double BagLongest = 50.0;
	constexpr double BagRoom = 40000.0;
	constexpr float BagKg = 7.5f;
	/** More of one kind than this never come out at once */
	constexpr int32 MostAtOnce = 64;
}

const FCaveOddityRow* ACaveOddity::RowOf(FName Row)
{
	const UDataTable* Rows = GetDefault<ACaveOddity>()->Table;
	return Rows && !Row.IsNone() ? Rows->FindRow<FCaveOddityRow>(Row, TEXT("CaveOddity"), false) : nullptr;
}

bool ACaveOddity::FitsBag(const FCaveOddityRow& Row)
{
	if (Row.Kind == ECaveOddity::GoldToilet || Row.Kind == ECaveOddity::Loot || IsJunk(Row.Kind) || Row.PaceOfTwo > 0.f || Row.ToolSlot > 0 || !Row.BasketFor.IsNone())
	{
		return false;
	}
	const FVector Size = Row.bBall ? FVector(Row.Size.Z) : Row.Size;
	return Size.GetMax() <= BagLongest && Size.X * Size.Y * Size.Z <= BagRoom && Row.MassKg <= BagKg;
}

bool ACaveOddity::AsBagItem(FName Row, int32 InWear, FInventoryItemData& Out)
{
	const FCaveOddityRow* Found = RowOf(Row);
	if (!Found || !FitsBag(*Found))
	{
		return false;
	}
	Out = FInventoryItemData();
	Out.ItemId = FName(*(BagPrefix + Row.ToString()));
	Out.DisplayName = FText::FromString(Found->DisplayName);
	Out.Category = EItemCategory::Contraband; // whoever hides it steals it from the camp, like the ores
	Out.BaseValue = 0; // only the scale of the mine buys it, not the boats of the night
	Out.Quantity = 1;
	OddLocal::GiveWear(Out, InWear);
	return true;
}

FName ACaveOddity::BagRow(const FInventoryItemData& Item)
{
	const FString Id = Item.ItemId.ToString();
	if (!Id.StartsWith(BagPrefix))
	{
		return NAME_None;
	}
	const FName Row(*Id.RightChop(BagPrefix.Len()));
	return RowOf(Row) ? Row : NAME_None;
}

int32 ACaveOddity::PopFromBag(UWorld* World, const FInventoryItemData& Item, const FVector& Where, const FVector& Toss)
{
	const FName Row = BagRow(Item);
	int32 Out = 0;
	for (int32 i = 0; !Row.IsNone() && i < FMath::Clamp(Item.Quantity, 1, MostAtOnce); ++i)
	{
		// one after the other out of the bag: the later ones a little slower, so that they do not lie in each other
		if (ACaveOddity* Find = Pop(World, Row, Where + FVector(0.0, 0.0, 12.0 * (i % 4)), Toss * (1.0 - 0.12 * (i % 6))))
		{
			Find->SetWear(OddLocal::WearOf(Item));
			++Out;
		}
	}
	return Out;
}

void ACaveOddity::HandleStow(ACH_Prisoner* Prisoner)
{
	// Who: the caller is the prisoner's own component. How far: only what is in his own hands. How often: NextUse of the find, and it is
	// gone from the hands afterwards.
	ACaveOddity* O = Prisoner && Prisoner->HasAuthority() ? CarriedBy(Prisoner) : nullptr;
	const double Now = O ? O->GetWorld()->GetTimeSeconds() : 0.0;
	if (O && Now >= O->NextUse && O->FitsBack() && OddLocal::CanHold(Prisoner)) // G-198: the big fish goes onto his back
	{
		O->NextUse = Now + 0.3;
		O->HangOnBack(Prisoner);
		return;
	}
	if (!O || Now < O->NextUse || O->IsGoodsPiece() || O->IsJunk() || !OddLocal::CanHold(Prisoner))
	{
		return;
	}
	O->NextUse = Now + 0.3;
	if (!O->IsLoot() && !FitsBag(O->Info))
	{
		OddLocal::Tell(Prisoner, FString::Printf(TEXT("%s çantaya sığmaz."), *O->Info.DisplayName), ENotifySeverity::Warning);
		return;
	}
	O->Pocket(Prisoner); // can destroy it. Nothing of O after this
}
