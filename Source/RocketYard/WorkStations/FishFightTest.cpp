// G-158 without starting the game: bots fish by the rules the server and the angler's machine run. G-177: junk is pulled straight in,
// and how long every kind takes now and took before (the times stand in the log).
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.FishFight; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Engine/DataTable.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Player/RYBentRod.h"
#include "WorkStations/FishFight.h"
#include "WorkStations/SeaCatch.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYFishFightTest, "RocketYard.FishFight", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

namespace FishFightBots
{
	enum class EPlay : uint8
	{
		Careful, // sees it 0.3 s late, holds the rod the other way, reels only while it does not run
		Holds,   // the button down all the time, never moves the rod
		Hammers, // clicks as fast as he can, never moves the rod
		Idle
	};

	struct FAngler
	{
		EPlay Play = EPlay::Careful;
		FFishHands Hands;
		// what he sees comes to his hands late
		EFishPhase SeenPhase[128] = {};
		EFishRun SeenRun[128] = {};
		int32 Frame = 0;

		const FFishHands& Look(const FFishFight& Fight, float Dt)
		{
			SeenPhase[Frame % 128] = Fight.GetPhase();
			SeenRun[Frame % 128] = Fight.GetRun();
			const int32 Then = FMath::Max(0, Frame - FMath::RoundToInt(0.3f / Dt));
			++Frame;
			const EFishPhase Phase = SeenPhase[Then % 128];
			const EFishRun Run = SeenRun[Then % 128];

			float WantYaw = 0.f, WantPitch = -10.f;
			if (Play == EPlay::Careful)
			{
				WantYaw = Run == EFishRun::Left ? 30.f : Run == EFishRun::Right ? -30.f : 0.f;
				WantPitch = Run == EFishRun::Deep ? 14.f : Phase == EFishPhase::Shore ? 20.f : -10.f;
			}
			const float Turn = 160.f * Dt;
			Hands.Yaw += FMath::Clamp(WantYaw - Hands.Yaw, -Turn, Turn);
			Hands.Pitch += FMath::Clamp(WantPitch - Hands.Pitch, -Turn, Turn);

			const float Clicks = Frame * Dt * 6.f;
			Hands.bHeld = Play == EPlay::Careful ? Phase == EFishPhase::Rest || Phase == EFishPhase::Slack
				: Play == EPlay::Holds ? true
				: Play == EPlay::Hammers ? Clicks - FMath::FloorToFloat(Clicks) < 0.6f : false;
			return Hands;
		}
	};

	struct FTally
	{
		static constexpr int32 Fights = 200;
		int32 Landed = 0;
		int32 Snapped = 0;
		float Seconds = 0.f; // of a landed one, on average
	};

	FTally Fish(const FFishFightRow& Row, EPlay Play, const FFishRod& Rod = FFishRod())
	{
		FTally Out;
		for (int32 i = 0; i < FTally::Fights; ++i)
		{
			FFishFight Fight;
			Fight.Start(Row, Rod, 7919 * i + 13);
			FAngler Angler;
			Angler.Play = Play;
			for (int32 Step = 0; Step < 60 * 300 && Fight.GetEnd() == EFishEnd::None; ++Step)
			{
				Fight.Step(1.f / 60.f, Angler.Look(Fight, 1.f / 60.f));
			}
			Out.Snapped += Fight.GetEnd() == EFishEnd::Snapped ? 1 : 0;
			if (Fight.GetEnd() == EFishEnd::Landed)
			{
				++Out.Landed;
				Out.Seconds += Fight.GetSeconds();
			}
		}
		Out.Seconds /= FMath::Max(1, Out.Landed);
		return Out;
	}

	FTally Fish(int32 Catch, EPlay Play, const FFishRod& Rod = FFishRod())
	{
		return Fish(FFishFightRow::Built(Catch), Play, Rod);
	}

	/** What DT_FishFight had before G-177 made it shorter, from the easiest to the hardest, then the junk; everything else is as it was */
	struct FBefore
	{
		ESeaCatchType Type;
		float TireSeconds, ReelRest, ReelRun, ReelSlack, BiteMin, BiteMax;

		FFishFightRow Of(const FFishFightRow& Now) const
		{
			FFishFightRow Row = Now;
			Row.TireSeconds = TireSeconds;
			Row.ReelRest = ReelRest;
			Row.ReelRun = ReelRun;
			Row.ReelSlack = ReelSlack;
			Row.BiteMin = BiteMin;
			Row.BiteMax = BiteMax;
			Row.bStraightReel = false;
			return Row;
		}
	};
	const FBefore Before[] = {
		{ ESeaCatchType::HorseMackerel, 1.7f, 0.075f, 0.03f, 0.3f, 2.2f, 4.6f },
		{ ESeaCatchType::Mackerel, 2.4f, 0.075f, 0.03f, 0.3f, 2.6f, 5.4f },
		{ ESeaCatchType::Puffer, 2.6f, 0.06f, 0.03f, 0.3f, 3.f, 6.f },
		{ ESeaCatchType::Mullet, 3.2f, 0.075f, 0.03f, 0.3f, 2.6f, 5.4f },
		{ ESeaCatchType::Snapper, 4.f, 0.075f, 0.03f, 0.24f, 3.f, 6.f },
		{ ESeaCatchType::SeaBass, 4.4f, 0.075f, 0.03f, 0.24f, 3.f, 6.f },
		{ ESeaCatchType::Tuna, 5.4f, 0.075f, 0.03f, 0.2f, 3.4f, 6.4f },
		{ ESeaCatchType::Shark, 5.6f, 0.075f, 0.03f, 0.2f, 3.4f, 6.4f },
		{ ESeaCatchType::Soap, 0.8f, 0.12f, 0.08f, 0.3f, 2.6f, 5.4f },
		{ ESeaCatchType::Sock, 0.8f, 0.12f, 0.08f, 0.3f, 2.6f, 5.4f },
		{ ESeaCatchType::Dentures, 0.9f, 0.12f, 0.08f, 0.3f, 2.6f, 5.4f },
		{ ESeaCatchType::Undies, 1.2f, 0.12f, 0.08f, 0.3f, 2.6f, 5.4f },
		{ ESeaCatchType::YellowBoot, 1.2f, 0.12f, 0.08f, 0.3f, 2.6f, 5.4f },
		{ ESeaCatchType::SwimRing, 1.2f, 0.12f, 0.08f, 0.3f, 2.6f, 5.4f },
		{ ESeaCatchType::SeaMine, 1.2f, 0.08f, 0.08f, 0.3f, 2.6f, 5.4f },
		{ ESeaCatchType::DiverHelmet, 1.2f, 0.09f, 0.08f, 0.3f, 2.6f, 5.4f }
	};

	/** The table as it stands in the repository, not as somebody's editor last read it in */
	UDataTable* ReadTable(FAutomationTestBase& Test)
	{
		UDataTable* Table = NewObject<UDataTable>();
		Table->RowStruct = FFishFightRow::StaticStruct();
		FString Csv;
		if (Test.TestTrue(TEXT("DT_FishFight.csv is there"), FFileHelper::LoadFileToString(Csv, *(FPaths::ProjectContentDir() / TEXT("Data/DT_FishFight.csv")))))
		{
			Test.TestEqual(TEXT("It reads without complaint"), Table->CreateTableFromCSVString(Csv).Num(), 0);
		}
		return Table;
	}

	/** One thing on the hook, whatever the hands do: it only ever rests, straight on its way in. False = it did something else */
	bool ComesStraight(const FFishFightRow& Row, EPlay Play, int32 Seed, float& OutSeconds)
	{
		FFishFight Fight;
		Fight.Start(Row, FFishRod(), Seed);
		Fight.Force(EFishRun::Right, 5.f); // not even a test makes it run
		FAngler Angler;
		Angler.Play = Play;
		bool bGood = true;
		float Way = 0.f;
		for (int32 Step = 0; Step < 60 * 60 && Fight.GetEnd() == EFishEnd::None; ++Step)
		{
			FFishHands Hands = Angler.Look(Fight, 1.f / 60.f);
			Hands.Yaw = 80.f * FMath::Sin(Step * 0.05f + Seed); // he waves the rod about: it does not care
			Fight.Step(1.f / 60.f, Hands);
			const bool bIn = Fight.GetEnd() == EFishEnd::Landed;
			bGood &= bIn || (Fight.GetEnd() == EFishEnd::None && Fight.GetPhase() == EFishPhase::Rest);
			bGood &= Fight.GetRun() == EFishRun::None && Fight.GetTension() == 0.f && Fight.GetSide() == 0.f && Fight.GetDepth() == 0.f && Fight.GetPull() == 0.f;
			bGood &= Fight.GetProgress() >= Way && (Hands.bHeld || Fight.GetProgress() == Way); // it neither slips back nor comes by itself
			Way = Fight.GetProgress();
		}
		OutSeconds = Fight.GetSeconds();
		return bGood && Fight.GetEnd() == EFishEnd::Landed;
	}

	struct FCopies
	{
		EFishEnd End = EFishEnd::None;
		float WorstTension = 0.f;
		float WorstProgress = 0.f;
	};

	/** A guest fishes: his machine at 144 frames, the server at 60, OneWay seconds between them. The guest's hands and the server's
	 *  word travel; what the guest sees is held against what the server says of the same hands */
	FCopies FishFarAway(int32 Catch, EPlay Play, int32 Seed, float OneWay)
	{
		constexpr float Tick = 1.f / 720.f;
		constexpr int32 Kept = 512;
		const int32 Way = FMath::RoundToInt(OneWay / Tick);
		FFishHands HandsAt[Kept];
		FFishFightState WordAt[Kept];
		float TensionAt[Kept] = {}, ProgressAt[Kept] = {};
		int32 Told = -1;

		FFishFight Server, Guest;
		Server.Start(FFishFightRow::Built(Catch), FFishRod(), Seed);
		Guest.StartFollowing(FFishFightRow::Built(Catch), FFishRod());
		FAngler Angler;
		Angler.Play = Play;
		FCopies Out;
		for (int32 t = 0; t < 720 * 120 && Server.GetEnd() == EFishEnd::None; ++t)
		{
			if (t % 5 == 0)
			{
				const int32 Sent = (t - Way) / 24 * 24; // the server speaks 30 times a second
				if (t >= Way && Sent != Told)
				{
					Told = Sent;
					Guest.Follow(WordAt[Sent % Kept], 2.f * OneWay + (t - Way - Sent) * Tick);
				}
				Guest.Step(5.f * Tick, Angler.Look(Guest, 5.f * Tick));
			}
			HandsAt[t % Kept] = Angler.Hands;
			TensionAt[t % Kept] = Guest.GetTension();
			ProgressAt[t % Kept] = Guest.GetProgress();
			if (t % 12 == 0)
			{
				Server.Step(12.f * Tick, t >= Way ? HandsAt[(t - Way) % Kept] : FFishHands(), 2.f * OneWay);
				if (t > 720 && Server.GetPhase() != EFishPhase::Shore && Server.GetPhase() != EFishPhase::Done)
				{
					Out.WorstTension = FMath::Max(Out.WorstTension, FMath::Abs(Server.GetTension() - TensionAt[(t - Way) % Kept]));
					Out.WorstProgress = FMath::Max(Out.WorstProgress, FMath::Abs(Server.GetProgress() - ProgressAt[(t - Way) % Kept]));
				}
			}
			WordAt[t % Kept] = Server.GetState();
		}
		Out.End = Server.GetEnd();
		return Out;
	}
}

bool FRYFishFightTest::RunTest(const FString& Parameters)
{
	using namespace FishFightBots;
	const TCHAR* Names[] = { TEXT("mackerel"), TEXT("snapper"), TEXT("boot"), TEXT("necklace") };
	const float Soonest[] = { 6.5f, 9.5f, 3.5f, 3.f };
	const float Latest[] = { 9.f, 13.5f, 4.5f, 4.f };
	FFishRod Best;
	Best.Reel = 1.72f;
	Best.Line = 1.48f;
	Best.Angle = 1.89f;

	for (int32 Catch = 0; Catch < 4; ++Catch)
	{
		const FTally Careful = Fish(Catch, EPlay::Careful);
		const FTally Holds = Fish(Catch, EPlay::Holds);
		const FTally Hammers = Fish(Catch, EPlay::Hammers);
		const FTally Idle = Fish(Catch, EPlay::Idle);
		const FTally WithBest = Fish(Catch, EPlay::Careful, Best);
		AddInfo(FString::Printf(TEXT("%s: careful %d of %d in %.1f s (best rod %.1f s); torn when holding on %d, when hammering %d"),
			Names[Catch], Careful.Landed, FTally::Fights, Careful.Seconds, WithBest.Seconds, Holds.Snapped, Hammers.Snapped));
		TestTrue(TEXT("A careful angler lands it"), Careful.Landed >= FTally::Fights * 95 / 100);
		TestTrue(TEXT("... in good time"), Careful.Seconds >= Soonest[Catch] && Careful.Seconds <= Latest[Catch]);
		TestTrue(TEXT("The best rod is quicker"), WithBest.Landed >= FTally::Fights * 95 / 100 && WithBest.Seconds < Careful.Seconds);
		TestEqual(TEXT("Nothing comes in by itself"), Idle.Landed, 0);
		if (Catch < 2)
		{
			TestTrue(TEXT("Holding on or hammering tears the line most of the time"), Holds.Snapped > FTally::Fights * 7 / 10 && Hammers.Snapped > FTally::Fights / 2);
		}
		else
		{
			TestTrue(TEXT("A thing comes in anyway"), Holds.Landed >= FTally::Fights * 95 / 100);
		}
	}

	// G-177: every kind of the table: what does not live comes straight in, the others are quicker than they were and still in the same order
	UDataTable* Table = ReadTable(*this);
	auto RowOf = [Table](ESeaCatchType Type) { return Table->FindRow<FFishFightRow>(FFishFightRow::RowName(static_cast<int32>(Type)), TEXT("FishFightTest"), false); };
	float LastNow = 0.f, LastThen = 0.f;
	for (const FBefore& Was : Before)
	{
		const FString Name = FFishFightRow::RowName(static_cast<int32>(Was.Type)).ToString();
		const FFishFightRow* Row = RowOf(Was.Type);
		if (!TestNotNull(*(Name + TEXT(" is in the table")), Row))
		{
			continue;
		}
		const FFishFightRow Old = Was.Of(*Row);
		const FTally Then = Fish(Old, EPlay::Careful);
		const FTally Now = Fish(*Row, EPlay::Careful);
		const FTally NowBest = Fish(*Row, EPlay::Careful, Best);
		const float Waits = 0.5f * (Row->BiteMin + Row->BiteMax), Waited = 0.5f * (Old.BiteMin + Old.BiteMax);
		AddInfo(FString::Printf(TEXT("%s: the fight %.1f s, was %.1f s (best rod %.1f s); the wait %.1f s on average, was %.1f s; torn when holding on %d of %d, was %d"),
			*Name, Now.Seconds, Then.Seconds, NowBest.Seconds, Waits, Waited, Fish(*Row, EPlay::Holds).Snapped, FTally::Fights, Fish(Old, EPlay::Holds).Snapped));
		TestTrue(*(Name + TEXT(": a careful angler lands it")), Now.Landed >= FTally::Fights * 95 / 100);
		TestTrue(*(Name + TEXT(": quicker than before, but still a fight")), Now.Seconds < Then.Seconds * 0.85f && Now.Seconds > Then.Seconds * 0.45f);
		TestTrue(*(Name + TEXT(": bites sooner")), Waits < Waited * 0.85f && Waits > Waited * 0.6f && Row->BiteMin >= 1.8f);
		TestTrue(*(Name + TEXT(": only junk comes straight in")), Row->bStraightReel == FRYSeaCatch::IsJunk(Was.Type));
		if (!FRYSeaCatch::IsJunk(Was.Type))
		{
			TestTrue(*(Name + TEXT(": harder than the one before it, as it was")), Now.Seconds > LastNow && Then.Seconds > LastThen);
			LastNow = Now.Seconds;
			LastThen = Then.Seconds;
			continue;
		}
		for (const EPlay Play : { EPlay::Holds, EPlay::Careful, EPlay::Hammers })
		{
			for (int32 Seed = 1; Seed <= 20; ++Seed)
			{
				float Seconds = 0.f;
				const bool bStraight = ComesStraight(*Row, Play, Seed, Seconds);
				TestTrue(*(Name + TEXT(": straight in, whatever the hands do")), bStraight);
				if (Play == EPlay::Holds)
				{
					TestTrue(*(Name + TEXT(": as long as the way is")), FMath::Abs(Seconds - 1.f / Row->ReelRest) < 0.1f);
				}
			}
		}
		// He puts the rod aside for a minute: it still hangs there, where it was
		FFishFight Fight;
		Fight.Start(*Row, FFishRod(), 5);
		FFishHands Hands;
		Hands.bHeld = true;
		for (int32 i = 0; i < 60; ++i) { Fight.Step(1.f / 60.f, Hands); }
		const float Way = Fight.GetProgress();
		Hands.bHeld = false;
		for (int32 i = 0; i < 60 * 60; ++i) { Fight.Step(1.f / 60.f, Hands); }
		TestTrue(*(Name + TEXT(": it does not get off")), Fight.GetEnd() == EFishEnd::None && Way > 0.1f && Fight.GetProgress() == Way);
	}
	for (int32 Seed = 1; Seed <= 6; ++Seed)
	{
		const FCopies Boot = FishFarAway(static_cast<int32>(ESeaCatchType::YellowBoot), Seed % 2 ? EPlay::Holds : EPlay::Hammers, Seed * 101, 0.06f);
		TestTrue(FString::Printf(TEXT("A guest pulls the boot straight in too (way in off by %.3f)"), Boot.WorstProgress),
			Boot.End == EFishEnd::Landed && Boot.WorstTension == 0.f && Boot.WorstProgress < 0.08f);
	}

	// which way the rod must go
	{
		const FFishFightRow& Row = FFishFightRow::Built(0);
		FFishHands Right, Up;
		Right.Yaw = 30.f;
		Right.Pitch = -10.f;
		Up.Pitch = 12.f;
		TestEqual(TEXT("It runs left, the rod goes right"), FFishFight::CounterOf(EFishRun::Left, Right, Row, FFishRod()), 1.f);
		TestEqual(TEXT("... not when it runs right"), FFishFight::CounterOf(EFishRun::Right, Right, Row, FFishRod()), 0.f);
		TestEqual(TEXT("It dives, the look goes up"), FFishFight::CounterOf(EFishRun::Deep, Up, Row, FFishRod()), 1.f);
		TestEqual(TEXT("... not to the side"), FFishFight::CounterOf(EFishRun::Deep, Right, Row, FFishRod()), 0.f);
	}

	// the guest's machine and the server
	for (int32 Seed = 1; Seed <= 12; ++Seed)
	{
		const FCopies Careful = FishFarAway(Seed % 2, EPlay::Careful, Seed * 101, 0.06f);
		const FCopies Holds = FishFarAway(Seed % 2, EPlay::Holds, Seed * 101, 0.06f);
		TestTrue(TEXT("A guest lands it too"), Careful.End == EFishEnd::Landed);
		TestTrue(TEXT("... and tears it too"), Holds.End == EFishEnd::Snapped);
		TestTrue(FString::Printf(TEXT("He sees what the server says (tension off by %.3f, way in by %.3f)"), Careful.WorstTension, Careful.WorstProgress),
			Careful.WorstTension < 0.12f && Careful.WorstProgress < 0.08f);
	}

	// the bent rod is as long as the straight one, and stiff where the hands and the reel are
	for (const float Load : { 0.f, 0.4f, 0.8f, 1.f })
	{
		FVector Tip, Tangent, Last = FVector::ZeroVector, AtReel = FVector::ZeroVector;
		URYBentRod::CurveFor(FVector2D(0.0, 1.0), Load, Tip, Tangent);
		double Long = 0.0;
		for (int32 i = 1; i <= 100; ++i)
		{
			const FVector At = FMath::CubicInterp(FVector::ZeroVector, FVector(0.0, 0.0, URYBentRod::Length), Tip, Tangent, i / 100.f);
			Long += FVector::Dist(Last, At);
			Last = At;
			AtReel = i == 28 ? At : AtReel;
		}
		TestTrue(FString::Printf(TEXT("Bent by %.1f it is %.1f cm long, the reel moved by %.1f"), Load, Long, AtReel.Y), FMath::Abs(Long - URYBentRod::Length) < 2.0 && AtReel.Y < 1.5);
	}

	// the bite: nibbles are over well before it, with the shortest wait too
	constexpr int32 Kinds = UE_ARRAY_COUNT(Before);
	for (int32 Seed = 0; Seed < 200 * Kinds; ++Seed)
	{
		FRandomStream Dice(Seed);
		FFishBitePlan Plan;
		const FFishFightRow* Row = RowOf(Before[Seed % Kinds].Type);
		Plan.Roll(Row ? *Row : FFishFightRow::Built(0), Dice);
		bool bGood = Plan.BiteAt > 1.f && Plan.NibbleOn(Plan.BiteAt, 0.5f) == 0;
		for (int32 i = 0; i < Plan.Nibbles; ++i)
		{
			bGood &= Plan.NibbleOn(Plan.NibbleAt[i] + 0.1f) == i + 1;
		}
		TestTrue(TEXT("Nibbles, then a pause, then the bite"), bGood);
	}

	// the table says what the code says without it, and the game reads the same table
	for (int32 Catch = 0; Catch < static_cast<int32>(ESeaCatchType::Count); ++Catch)
	{
		const FFishFightRow* Row = RowOf(static_cast<ESeaCatchType>(Catch));
		TestTrue(TEXT("The same numbers"), Row && (Catch >= 4 || FFishFightRow::StaticStruct()->CompareScriptStruct(Row, &FFishFightRow::Built(Catch), 0)));
		TestTrue(*(FFishFightRow::RowName(Catch).ToString() + TEXT(": DT_FishFight was filled from the CSV")), Row && FFishFightRow::StaticStruct()->CompareScriptStruct(Row, &FFishFightRow::For(Catch), 0));
		TestTrue(TEXT("Junk comes straight in without the table too"), FFishFightRow::Built(Catch).bStraightReel == FRYSeaCatch::IsJunk(static_cast<ESeaCatchType>(Catch)) || Catch == 3);
	}
	return true;
}

#endif
