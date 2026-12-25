// G-158 without starting the game: bots fish by the rules the server and the angler's machine run.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.FishFight; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Engine/DataTable.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Player/RYBentRod.h"
#include "WorkStations/FishFight.h"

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

	FTally Fish(int32 Catch, EPlay Play, const FFishRod& Rod = FFishRod())
	{
		FTally Out;
		for (int32 i = 0; i < FTally::Fights; ++i)
		{
			FFishFight Fight;
			Fight.Start(FFishFightRow::Built(Catch), Rod, 7919 * i + 13);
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
	const float Soonest[] = { 8.f, 12.f, 3.f, 3.f };
	const float Latest[] = { 12.f, 20.f, 9.f, 9.f };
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

	// the bite: nibbles are over well before it
	for (int32 Seed = 0; Seed < 200; ++Seed)
	{
		FRandomStream Dice(Seed);
		FFishBitePlan Plan;
		Plan.Roll(FFishFightRow::Built(Seed % 2), Dice);
		bool bGood = Plan.BiteAt > 1.f && Plan.NibbleOn(Plan.BiteAt, 0.5f) == 0;
		for (int32 i = 0; i < Plan.Nibbles; ++i)
		{
			bGood &= Plan.NibbleOn(Plan.NibbleAt[i] + 0.1f) == i + 1;
		}
		TestTrue(TEXT("Nibbles, then a pause, then the bite"), bGood);
	}

	// the table says what the code says without it
	FString Csv;
	if (TestTrue(TEXT("DT_FishFight.csv is there"), FFileHelper::LoadFileToString(Csv, *(FPaths::ProjectContentDir() / TEXT("Data/DT_FishFight.csv")))))
	{
		UDataTable* Table = NewObject<UDataTable>();
		Table->RowStruct = FFishFightRow::StaticStruct();
		TestEqual(TEXT("It reads without complaint"), Table->CreateTableFromCSVString(Csv).Num(), 0);
		for (int32 Catch = 0; Catch < 4; ++Catch)
		{
			const FFishFightRow* Row = Table->FindRow<FFishFightRow>(FFishFightRow::RowName(Catch), TEXT("FishFightTest"), false);
			TestTrue(TEXT("The same numbers"), Row && FFishFightRow::StaticStruct()->CompareScriptStruct(Row, &FFishFightRow::Built(Catch), 0));
		}
	}
	return true;
}

#endif
