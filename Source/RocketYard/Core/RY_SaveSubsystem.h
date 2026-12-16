#pragma once

#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "Core/RY_PersistTypes.h"
#include "RY_SaveSubsystem.generated.h"

class URY_SaveGame;

/**
 * F6-02: the one save slot of the island. The main menu (F6-05) asks it whether there is a save and what is in it,
 * and sets "load on next host" before hosting; the game mode loads the save when the island map opens.
 */
UCLASS()
class ROCKETYARD_API URY_SaveSubsystem : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	static const FString SlotName;

	/** The save subsystem of the game instance that owns WorldContextObject (Blueprint, Python) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Save", meta = (WorldContext = "WorldContextObject"))
	static URY_SaveSubsystem* GetSaveSubsystem(const UObject* WorldContextObject);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Save")
	bool HasSave() const;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Save")
	FRYSaveSummary GetSaveSummary() const;

	/** Menu: true before hosting = the island opens from the save instead of day 1 */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Save")
	void SetLoadOnNextHost(bool bLoad) { bLoadOnNextHost = bLoad; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Save")
	bool GetLoadOnNextHost() const { return bLoadOnNextHost; }

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Save")
	void DeleteSave();

	/** Game mode: reads the flag once (also true with -RYLoadSave on the command line) */
	bool ConsumeLoadOnNextHost();

	URY_SaveGame* LoadSave() const;
	bool WriteSave(URY_SaveGame* Save) const;

private:
	bool bLoadOnNextHost = false;
};
