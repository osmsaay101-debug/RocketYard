#include "AI_And_Events/GuardWays.h"

namespace GuardWaysLocal
{
	/** The table, read once */
	struct FKnown
	{
		TWeakObjectPtr<const UDataTable> Table;
		TArray<FVector> Places;
		TArray<TArray<int32>> Ways;
		TArray<int32> Breaks;
		TArray<RYGuardWays::FArea> Areas;
	};

	const FKnown& Known()
	{
		static FKnown K;
		static bool bNone = false;
		if (bNone || K.Table.IsValid())
		{
			return K;
		}
		const UDataTable* Table = LoadObject<UDataTable>(nullptr, TEXT("/Game/Data/DT_GuardWays.DT_GuardWays"));
		bNone = !Table || Table->GetRowStruct() != FGuardPlaceRow::StaticStruct();
		if (bNone)
		{
			return K; // no table: they walk straight there, as before
		}
		K = FKnown();
		K.Table = Table;
		TMap<FName, int32> Index;
		TArray<const FGuardPlaceRow*> Rows;
		for (const TPair<FName, uint8*>& Pair : Table->GetRowMap())
		{
			const FGuardPlaceRow* Row = reinterpret_cast<const FGuardPlaceRow*>(Pair.Value);
			if (Row->Radius > 0.f)
			{
				K.Areas.Add({ Pair.Key, Row->Location, Row->Radius });
				continue;
			}
			Index.Add(Pair.Key, K.Places.Add(Row->Location));
			Rows.Add(Row);
			if (Row->bBreak)
			{
				K.Breaks.Add(K.Places.Num() - 1);
			}
		}
		K.Ways.SetNum(K.Places.Num());
		for (int32 i = 0; i < Rows.Num(); ++i)
		{
			for (const FName& Name : Rows[i]->Ways)
			{
				if (const int32* To = Index.Find(Name); To && *To != i)
				{
					K.Ways[i].AddUnique(*To);
					K.Ways[*To].AddUnique(i);
				}
			}
		}
		return K;
	}

	/** What it costs to walk beside the ways. A few steps are fine; farther off nobody has looked at the ground */
	double OffWay(double Off)
	{
		return 1.5 * Off + 3.5 * FMath::Max(0.0, Off - 800.0);
	}
	constexpr double Reach = 3500.0; // and nobody goes looking for a place that far off
}

TConstArrayView<FVector> RYGuardWays::Places()
{
	return GuardWaysLocal::Known().Places;
}

TConstArrayView<int32> RYGuardWays::WaysFrom(int32 Place)
{
	return GuardWaysLocal::Known().Ways.IsValidIndex(Place) ? TConstArrayView<int32>(GuardWaysLocal::Known().Ways[Place]) : TConstArrayView<int32>();
}

TConstArrayView<int32> RYGuardWays::Breaks()
{
	return GuardWaysLocal::Known().Breaks;
}

TConstArrayView<RYGuardWays::FArea> RYGuardWays::Areas()
{
	return GuardWaysLocal::Known().Areas;
}

int32 RYGuardWays::AreaAt(const FVector& Where)
{
	const TArray<FArea>& Areas = GuardWaysLocal::Known().Areas;
	int32 Best = INDEX_NONE;
	double Nearest = TNumericLimits<double>::Max();
	for (int32 i = 0; i < Areas.Num(); ++i)
	{
		const double Off = FVector::Dist2D(Areas[i].Middle, Where);
		if (Off < Areas[i].Radius && Off < Nearest && FMath::Abs(Areas[i].Middle.Z - Where.Z) < 500.0) // the mine is 8 m below its entrance
		{
			Nearest = Off;
			Best = i;
		}
	}
	return Best;
}

void RYGuardWays::FindWay(const FVector& From, const FVector& To, TArray<FVector>& Out)
{
	Out.Reset();
	const GuardWaysLocal::FKnown& K = GuardWaysLocal::Known();
	const int32 Num = K.Places.Num();
	constexpr double Never = TNumericLimits<double>::Max();
	TArray<double> Cost;
	TArray<int32> Before;
	TArray<bool> bDone;
	Cost.Init(Never, Num);
	Before.Init(INDEX_NONE, Num);
	bDone.Init(false, Num);
	for (int32 i = 0; i < Num; ++i)
	{
		const double Off = FVector::Dist2D(K.Places[i], From);
		if (Off < 50.0)
		{
			Cost.Init(Never, Num); // he stands at one of the places: along the ways from there, not across a rock to a nearer one (G-337)
			Cost[i] = 0.0;
			break;
		}
		Cost[i] = Off < GuardWaysLocal::Reach ? GuardWaysLocal::OffWay(Off) : Never;
	}
	for (int32 n = 0; n < Num; ++n)
	{
		int32 At = INDEX_NONE;
		for (int32 i = 0; i < Num; ++i)
		{
			At = !bDone[i] && Cost[i] < Never && (At == INDEX_NONE || Cost[i] < Cost[At]) ? i : At;
		}
		if (At == INDEX_NONE)
		{
			break;
		}
		bDone[At] = true;
		for (const int32 Next : K.Ways[At])
		{
			const double By = Cost[At] + FVector::Dist2D(K.Places[At], K.Places[Next]);
			if (!bDone[Next] && By < Cost[Next])
			{
				Cost[Next] = By;
				Before[Next] = At;
			}
		}
	}
	int32 Last = INDEX_NONE;
	double Least = Never;
	for (int32 i = 0; i < Num; ++i)
	{
		const double Off = FVector::Dist2D(K.Places[i], To);
		if (Cost[i] < Never && Off < 50.0)
		{
			Last = i; // he is sent to one of the places: all the way along the ways
			break;
		}
		if (Cost[i] < Never && Off < GuardWaysLocal::Reach && Cost[i] + GuardWaysLocal::OffWay(Off) < Least)
		{
			Least = Cost[i] + GuardWaysLocal::OffWay(Off);
			Last = i;
		}
	}
	for (; Last != INDEX_NONE; Last = Before[Last])
	{
		Out.Insert(K.Places[Last], 0);
	}
}
