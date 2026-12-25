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
