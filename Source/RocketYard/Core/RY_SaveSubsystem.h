#pragma once

#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "Core/RY_PersistTypes.h"
#include "RY_SaveSubsystem.generated.h"

class URY_SaveGame;

/**
 * F6-02, G-96: the saved games of the island, one file each. The main menu lists them (GetSaves) and says before hosting which
 * one the game plays: StartNewGame takes a file nobody uses, so a new game never writes over an old one; StartSavedGame goes on
 * in the file it was read from. The game mode loads, writes and deletes only the file of the running game.
 */
UCLASS()
class ROCKETYARD_API URY_SaveSubsystem : public UGameInstanceSubsystem
{
	GENERATED_BODY()
	friend class FRYSavesTest;
	friend struct FRYTestIsland;

public:
	URY_SaveSubsystem() { SetPrefix(SlotName); }

	/** Every file begins with this. A file with just this name is the only save there was before G-96 */
	static const FString SlotName;

	/** The save subsystem of the game instance that owns WorldContextObject (Blueprint, Python) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Save", meta = (WorldContext = "WorldContextObject"))
	static URY_SaveSubsystem* GetSaveSubsystem(const UObject* WorldContextObject);

	/** Every saved game that can be read, the newest first. Reads the files: for opening a screen, not for every frame */
	static TArray<FRYSaveSummary> ListSaves(const FString& InPrefix = SlotName);
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Save")
	TArray<FRYSaveSummary> GetSaves() const { return ListSaves(Prefix); }

	/** Before hosting: day 1 in a file of its own; every other saved game stays */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Save")
	void StartNewGame();

	/** G-349: the menu throws one saved game away for good, the others stay. False if it is none of this game's or the file stays */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Save")
	bool DeleteSavedGame(const FString& Slot) const;

	/** Before hosting: goes on with this saved game (FRYSaveSummary::Slot) */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Save")
	void StartSavedGame(const FString& Slot);

	/** The running game has been saved */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Save")
	bool HasSave() const;

	/** What is in the running game's save */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Save")
	FRYSaveSummary GetSaveSummary() const { return Summarize(ActiveSlot); }

	/** true before hosting = the island opens from the running game's save instead of day 1 */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Save")
	void SetLoadOnNextHost(bool bLoad) { bLoadOnNextHost = bLoad; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Save")
	bool GetLoadOnNextHost() const { return bLoadOnNextHost; }

	/** The running game's save only */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Save")
	void DeleteSave();

	/** Game mode: reads the flag once (also true with -RYLoadSave on the command line) */
	bool ConsumeLoadOnNextHost();

	URY_SaveGame* LoadSave() const { return ReadSlot(ActiveSlot); }
	bool WriteSave(URY_SaveGame* Save) const;

private:
	static URY_SaveGame* ReadSlot(const FString& Slot);
	static bool IsSaveName(const FString& Name, const FString& InPrefix) { return Name == InPrefix || Name.StartsWith(InPrefix + TEXT("_")); }
	static FRYSaveSummary Summarize(const FString& Slot);
	void SetPrefix(const FString& InPrefix);

	FString Prefix;

	/** The file of the running game. A game that was not started from the menu (the map opened in the editor) has one of its own */
	FString ActiveSlot;

	bool bLoadOnNextHost = false;
};
