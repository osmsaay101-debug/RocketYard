#include "Core/RY_SaveSubsystem.h"
#include "Core/RY_SaveGame.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/CommandLine.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"

const FString URY_SaveSubsystem::SlotName = TEXT("RocketYard_Island");

URY_SaveSubsystem* URY_SaveSubsystem::GetSaveSubsystem(const UObject* WorldContextObject)
{
	const UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContextObject, EGetWorldErrorMode::ReturnNull) : nullptr;
	const UGameInstance* GI = World ? World->GetGameInstance() : nullptr;
	return GI ? GI->GetSubsystem<URY_SaveSubsystem>() : nullptr;
}

bool URY_SaveSubsystem::HasSave() const
{
	return UGameplayStatics::DoesSaveGameExist(SlotName, 0);
}

URY_SaveGame* URY_SaveSubsystem::LoadSave() const
{
	if (!HasSave())
	{
		return nullptr;
	}
	URY_SaveGame* Save = Cast<URY_SaveGame>(UGameplayStatics::LoadGameFromSlot(SlotName, 0));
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
	return UGameplayStatics::SaveGameToSlot(Save, SlotName, 0);
}

FRYSaveSummary URY_SaveSubsystem::GetSaveSummary() const
{
	FRYSaveSummary Summary;
	if (const URY_SaveGame* Save = LoadSave())
	{
		Summary.bValid = true;
		Summary.Day = Save->Day;
		Summary.SharedVaultCoins = Save->SharedVaultCoins;
		Summary.RocketPartsBuilt = Save->RocketPartsBuilt;
		Summary.PlayerCount = Save->Players.Num();
		Summary.SavedAtText = Save->SavedAt.ToString(TEXT("%Y-%m-%d %H:%M"));
	}
	return Summary;
}

void URY_SaveSubsystem::DeleteSave()
{
	if (HasSave())
	{
		UGameplayStatics::DeleteGameInSlot(SlotName, 0);
	}
}

bool URY_SaveSubsystem::ConsumeLoadOnNextHost()
{
	const bool bLoad = bLoadOnNextHost || FParse::Param(FCommandLine::Get(), TEXT("RYLoadSave"));
	bLoadOnNextHost = false;
	return bLoad;
}
