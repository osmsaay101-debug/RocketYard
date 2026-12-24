#pragma once

// An empty island with the map's own game mode, for tests that run without starting the game. Its saves are files of their own.
#include "CoreMinimal.h"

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

namespace RYTestIsland
{
	struct FIsland
	{
		UGameInstance* Game = nullptr;
		UWorld* World = nullptr;
		AGM_PrisonIsland* GM = nullptr;
		AGS_IslandState* State = nullptr;

		FIsland(const TCHAR* Prefix, bool bLoad)
		{
			Game = NewObject<UGameInstance>(GEngine);
			Game->AddToRoot();
			Game->InitializeStandalone(FName(Prefix));
			World = Game->GetWorld();
			URY_SaveSubsystem* Saves = Game->GetSubsystem<URY_SaveSubsystem>();
			Saves->SetPrefix(Prefix); // the player's saves are never touched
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

	inline void Clean(const TCHAR* Prefix)
	{
		for (const TCHAR* End : { TEXT(""), TEXT("_1"), TEXT("_2"), TEXT("_3"), TEXT("_Direct") })
		{
			UGameplayStatics::DeleteGameInSlot(FString(Prefix) + End, 0);
		}
	}
}

#endif // WITH_DEV_AUTOMATION_TESTS
