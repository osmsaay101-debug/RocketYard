#include "WorkStations/FishFight.h"
#include "WorkStations/SeaCatch.h"

// =====================================================================================================================
// The numbers
// =====================================================================================================================

FName FFishFightRow::RowName(int32 Catch)
{
	return FRYSeaCatch::RowName(static_cast<ESeaCatchType>(FMath::Clamp(Catch, 0, static_cast<int32>(ESeaCatchType::Count) - 1)));
}

const FFishFightRow& FFishFightRow::Built(int32 Catch)
{
	// The mackerel is the struct itself; the same numbers stand in DT_FishFight.csv
	struct FRows
	{
		FFishFightRow Rows[4];
		FRows()
		{
			FFishFightRow& Snapper = Rows[1];
			Snapper.Pull = 1.f;
			Snapper.TireSeconds = 3.f;
			Snapper.DeepShare = 0.45f;
			Snapper.ReelSlack = 0.28f;
			Snapper.BiteMin = 2.3f;
			Snapper.BiteMax = 4.5f;

			// What does not live does not fight (G-177: it is pulled straight in), does not nibble, and is not lost at the edge
			for (int32 i = 2; i < 4; ++i)
			{
				FFishFightRow& Thing = Rows[i];
				Thing.Pull = i == 2 ? 0.35f : 0.25f;
				Thing.TireSeconds = i == 2 ? 1.2f : 0.9f;
				Thing.TireLeak = 0.5f;
				Thing.DeepShare = i == 2 ? 0.7f : 0.3f; // a boot full of water sinks
				Thing.WakeStrength = 0.3f;
				Thing.ReelRest = i == 2 ? 0.25f : 0.3f;
				Thing.ReelRun = 0.08f;
				Thing.ReelSlack = 0.3f;
				Thing.RunOut = 0.02f;
				Thing.ShoreSeconds = 0.f;
				Thing.IdleSeconds = 180.f;
				Thing.NibbleChance = 0.f;
				Thing.bStraightReel = true;
			}
		}
	};
	static const FRows All;
	// G-163: the other kinds have their own numbers in the table only
	const ESeaCatchType Type = static_cast<ESeaCatchType>(Catch);
	return All.Rows[Catch >= 0 && Catch < 4 ? Catch : FRYSeaCatch::IsJunk(Type) ? 2 : Type == ESeaCatchType::HorseMackerel || Type == ESeaCatchType::Puffer ? 0 : 1];
}

const FFishFightRow& FFishFightRow::For(int32 Catch)
{
	static TWeakObjectPtr<const UDataTable> KeptTable;
	if (!KeptTable.IsValid())
	{
		KeptTable = LoadObject<UDataTable>(nullptr, TEXT("/Game/Data/DT_FishFight.DT_FishFight"));
	}
	const UDataTable* Table = KeptTable.Get();
	const FFishFightRow* Found = Table && Table->GetRowStruct() == StaticStruct() ? Table->FindRow<FFishFightRow>(RowName(Catch), TEXT("FishFight"), false) : nullptr;
	return Found ? *Found : Built(Catch);
}

// =====================================================================================================================
// The bite
// =====================================================================================================================

void FFishBitePlan::Roll(const FFishFightRow& Row, FRandomStream& Dice)
{
	BiteAt = Dice.FRandRange(Row.BiteMin, FMath::Max(Row.BiteMin, Row.BiteMax));
	Nibbles = 0;
	for (int32 i = 0; i < 2; ++i)
	{
		Nibbles += Dice.FRand() < Row.NibbleChance ? 1 : 0;
	}
	// The last one a good second before the bite, so that nobody pulls at the bite and is told it was a nibble
	float At = BiteAt - NibbleSeconds - Dice.FRandRange(0.8f, 1.3f);
	for (int32 i = Nibbles - 1; i >= 0; --i)
	{
		NibbleAt[i] = FMath::Max(0.4f, At);
		At -= NibbleSeconds + Dice.FRandRange(0.35f, 0.7f);
	}
	if (Nibbles == 2 && NibbleAt[1] - NibbleAt[0] < NibbleSeconds + 0.2f)
	{
		NibbleAt[0] = NibbleAt[1]; // no time for two
		Nibbles = 1;
	}
}

int32 FFishBitePlan::NibbleOn(float Time, float Slack) const
{
	for (int32 i = 0; i < Nibbles; ++i)
	{
		if (Time >= NibbleAt[i] && Time < NibbleAt[i] + NibbleSeconds + Slack)
		{
			return i + 1;
		}
	}
	return 0;
}

// =====================================================================================================================
// The fight
// =====================================================================================================================

void FFishFight::Reset(const FFishFightRow& InRow, const FFishRod& InRod)
{
	*this = FFishFight();
	Row = InRow;
	Rod = InRod;
	Phase = EFishPhase::Rest;
}

void FFishFight::Start(const FFishFightRow& InRow, const FFishRod& InRod, int32 Seed)
{
	Reset(InRow, InRod);
	bLeads = true;
	Dice.Initialize(Seed);
	Enter(EFishPhase::Rest, 0.8f); // a breath before the first run
}

void FFishFight::StartFollowing(const FFishFightRow& InRow, const FFishRod& InRod)
{
	Reset(InRow, InRod);
}

float FFishFight::CounterOf(EFishRun InRun, const FFishHands& Hands, const FFishFightRow& InRow, const FFishRod& InRod)
{
	const float Easier = FMath::Max(0.1f, InRod.Angle);
	switch (InRun)
	{
	case EFishRun::Left:
	case EFishRun::Right:
		if (FMath::Abs(Hands.Yaw) > 110.f)
		{
			return 0.f; // his back to the fish holds nothing
		}
		return FMath::Clamp(Hands.Yaw * (InRun == EFishRun::Left ? 1.f : -1.f) * Easier / FMath::Max(1.f, InRow.CounterDegrees), 0.f, 1.f);
	case EFishRun::Deep:
		return FMath::Clamp((Hands.Pitch - InRow.DeepFrom) * Easier / FMath::Max(1.f, InRow.DeepDegrees), 0.f, 1.f);
	default:
		return 1.f;
	}
}

void FFishFight::Step(float Seconds, const FFishHands& Hands, float Lag)
{
	Carry += FMath::Clamp(Seconds, 0.f, 0.25f); // after a hitch nobody is fought to death in one frame
	const int32 LagSteps = FMath::Clamp(FMath::RoundToInt(Lag / StepSeconds), 0, Kept - 2);
	while (Carry >= StepSeconds)
	{
		Carry -= StepSeconds;
		StepOnce(Hands, LagSteps);
	}
}

void FFishFight::StepOnce(const FFishHands& Hands, int32 LagSteps)
{
	if (Phase == EFishPhase::Done)
	{
		return;
	}
	++Now;
	PhaseSeconds += StepSeconds;
	SeenPast[Now % Kept] = { Phase, Run };
	Pitches[Now % Kept] = Hands.Pitch;

	if (Row.bStraightReel)
	{
		StepStraight(Hands);
	}
	else if (Phase == EFishPhase::Shore)
	{
		StepShore(Hands, LagSteps * StepSeconds);
	}
	else
	{
		StepLine(Hands, SeenPast[(Now - FMath::Min(LagSteps, Now - 1)) % Kept]);
		if (bLeads)
		{
			StepPhases(Hands);
		}
	}
	StepSwim();

	if (!bLeads)
	{
		const float Pay = FMath::Min(1.f, 6.f * StepSeconds);
		Off.Strength -= Off.Strength * Pay;
		Off.Tension -= Off.Tension * Pay;
		Off.Progress -= Off.Progress * Pay;
	}
	Past[Now % Kept] = True;
}

void FFishFight::StepLine(const FFishHands& Hands, const FSeen& Judged)
{
	const float Dt = StepSeconds;
	const bool bRuns = Judged.Phase == EFishPhase::Run;
	Counter = bRuns ? CounterOf(Judged.Run, Hands, Row, Rod) : 1.f;
	const float Reel = FMath::Max(0.1f, Rod.Reel);
	if (bRuns)
	{
		True.Strength -= Dt * FMath::Lerp(Row.TireLeak, 1.f, Counter) / FMath::Max(0.1f, Row.TireSeconds);
		if (Hands.bHeld)
		{
			True.Tension += Dt * Row.TensionRise * Row.Pull * (1.f - Row.RiseEased * Counter) / FMath::Max(0.1f, Rod.Line);
			True.Progress += Dt * Row.ReelRun * Reel * (0.25f + 0.75f * Counter);
		}
		else
		{
			True.Tension -= Dt * Row.TensionFall * (0.4f + 0.6f * Counter);
			True.Progress -= Dt * Row.RunOut * Row.Pull * (1.f - Counter);
		}
	}
	else if (Judged.Phase == EFishPhase::Slack)
	{
		True.Tension -= Dt * Row.TensionFall * 1.5f;
		True.Progress += Hands.bHeld ? Dt * Row.ReelSlack * Reel : 0.f;
	}
	else
	{
		True.Tension -= Dt * Row.TensionFall * (Hands.bHeld ? 0.5f : 1.f);
		True.Progress += Hands.bHeld ? Dt * Row.ReelRest * Reel : 0.f;
	}
	True.Strength = FMath::Clamp(True.Strength, 0.f, 1.f);
	// A copy never says it tore or is in: that is the server's word
	True.Tension = FMath::Clamp(True.Tension, 0.f, bLeads ? 1.f : 0.99f);
	True.Progress = FMath::Clamp(True.Progress, 0.f, 1.f);
	Worst = FMath::Max(Worst, True.Tension);
	Idle = Hands.bHeld ? 0.f : Idle + Dt;
}

void FFishFight::StepStraight(const FFishHands& Hands)
{
	Counter = 1.f;
	True.Tension = 0.f;
	True.Progress = FMath::Clamp(True.Progress + (Hands.bHeld ? StepSeconds * Row.ReelRest * FMath::Max(0.1f, Rod.Reel) : 0.f), 0.f, 1.f);
	Idle = Hands.bHeld ? 0.f : Idle + StepSeconds;
	if (!bLeads)
	{
		return; // a copy never says it is in: that is the server's word
	}
	if (True.Progress >= 1.f)
	{
		Finish(EFishEnd::Landed);
	}
	else if (Idle >= Row.IdleSeconds)
	{
		Finish(EFishEnd::GotOff);
	}
}

void FFishFight::StepShore(const FFishHands& Hands, float LagSeconds)
{
	++ShoreSteps;
	Counter = 1.f;
	True.Tension = FMath::Max(0.35f, True.Tension - StepSeconds * Row.TensionFall);
	ShoreHeld = Hands.bHeld ? ShoreHeld + StepSeconds : 0.f;
	if (!bLeads)
	{
		return;
	}
	// A quick look up: so many degrees over the lowest look of the last third of a second
	float Lowest = Hands.Pitch;
	for (int32 i = 1; i < FMath::Min(ShoreSteps, 20); ++i)
	{
		Lowest = FMath::Min(Lowest, Pitches[(Now - i) % Kept]);
	}
	if (Hands.Pitch - Lowest >= Row.HeaveDegrees || ShoreHeld >= Row.HoldSeconds)
	{
		Finish(EFishEnd::Landed);
	}
	else if (PhaseSeconds >= Row.ShoreSeconds + LagSeconds)
	{
		Finish(EFishEnd::GotOff);
	}
}

void FFishFight::StepPhases(const FFishHands& Hands)
{
	if (True.Tension >= 1.f)
	{
		Finish(EFishEnd::Snapped);
		return;
	}
	if (True.Progress >= 1.f)
	{
		if (Row.ShoreSeconds > 0.f)
		{
			Enter(EFishPhase::Shore, Row.ShoreSeconds);
		}
		else
		{
			Finish(EFishEnd::Landed);
		}
		return;
	}
	if (Idle >= Row.IdleSeconds || GetSeconds() >= Row.FightSeconds)
	{
		Finish(EFishEnd::GotOff);
		return;
	}
	if (True.Strength <= 0.f && Phase != EFishPhase::Slack)
	{
		Enter(EFishPhase::Slack, Row.SlackSeconds);
		return;
	}
	PhaseLeft -= StepSeconds;
	if (PhaseLeft > 0.f)
	{
		return;
	}
	switch (Phase)
	{
	case EFishPhase::Rest:
	{
		// Mostly somewhere else than last time
		EFishRun Next = Dice.FRand() < Row.DeepShare ? EFishRun::Deep : Side > 0.1f ? EFishRun::Left : Side < -0.1f ? EFishRun::Right
			: Dice.FRand() < 0.5f ? EFishRun::Left : EFishRun::Right;
		if (Next != EFishRun::Deep && Dice.FRand() < 0.25f)
		{
			Next = Next == EFishRun::Left ? EFishRun::Right : EFishRun::Left;
		}
		Enter(EFishPhase::Tell, Row.TellSeconds, Next);
		break;
	}
	case EFishPhase::Tell:
		Enter(EFishPhase::Run, Dice.FRandRange(Row.RunMin, Row.RunMax), Run);
		break;
	case EFishPhase::Slack:
		True.Strength = Row.WakeStrength;
		Enter(EFishPhase::Rest, 0.4f); // it wakes with a start
		break;
	default:
		Enter(EFishPhase::Rest, Dice.FRandRange(Row.RestMin, Row.RestMax));
		break;
	}
}

void FFishFight::StepSwim()
{
	const float Dt = StepSeconds;
	const float Way = Run == EFishRun::Left ? -1.f : Run == EFishRun::Right ? 1.f : 0.f;
	const bool bRuns = Phase == EFishPhase::Run;
	// The tell already leans to that side
	const float WantPull = Way * Row.Pull * (bRuns ? 1.f : Phase == EFishPhase::Tell ? 0.45f : 0.f);
	Pull = FMath::FInterpConstantTo(Pull, WantPull, Dt, 3.f);
	const float Drift = bRuns ? 0.75f : 0.3f;
	Side = FMath::FInterpConstantTo(Side, bRuns && Way != 0.f ? Way : 0.f, Dt, (Way != 0.f || !bRuns ? Drift : 0.3f) * FMath::Clamp(0.3f + Row.Pull, 0.f, 1.f));
	Depth = FMath::FInterpConstantTo(Depth, bRuns && Run == EFishRun::Deep ? 1.f : 0.f, Dt, bRuns ? 2.f : 1.4f);
}

void FFishFight::Enter(EFishPhase NewPhase, float Seconds, EFishRun NewRun)
{
	Phase = NewPhase;
	Run = NewRun;
	++Serial;
	PhaseSeconds = 0.f;
	PhaseLeft = Seconds;
	ShoreHeld = 0.f;
	ShoreSteps = 0;
}

void FFishFight::Finish(EFishEnd How)
{
	End = How;
	Enter(EFishPhase::Done, 0.f);
}

void FFishFight::Land()
{
	if (bLeads && Phase != EFishPhase::Done)
	{
		Finish(EFishEnd::Landed);
	}
}

void FFishFight::Force(EFishRun InRun, float Seconds)
{
	if (bLeads && !Row.bStraightReel && Phase != EFishPhase::Done && Phase != EFishPhase::Shore)
	{
		Enter(InRun == EFishRun::None ? EFishPhase::Rest : EFishPhase::Run, Seconds, InRun);
	}
}

FFishFightState FFishFight::GetState() const
{
	FFishFightState Out;
	Out.Phase = Phase;
	Out.Run = Run;
	Out.Serial = Serial;
	Out.Strength = static_cast<uint8>(FMath::RoundToInt(True.Strength * 255.f));
	Out.Tension = static_cast<uint8>(FMath::RoundToInt(True.Tension * 255.f));
	Out.Progress = static_cast<uint16>(FMath::RoundToInt(True.Progress * 65535.f));
	return Out;
}

void FFishFight::Follow(const FFishFightState& Server, float Delay)
{
	if (bLeads)
	{
		return;
	}
	if (Server.Serial != Serial || Server.Phase != Phase)
	{
		Enter(Server.Phase, 0.f, Server.Run);
		Serial = Server.Serial;
	}
	// The server speaks of a moment this machine passed Delay ago: what was wrong then is wrong now. The rules take it at once,
	// the eye gets it little by little
	const int32 Back = FMath::Clamp(FMath::RoundToInt(Delay / StepSeconds), 0, FMath::Min(Now, Kept - 1));
	const FLine Then = Now > 0 ? Past[(Now - Back) % Kept] : True;
	const FLine Wrong = { Server.Strength / 255.f - Then.Strength, Server.Tension / 255.f - Then.Tension, Server.Progress / 65535.f - Then.Progress };
	auto Shift = [&Wrong](FLine& Line, float By)
	{
		Line.Strength += Wrong.Strength * By;
		Line.Tension += Wrong.Tension * By;
		Line.Progress += Wrong.Progress * By;
	};
	Shift(True, 1.f);
	Shift(Off, -1.f);
	for (FLine& Line : Past)
	{
		Shift(Line, 1.f);
	}
}

float FFishFight::GetShoreUsed() const
{
	return Phase == EFishPhase::Shore ? FMath::Clamp(PhaseSeconds / FMath::Max(0.1f, Row.ShoreSeconds), 0.f, 1.f) : 0.f;
}

float FFishFight::GetLift() const
{
	return Phase == EFishPhase::Shore ? FMath::Clamp(ShoreHeld / FMath::Max(0.1f, Row.HoldSeconds), 0.f, 1.f) : 0.f;
}
