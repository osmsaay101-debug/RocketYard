#include "WorkStations/CornPull.h"

const FCornPullRow& FCornPullRow::Get()
{
	static TWeakObjectPtr<const UDataTable> Kept;
	static bool bMissing = false; // asked for every frame of a pull: a table that is not there is looked for once
	if (!Kept.IsValid() && !bMissing)
	{
		Kept = LoadObject<UDataTable>(nullptr, TEXT("/Game/Data/DT_CornPull.DT_CornPull"));
		bMissing = !Kept.IsValid();
	}
	const UDataTable* Table = Kept.Get();
	const FCornPullRow* Row = Table && Table->GetRowStruct() == StaticStruct() ? Table->FindRow<FCornPullRow>(TEXT("Default"), TEXT("CornPull"), false) : nullptr;
	static const FCornPullRow Built;
	return Row ? *Row : Built;
}

void FRYCobPull::Begin(float InSlack)
{
	*this = FRYCobPull();
	Slack = InSlack;
}

void FRYCobPull::Tug(float HowFar)
{
	if (!bHolding)
	{
		return;
	}
	Far = FMath::Clamp(FMath::Max(Far, HowFar), 0.f, 1.f);
	if (Far >= 1.f && FullAt < 0.f)
	{
		FullAt = Held;
	}
}

ERYCobPull FRYCobPull::Step(const FCornPullRow& Rules, float DeltaSeconds)
{
	Held += DeltaSeconds;
	if (FullAt >= 0.f)
	{
		return Held < Rules.MinSeconds ? ERYCobPull::Holding : FullAt + Slack >= Rules.QuietSeconds ? ERYCobPull::Quiet : ERYCobPull::Yanked;
	}
	if (!bHolding)
	{
		return ERYCobPull::LetGo;
	}
	return Held >= Rules.StillSeconds ? ERYCobPull::Quiet : ERYCobPull::Holding;
}

float FRYCobPull::GetLean(const FCornPullRow& Rules) const
{
	return FMath::Max(Far, 0.75f * FMath::Clamp(Held / FMath::Max(0.1f, Rules.StillSeconds), 0.f, 1.f));
}

float FRYCobPull::Effort(const FCornPullRow& Rules, float Down, float Side)
{
	return (FMath::Max(0.f, Down) + FMath::Abs(Side) * Rules.SideShare) / FMath::Max(1.f, Rules.PullDegrees);
}

// G-341 ---------------------------------------------------------------------------------------------------------------

void FRYMoleTug::Begin(const FCornPullRow& Rules, int32 Seed, float InSlack)
{
	*this = FRYMoleTug();
	Dice.Initialize(Seed);
	Rope = Rules.TugStart;
	Slack = InSlack;
	Beat = ERYTugBeat::Heave;
	BeatLasts = Rules.HeaveMin;
}

void FRYMoleTug::Pull(const FCornPullRow& Rules, float Degrees)
{
	const float Counts = FMath::Clamp(Degrees, 0.f, Budget);
	Budget -= Counts;
	if (Beat != ERYTugBeat::Heave)
	{
		Rope += Counts / FMath::Max(1.f, Rules.TugDegrees);
	}
	else if (InBeat > 0.2f + Slack) // so long nobody can have seen it yet
	{
		Rope -= Counts / FMath::Max(1.f, Rules.TugSlipDegrees);
	}
}

ERYTugEnd FRYMoleTug::Step(const FCornPullRow& Rules, float DeltaSeconds)
{
	if (Rope >= 1.f)
	{
		return ERYTugEnd::Won;
	}
	Budget = FMath::Min(Budget + Rules.TugRate * DeltaSeconds, 0.35f * Rules.TugRate); // his word comes in lumps
	Rope -= DeltaSeconds * (Beat == ERYTugBeat::Heave ? Rules.HeaveDrift : Rules.RestDrift);
	if (Rope <= 0.f)
	{
		return ERYTugEnd::Lost;
	}
	if ((InBeat += DeltaSeconds) >= BeatLasts)
	{
		InBeat = 0.f;
		switch (Beat)
		{
		case ERYTugBeat::Rest:
			Beat = ERYTugBeat::Warn;
			BeatLasts = Rules.WarnSeconds;
			break;
		case ERYTugBeat::Warn:
			Beat = ERYTugBeat::Heave;
			BeatLasts = Dice.FRandRange(Rules.HeaveMin, Rules.HeaveMax);
			break;
		default:
			Beat = ERYTugBeat::Rest;
			BeatLasts = Dice.FRandRange(Rules.RestMin, Rules.RestMax);
			break;
		}
	}
	return ERYTugEnd::Going;
}
