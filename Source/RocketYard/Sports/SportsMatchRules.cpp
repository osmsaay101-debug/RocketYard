#include "Sports/SportsMatchRules.h"

const FSportsMatchRow& FSportsMatchRow::Get(ERYSport Sport)
{
	static TWeakObjectPtr<const UDataTable> Kept;
	if (!Kept.IsValid())
	{
		Kept = LoadObject<UDataTable>(nullptr, TEXT("/Game/Data/DT_SportsMatch.DT_SportsMatch"));
	}
	const UDataTable* Table = Kept.Get();
	const FSportsMatchRow* Row = Table && Table->GetRowStruct() == StaticStruct()
		? Table->FindRow<FSportsMatchRow>(Sport == ERYSport::Football ? TEXT("Football") : TEXT("Basketball"), TEXT("SportsMatch"), false) : nullptr;
	static const FSportsMatchRow Built;
	return Row && Row->Targets.Num() > 0 && Row->Minutes.Num() > 0 ? *Row : Built;
}

FRYMatchSetup FRYMatchCore::Clean(ERYSport Sport, FRYMatchSetup In, const FSportsMatchRow& Row)
{
	const int32 Most = FMath::Max(1, Row.MostPerTeam);
	In.Size[0] = static_cast<uint8>(FMath::Clamp<int32>(In.Size[0], 1, Most));
	In.Size[1] = static_cast<uint8>(FMath::Clamp<int32>(In.Size[1], 0, Most));
	if (In.Style >= ERYMatchStyle::Num || (Sport == ERYSport::Football && In.Style == ERYMatchStyle::Dunks))
	{
		In.Style = ERYMatchStyle::ToScore;
	}
	In.Target = static_cast<uint8>(FMath::Clamp<int32>(In.Target, 0, Row.Targets.Num() - 1));
	In.Minutes = static_cast<uint8>(FMath::Clamp<int32>(In.Minutes, 0, Row.Minutes.Num() - 1));
	return In;
}

void FRYMatchCore::Begin(ERYSport InSport, const FRYMatchSetup& InSetup, const FSportsMatchRow& Row)
{
	Sport = InSport;
	Setup = Clean(InSport, InSetup, Row);
	Score[0] = Score[1] = 0;
	Had = INDEX_NONE;
	bCleared = true;
	const bool bTimed = Setup.Style == ERYMatchStyle::ToTime;
	Target = bTimed ? 0 : Setup.Style == ERYMatchStyle::Golden ? 1 : Row.Targets[Setup.Target];
	Length = 60.f * (bTimed ? Row.Minutes[Setup.Minutes] : Row.LongestMinutes);
}

void FRYMatchCore::Holds(int32 Team, bool bBehindArc)
{
	if (Team != Had)
	{
		bCleared = Had == INDEX_NONE || IsAlone();
		Had = Team;
	}
	bCleared = bCleared || bBehindArc;
}

void FRYMatchCore::Give(int32 Team)
{
	Had = Team;
	bCleared = true;
}

int32 FRYMatchCore::Worth(ERYShot Shot, bool bBehindArc) const
{
	if (Setup.Style == ERYMatchStyle::Dunks)
	{
		return Shot == ERYShot::Dunk ? 2 : Shot == ERYShot::Layup ? 1 : 0;
	}
	return Shot == ERYShot::Throw && bBehindArc ? 3 : 2;
}

FRYMatchCore::EBasket FRYMatchCore::Basket(int32 Team, ERYShot Shot, bool bBehindArc, int32& OutPoints)
{
	OutPoints = 0;
	if (!bCleared && Team == Had)
	{
		return EBasket::NotCleared;
	}
	const int32 Points = Worth(Shot, bBehindArc);
	if (Points <= 0)
	{
		return EBasket::NotAtRing;
	}
	OutPoints = Points;
	Score[Team] += Points;
	return EBasket::Counts;
}

int32 FRYMatchCore::Goal(int32 Side)
{
	const int32 For = 1 - Side;
	++Score[For];
	return For;
}

bool FRYMatchCore::IsDecided(bool bTimeIsUp, int32& OutWinner) const
{
	OutWinner = Score[0] == Score[1] ? 2 : Score[0] > Score[1] ? 0 : 1;
	if (Target > 0 && FMath::Max(Score[0], Score[1]) >= Target)
	{
		return true;
	}
	// Level when the time is over: the next one decides. Alone there is nobody to beat
	return bTimeIsUp && (OutWinner != 2 || IsAlone() || Setup.Style != ERYMatchStyle::ToTime);
}
