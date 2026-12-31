#include "Core/RY_SaveSubsystem.h"
#include "Core/RY_SaveGame.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/CommandLine.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "PlatformFeatures.h"
#include "SaveGameSystem.h"

const FString URY_SaveSubsystem::SlotName = TEXT("RocketYard_Island");

URY_SaveSubsystem* URY_SaveSubsystem::GetSaveSubsystem(const UObject* WorldContextObject)
{
	const UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContextObject, EGetWorldErrorMode::ReturnNull) : nullptr;
	const UGameInstance* GI = World ? World->GetGameInstance() : nullptr;
	return GI ? GI->GetSubsystem<URY_SaveSubsystem>() : nullptr;
}

void URY_SaveSubsystem::SetPrefix(const FString& InPrefix)
{
	Prefix = InPrefix;
	ActiveSlot = Prefix + TEXT("_Direct");
}

TArray<FRYSaveSummary> URY_SaveSubsystem::ListSaves(const FString& InPrefix)
{
	TArray<FRYSaveSummary> Saves;
	TArray<FString> Names;
	if (ISaveGameSystem* Files = IPlatformFeaturesModule::Get().GetSaveGameSystem())
	{
		Files->GetSaveGameNames(Names, 0);
	}
	for (const FString& Name : Names)
	{
		if (IsSaveName(Name, InPrefix))
		{
			const FRYSaveSummary Summary = Summarize(Name);
			if (Summary.bValid)
			{
				Saves.Add(Summary);
			}
		}
	}
	Saves.Sort([](const FRYSaveSummary& A, const FRYSaveSummary& B) { return A.SavedAt > B.SavedAt; });
	return Saves;
}

void URY_SaveSubsystem::StartNewGame()
{
	// a file that is there but cannot be read (a newer version of the game wrote it) is not free either
	int32 Number = 1;
	do
	{
		ActiveSlot = FString::Printf(TEXT("%s_%d"), *Prefix, Number++);
	}
	while (UGameplayStatics::DoesSaveGameExist(ActiveSlot, 0));
	bLoadOnNextHost = false;
}

void URY_SaveSubsystem::StartSavedGame(const FString& Slot)
{
	ActiveSlot = Slot;
	bLoadOnNextHost = true;
}

bool URY_SaveSubsystem::HasSave() const
{
	return UGameplayStatics::DoesSaveGameExist(ActiveSlot, 0);
}

URY_SaveGame* URY_SaveSubsystem::ReadSlot(const FString& Slot)
{
	if (!UGameplayStatics::DoesSaveGameExist(Slot, 0))
	{
		return nullptr;
	}
	URY_SaveGame* Save = Cast<URY_SaveGame>(UGameplayStatics::LoadGameFromSlot(Slot, 0));
	if (Save && Save->SaveVersion > URY_SaveGame::CurrentVersion)
	{
		UE_LOG(LogTemp, Warning, TEXT("RY save: version %d is newer than this build (%d), not loaded"), Save->SaveVersion, URY_SaveGame::CurrentVersion);
		return nullptr;
	}
	if (Save)
	{
		Save->Upgrade();
	}
	return Save;
}

bool URY_SaveSubsystem::WriteSave(URY_SaveGame* Save) const
{
	if (!Save)
	{
		return false;
	}
	Save->SaveVersion = URY_SaveGame::CurrentVersion;
	return UGameplayStatics::SaveGameToSlot(Save, ActiveSlot, 0);
}

FRYSaveSummary URY_SaveSubsystem::Summarize(const FString& Slot)
{
	FRYSaveSummary Summary;
	if (const URY_SaveGame* Save = ReadSlot(Slot))
	{
		Summary.bValid = true;
		Summary.Slot = Slot;
		Summary.Day = Save->Day;
		Summary.SharedVaultCoins = Save->SharedVaultCoins;
		Summary.RocketPartsBuilt = Save->RocketPartsBuilt;
		Summary.PlayerCount = Save->Players.Num();
		Summary.SavedAt = Save->SavedAt;
		Summary.SavedAtText = Save->SavedAt.ToString(TEXT("%Y-%m-%d %H:%M"));
	}
	return Summary;
}

void URY_SaveSubsystem::DeleteSave()
{
	if (HasSave())
	{
		UGameplayStatics::DeleteGameInSlot(ActiveSlot, 0);
	}
}

bool URY_SaveSubsystem::DeleteSavedGame(const FString& Slot) const
{
	return IsSaveName(Slot, Prefix) && UGameplayStatics::DeleteGameInSlot(Slot, 0);
}

bool URY_SaveSubsystem::ConsumeLoadOnNextHost()
{
	const bool bLoad = bLoadOnNextHost || FParse::Param(FCommandLine::Get(), TEXT("RYLoadSave"));
	bLoadOnNextHost = false;
	return bLoad;
}
