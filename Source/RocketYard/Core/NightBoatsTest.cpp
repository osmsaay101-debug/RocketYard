// G-107 without starting the game: which boats the real game mode picks for the night. The casino ship comes on a new island's
// second night and never stays away for more than three nights in a row; the black market keeps its own promise (G-02).
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.NightBoats; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Core/GM_PrisonIsland.h"
#include "Core/GS_IslandState.h"
#include "Core/RY_SaveGame.h"
#include "Core/RY_SaveSubsystem.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/WorldSettings.h"
#include "Kismet/GameplayStatics.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYNightBoatsTest, "RocketYard.NightBoats", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

namespace NightBoats
{
	const TCHAR* const Prefix = TEXT("RYNightBoatsTest"); // files of its own: the player's saves are never touched

	/** An empty island with the map's own game mode */
	struct FIsland
	{
		UGameInstance* Game = nullptr;
		UWorld* World = nullptr;
		AGM_PrisonIsland* GM = nullptr;
		AGS_IslandState* State = nullptr;

		FIsland(bool bLoad, TFunctionRef<void(URY_SaveSubsystem&)> UseOwnFiles)
		{
			Game = NewObject<UGameInstance>(GEngine);
			Game->AddToRoot();
			Game->InitializeStandalone(TEXT("RYNightBoatsWorld"));
			World = Game->GetWorld();
			URY_SaveSubsystem* Saves = Game->GetSubsystem<URY_SaveSubsystem>();
			UseOwnFiles(*Saves);
			Saves->SetLoadOnNextHost(bLoad);
			World->GetWorldSettings()->DefaultGameMode = LoadClass<AGameModeBase>(nullptr, TEXT("/Game/Blueprints/Core/BP_GM_PrisonIsland_MVP.BP_GM_PrisonIsland_MVP_C"));
			const FURL Url;
			World->SetGameMode(Url);
			World->InitializeActorsForPlay(Url);
			World->BeginPlay();
			GM = World->GetAuthGameMode<AGM_PrisonIsland>();
			State = World->GetGameState<AGS_IslandState>();
		}

		~FIsland()
		{
			World->EndPlay(EEndPlayReason::Quit);
			Game->Shutdown();
			GEngine->DestroyWorldContext(World);
			World->DestroyWorld(false);
			Game->RemoveFromRoot();
		}
	};

	void Clean()
	{
		for (const TCHAR* End : { TEXT(""), TEXT("_1"), TEXT("_2"), TEXT("_3"), TEXT("_Direct") })
		{
			UGameplayStatics::DeleteGameInSlot(FString(Prefix) + End, 0);
		}
	}
}

bool FRYNightBoatsTest::RunTest(const FString& Parameters)
{
	using namespace NightBoats;
	const FName Casino = AGS_IslandState::CasinoBoatId(), Market = AGS_IslandState::BlackMarketBoatId(), Club(TEXT("Dancer")), Hippie(TEXT("Stoner"));
	const auto OwnFiles = [](URY_SaveSubsystem& Saves) { Saves.SetPrefix(Prefix); };
	Clean();
	int32 SavedSince = INDEX_NONE;
	{
		FIsland Island(false, OwnFiles);
		if (!TestNotNull(TEXT("the game mode"), Island.GM) || !TestNotNull(TEXT("the island state"), Island.State))
		{
			return false;
		}

		// many new islands, their first five nights each
		int32 FirstWithMarket = 0, SecondWithCasino = 0;
		constexpr int32 Islands = 200;
		for (int32 i = 0; i < Islands; ++i)
		{
			const AGS_IslandState* Fresh = GetDefault<AGS_IslandState>();
			Island.State->NightsSinceBlackMarket = Fresh->NightsSinceBlackMarket;
			Island.State->NightsSinceCasino = Fresh->NightsSinceCasino;
			Island.GM->SelectNightBoat();
			FirstWithMarket += Island.State->IsBoatTonight(Market) ? 1 : 0;
			Island.GM->SelectNightBoat();
			SecondWithCasino += Island.State->IsBoatTonight(Casino) ? 1 : 0;
		}
		TestEqual(TEXT("the first night always has the black market"), FirstWithMarket, Islands);
		TestEqual(TEXT("the second night always has the casino ship"), SecondWithCasino, Islands);

		// one long game
		constexpr int32 Nights = 6000;
		int32 WithCasino = 0, WithClub = 0, Gap = 0, WorstGap = 0, MarketGap = 0, WorstMarketGap = 0, NotTwo = 0, Clash = 0, WithHippie = 0, NamedHippi = 0;
		for (int32 i = 0; i < Nights; ++i)
		{
			Island.GM->SelectNightBoat();
			const TArray<FName>& Ids = Island.State->ActiveNightBoatIds;
			const bool bCasino = Ids.Contains(Casino), bMarket = Ids.Contains(Market), bClub = Ids.Contains(Club);
			NotTwo += Ids.Num() == 2 && Ids[0] != Ids[1] ? 0 : 1;
			Clash += bCasino && (bMarket || bClub) ? 1 : 0;
			WithCasino += bCasino ? 1 : 0;
			WithClub += bClub ? 1 : 0;
			WithHippie += Ids.Contains(Hippie) ? 1 : 0;
			NamedHippi += Island.State->ActiveNightBoatName.ToString().Contains(TEXT("Hippi Teknesi")) ? 1 : 0;
			Gap = bCasino ? 0 : Gap + 1;
			WorstGap = FMath::Max(WorstGap, Gap);
			MarketGap = bMarket ? 0 : MarketGap + 1;
			WorstMarketGap = FMath::Max(WorstMarketGap, MarketGap);
		}
		AddInfo(FString::Printf(TEXT("casino on %.1f%% of nights, at most %d nights without; club on %.1f%%"),
			100.f * WithCasino / Nights, WorstGap, 100.f * WithClub / Nights));
		TestEqual(TEXT("two different boats every night"), NotTwo, 0);
		TestEqual(TEXT("the casino never comes with the black market or the club"), Clash, 0);
		TestTrue(TEXT("never more than three nights in a row without the casino"), WorstGap <= Island.GM->MaxNightsWithoutCasino + 1);
		TestTrue(TEXT("never two nights in a row without the black market"), WorstMarketGap <= Island.GM->MaxNightsWithoutBlackMarket);
		TestTrue(TEXT("the casino still comes only on some nights"), WithCasino > Nights / 4 && WithCasino < Nights / 2);
		TestTrue(TEXT("the club still comes"), WithClub > Nights * 15 / 100);

		TestTrue(TEXT("G-108: the hippie's boat comes, and by its new name"), WithHippie > 0 && NamedHippi == WithHippie);

		Island.State->NightsSinceCasino = SavedSince = 1;
		Island.State->NightsSinceBlackMarket = 0;
		TestTrue(TEXT("the island is saved"), Island.GM->SaveIslandNow());
	}
	{
		FIsland Again(true, OwnFiles);
		TestEqual(TEXT("the count goes on after loading"), Again.State ? Again.State->NightsSinceCasino : INDEX_NONE, SavedSince);
	}
	TestTrue(TEXT("a save from before this comes back with the casino's turn"), GetDefault<URY_SaveGame>()->NightsSinceCasino >= GetDefault<AGM_PrisonIsland>()->MaxNightsWithoutCasino);
	Clean();
	return true;
}

#endif
