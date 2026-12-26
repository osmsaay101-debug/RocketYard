#include "AI_And_Events/GuardTurn.h"
#include "AI_And_Events/GuardRules.h"

namespace GuardTurnLocal
{
	float Between(const FVector2D& Range, float Chance)
	{
		return static_cast<float>(FMath::Lerp(Range.X, Range.Y, static_cast<double>(FMath::Clamp(Chance, 0.f, 1.f))));
	}

	double Nearest(const FVector& At, TConstArrayView<FVector> People)
	{
		double Best = TNumericLimits<double>::Max();
		for (const FVector& P : People)
		{
			Best = FMath::Min(Best, FVector::Dist2D(At, P));
		}
		return Best;
	}
}

void FGuardTurn::Begin(EStep Next, float Seconds)
{
	LastSpent = Spent;
	Step = Next;
	Left = Seconds;
	Spent = 0.f;
}

bool FGuardTurn::Advance(float DeltaSeconds, bool bThere, EGuardBand Band, const FGuardRulesRow& Rules, float Chance)
{
	Spent += DeltaSeconds;
	if (Step == EStep::Duty)
	{
		return false;
	}
	Left -= DeltaSeconds;
	const bool bOver = Left <= 0.f;
	switch (Step)
	{
	case EStep::Going:
		if (bThere)
		{
			Begin(EStep::Looking, GuardTurnLocal::Between(Band >= EGuardBand::High ? Rules.ShadowSeconds : Rules.VisitSeconds, Chance));
			return true;
		}
		break;
	case EStep::Leaving:
		if (bThere || bOver)
		{
			Begin(EStep::Resting, GuardTurnLocal::Between(Rules.BreakSeconds, Chance));
			return true;
		}
		return false;
	case EStep::Resting:
		if (bOver)
		{
			Begin(EStep::Duty, 0.f);
			return true;
		}
		return false;
	default:
		break;
	}
	if (bOver) // the visit is over, or he cannot get there
	{
		Begin(EStep::Leaving, 60.f);
		return true;
	}
	return false;
}

float FGuardTricks::Take(EGuardTrick Kind, double Now, const FGuardRulesRow& Rules, float Chance)
{
	int32& Times = Worn[static_cast<int32>(Kind)];
	double& Since = Last[static_cast<int32>(Kind)];
	if (const int32 Forgotten = Times > 0 ? FMath::FloorToInt32((Now - Since) / FMath::Max(1.f, Rules.TrickForget)) : 0; Forgotten > 0)
	{
		Times = FMath::Max(0, Times - Forgotten);
		Since += Forgotten * static_cast<double>(FMath::Max(1.f, Rules.TrickForget));
	}
	const float Seconds = GuardTurnLocal::Between(Rules.TrickSeconds, Chance) * FMath::Pow(FMath::Clamp(Rules.TrickFade, 0.f, 1.f), static_cast<float>(Times));
	if (Seconds < Rules.TrickLeast)
	{
		return 0.f;
	}
	++Times;
	Since = Now;
	return Seconds;
}

int32 RYGuardTurn::PickStand(TConstArrayView<FVector> Places, const FVector& Here, const FVector& Aim, TConstArrayView<FVector> Others, double Wanted, int32 Not)
{
	const auto Flat = [](const FVector& P) { return FVector(P.X, P.Y, 0.0); };
	int32 Best = INDEX_NONE;
	double Least = TNumericLimits<double>::Max();
	for (int32 i = 0; i < Places.Num(); ++i)
	{
		const double Off = FVector::Dist2D(Places[i], Aim) - Wanted;
		// Too near is worse than too far: at that distance he would already search or breathe down his neck
		double Bad = Off < 0.0 ? -3.0 * Off : Off;
		Bad += 3.0 * FMath::Max(0.0, 0.7 * Wanted - GuardTurnLocal::Nearest(Places[i], Others));
		Bad += 3.0 * FMath::Max(0.0, 0.7 * Wanted - FMath::PointDistToSegment(Flat(Aim), Flat(Here), Flat(Places[i])));
		Bad += i == Not ? 400.0 : 0.0; // he strolls a little
		if (Bad < Least)
		{
			Least = Bad;
			Best = i;
		}
	}
	return Best;
}

int32 RYGuardTurn::PickArea(TConstArrayView<float> Suspicion, TConstArrayView<float> Since, TConstArrayView<bool> Closed)
{
	int32 Best = INDEX_NONE;
	float Most = -1.f;
	for (int32 i = 0; i < Suspicion.Num(); ++i)
	{
		// A place with somebody at 60 comes up as if nobody had been there for two and a half minutes longer
		const float Score = FMath::Min(Since[i], 1000.f) + (Suspicion[i] >= 0.f ? 10000.f + 2.5f * Suspicion[i] : 0.f);
		if (!Closed[i] && Score > Most)
		{
			Most = Score;
			Best = i;
		}
	}
	return Best;
}

int32 RYGuardTurn::PickRest(TConstArrayView<FVector> Places, const FVector& From, TConstArrayView<FVector> People, double Away)
{
	int32 Best = INDEX_NONE;
	double Shortest = TNumericLimits<double>::Max();
	int32 Lonely = INDEX_NONE;
	double Farthest = -1.0;
	for (int32 i = 0; i < Places.Num(); ++i)
	{
		const double Way = FVector::Dist2D(Places[i], From);
		const double Free = FMath::Min(Way, GuardTurnLocal::Nearest(Places[i], People));
		if (Free > Farthest)
		{
			Farthest = Free;
			Lonely = i;
		}
		if (Free >= Away && Way < Shortest)
		{
			Shortest = Way;
			Best = i;
		}
	}
	return Best != INDEX_NONE ? Best : Lonely;
}
