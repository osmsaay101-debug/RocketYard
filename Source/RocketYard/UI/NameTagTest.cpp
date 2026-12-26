// G-170 without starting the game: how much of a name is there, and when somebody counts as speaking.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.NameTags; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Player/COMP_ProximityVoice.h"
#include "UI/NameTagRules.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYNameTagTest, "RocketYard.NameTags", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FRYNameTagTest::RunTest(const FString& Parameters)
{
	const FNameTagRulesRow Rules;
	TestEqual(TEXT("beside him: all of it"), Rules.FadeAt(0.f), 1.f);
	TestEqual(TEXT("12 m: still all of it"), Rules.FadeAt(1200.f), 1.f);
	TestEqual(TEXT("13 m: half of it"), Rules.FadeAt(1300.f), 0.5f, 0.01f);
	TestEqual(TEXT("14 m: nothing"), Rules.FadeAt(1400.f), 0.f);
	TestEqual(TEXT("far away: nothing"), Rules.FadeAt(9000.f), 0.f);
	float Last = 1.f;
	for (float Distance = 1200.f; Distance <= 1400.f; Distance += 10.f)
	{
		const float Now = Rules.FadeAt(Distance);
		TestTrue(TEXT("it only gets less on the way"), Now <= Last && Last - Now < 0.1f);
		Last = Now;
	}

	auto SecondsTo = [&Rules](float From, float To)
	{
		float Alpha = From, Seconds = 0.f;
		while (Alpha != To && Seconds < 5.f)
		{
			Alpha = Rules.Step(Alpha, To, 0.01f);
			Seconds += 0.01f;
		}
		return Seconds;
	};
	TestEqual(TEXT("it comes softly"), SecondsTo(0.f, 1.f), Rules.ShowSeconds, 0.03f);
	TestEqual(TEXT("and is gone quickly behind a wall"), SecondsTo(1.f, 0.f), Rules.HideSeconds, 0.03f);
	TestTrue(TEXT("a wall hides him in a third of a second at most"), Rules.LookEvery + Rules.HideSeconds <= 0.34f);

	TestEqual(TEXT("a short name stays as it is"), Rules.Fit(TEXT(" Taha ")), FString(TEXT("Taha")));
	TestEqual(TEXT("a long one is cut"), Rules.Fit(TEXT("Uzun isimli bir oyuncu daha")), FString(TEXT("Uzun isimli bir oyu…")));

	const FNameTagRulesRow& Table = FNameTagRulesRow::Get();
	TestTrue(TEXT("the table is in order"), Table.FadeFrom > 0.f && Table.GoneAt > Table.FadeFrom && Table.LookEvery > 0.f && Table.HideSeconds <= Table.ShowSeconds && Table.FontSize > 0);

	// a voice, looked at every 0.15 s
	FRYVoiceSense Sense;
	double Now = 100.0;
	auto Look = [&](float Level) { Now += 0.15; return Sense.Hear(Level, Now); };
	TestFalse(TEXT("silence"), Look(0.f) || Look(0.f) || Look(0.01f));
	TestTrue(TEXT("he speaks"), Look(0.3f));
	TestTrue(TEXT("a breath between two words"), Look(0.f) && Look(0.f));
	TestTrue(TEXT("and goes on"), Look(0.2f) && Look(0.25f));
	Look(0.25f);
	Look(0.25f);
	TestFalse(TEXT("a level that does not move is a stream that has ended"), Look(0.25f));
	Now += 5.0;
	TestFalse(TEXT("after a long while the first look only remembers"), Look(0.4f));
	TestTrue(TEXT("the second one hears him"), Look(0.5f));
	return true;
}

#endif
