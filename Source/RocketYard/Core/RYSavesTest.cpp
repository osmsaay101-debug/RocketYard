// G-96 without starting the game: a new game never touches an older save, and each saved game goes on in its own file.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.Saves; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Core/RY_SaveGame.h"
#include "Core/RY_SaveSubsystem.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Escape/RocketSiteBase.h"
#include "Kismet/GameplayStatics.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYSavesTest, "RocketYard.Saves", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FRYSavesTest::RunTest(const FString& Parameters)
{
	const FString Prefix(TEXT("RYSavesTest")); // files of its own: the player's saves are never touched
	auto Clean = [&Prefix]
	{
		for (const TCHAR* End : { TEXT(""), TEXT("_1"), TEXT("_2"), TEXT("_3"), TEXT("_Direct") })
		{
			UGameplayStatics::DeleteGameInSlot(Prefix + End, 0);
		}
	};
	Clean();
	auto Open = [&Prefix]() // the game is started anew
	{
		URY_SaveSubsystem* Saves = NewObject<URY_SaveSubsystem>(NewObject<UGameInstance>(GEngine));
		Saves->SetPrefix(Prefix);
		return Saves;
	};
	int32 Minute = 0;
	auto Island = [&Minute](int32 Day)
	{
		URY_SaveGame* Save = NewObject<URY_SaveGame>();
		Save->Day = Day;
		Save->SavedAt = FDateTime(2026, 1, 1) + FTimespan::FromMinutes(++Minute);
		return Save;
	};
	auto Days = [](const URY_SaveSubsystem* Saves)
	{
		return FString::JoinBy(Saves->GetSaves(), TEXT(" "), [](const FRYSaveSummary& S) { return FString::FromInt(S.Day); });
	};

	URY_SaveSubsystem* Saves = Open();
	TestEqual(TEXT("no save, an empty list"), Saves->GetSaves().Num(), 0);

	// the one save of an older version of the game, on day 7
	UGameplayStatics::SaveGameToSlot(Island(7), Prefix, 0);
	TestEqual(TEXT("the older save is in the list"), Days(Saves), FString(TEXT("7")));

	Saves->StartNewGame();
	TestFalse(TEXT("a new game starts on day 1"), Saves->ConsumeLoadOnNextHost());
	TestFalse(TEXT("a new game has no save yet"), Saves->HasSave());
	Saves->WriteSave(Island(2));
	TestEqual(TEXT("the new game's save stands beside the older one, the newest first"), Days(Saves), FString(TEXT("2 7")));

	Saves = Open();
	Saves->StartNewGame();
	Saves->WriteSave(Island(3));
	TestEqual(TEXT("a second new game writes over neither"), Days(Saves), FString(TEXT("3 2 7")));

	Saves = Open();
	Saves->StartSavedGame(Prefix);
	TestTrue(TEXT("a saved game is loaded"), Saves->ConsumeLoadOnNextHost());
	TestFalse(TEXT("only once"), Saves->ConsumeLoadOnNextHost());
	const URY_SaveGame* Loaded = Saves->LoadSave();
	TestEqual(TEXT("it is the chosen one"), Loaded ? Loaded->Day : 0, 7);
	Saves->WriteSave(Island(8));
	TestEqual(TEXT("it goes on in its own file"), Days(Saves), FString(TEXT("8 3 2")));

	Saves->DeleteSave(); // the island was lost
	TestEqual(TEXT("a lost island takes only its own save along"), Days(Saves), FString(TEXT("3 2")));

	Saves = Open();
	Saves->WriteSave(Island(4)); // the map opened without the menu
	TestEqual(TEXT("a game without the menu writes over none of them"), Days(Saves), FString(TEXT("4 3 2")));

	// G-349: the menu throws one away
	TestTrue(TEXT("the chosen save is deleted"), Saves->DeleteSavedGame(Prefix + TEXT("_1")));
	TestEqual(TEXT("the others stay"), Days(Saves), FString(TEXT("4 3")));
	TestFalse(TEXT("deleting it twice does nothing"), Saves->DeleteSavedGame(Prefix + TEXT("_1")));
	TestFalse(TEXT("nothing that is no saved game of this game"), Saves->DeleteSavedGame(TEXT("RYSettings")));

	// G-218: a save of version 3 with five parts on and the sixth bought, one of version 1 with two of the five old stages done
	URY_SaveGame* Old = Island(5);
	Old->SaveVersion = 3;
	Old->RocketPartsBuilt = 5;
	Old->RocketPartsOwned = { ARocketSiteBase::GetPartAt(6) };
	Old->Upgrade();
	TestEqual(TEXT("version 3: the first five are on"), Old->RocketPartsMask, 31);
	TestTrue(TEXT("version 3: the sixth is still there"), Old->RocketPartsOwned.Num() == 1 && Old->RocketPartsOwned[0] == ARocketSiteBase::GetPartAt(6));
	Old = Island(5);
	Old->SaveVersion = 1;
	Old->RocketStage = static_cast<decltype(Old->RocketStage)>(2);
	Old->RocketPartsOwned = { FName(TEXT("FuelTanks")) };
	Old->Upgrade();
	TestEqual(TEXT("version 1: the first six are on"), Old->RocketPartsMask, 63);
	TestEqual(TEXT("version 1: the tanks are three parts now"), Old->RocketPartsOwned.Num(), 3);

	// G-268: the way to the rocket is open in an older save in which it was begun, and closed in every other
	TestTrue(TEXT("version 1: the rocket was begun, no stones before it"), Old->TunnelStones.Num() == 1 && Old->TunnelStones[0] == 0);
	Old = Island(5);
	Old->SaveVersion = 4;
	Old->Upgrade();
	TestEqual(TEXT("version 4 without a rocket: the stones lie there"), Old->TunnelStones.Num(), 0);
	Old = Island(5);
	Old->SaveVersion = 5;
	Old->RocketPartsBuilt = 1;
	Old->TunnelStones = { 3, 0, 1 };
	Old->Upgrade();
	TestTrue(TEXT("a save of today keeps its stones"), Old->TunnelStones == TArray<uint8>({ 3, 0, 1 }));

	Clean();
	TestEqual(TEXT("cleaned up"), Saves->GetSaves().Num(), 0);
	return true;
}

#endif
