#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "Core/RocketYardTypes.h"
#include "Player/COMP_PrisonerWatch.h"
#include "RocketYardUIShot.generated.h"

class UUserWidget;

UCLASS()
class ROCKETYARD_API URocketYardUIShot : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI", meta = (WorldContext = "WorldContextObject"))
	static bool CaptureWidgetClassToPng(UObject* WorldContextObject, TSubclassOf<UUserWidget> WidgetClass, const FString& OutDir, const FString& FileName, int32 Width = 1920, int32 Height = 1080);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI", meta = (WorldContext = "WorldContextObject"))
	static int32 CaptureAllGameUIs(UObject* WorldContextObject, const FString& OutDir);

	/** G-152: the upgrade page with this tool chosen and made-up levels (UCOMP_PrisonerTools::Pick...), money and tools he does not own,
	 *  as a screen of this size shows it */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|UIShot", meta = (WorldContext = "WorldContextObject", AutoCreateRefTerm = "Levels,NotOwned"))
	static bool CaptureUpgradeScreen(UObject* WorldContextObject, int32 ToolIdx, const TArray<int32>& Levels, const TArray<int32>& NotOwned, int32 Money,
		const FString& OutDir, const FString& FileName, int32 Width = 1920, int32 Height = 1080);

	/** G-98: the trade window of this buyer (a BoatId, or None = the black market) with this pocket (ItemId, how many); Asked = the
	 *  price typed in, 0 = none. bBuying: the counter of the black market */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|UIShot", meta = (WorldContext = "WorldContextObject"))
	static bool CaptureTradeWindow(UObject* WorldContextObject, FName Buyer, bool bBuying, const TMap<FName, int32>& Pocket, FName Chosen, int32 Asked,
		const FString& OutDir, const FString& FileName);

	/** G-161: the character editor with one of its pages open, on a row of DT_AvatarPresets (none: the own look) */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|UIShot", meta = (WorldContext = "WorldContextObject"))
	static bool CaptureCharacterEditor(UObject* WorldContextObject, int32 Category, FName Preset, const FString& OutDir, const FString& FileName);

	/** G-93: a screen in a chosen state: widgets shown or hidden and texts written by their names, notices up
	 *  ("2|text": severity and text; HUD only). ClassPath: a widget class, native or blueprint. Width 1728 = the canvas of a 16:10 screen */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|UIShot", meta = (WorldContext = "WorldContextObject"))
	static bool CaptureWidgetState(UObject* WorldContextObject, const FString& ClassPath, const TArray<FName>& Show, const TArray<FName>& Hide,
		const TMap<FName, FString>& Texts, const TArray<FString>& Notices, const FString& OutDir, const FString& FileName, int32 Width = 1920);

	/** G-93: the hint panel of the tool jobs and stations with a made-up state */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|UIShot", meta = (WorldContext = "WorldContextObject"))
	static bool CaptureTactileHud(UObject* WorldContextObject, const FString& OutDir, const FString& FileName, int32 Which = 0);

	/** G-179: with made-up players: 0 the window before a basketball match, 1 while one goes on, 2 and 3 the line at the top of the screen */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|UIShot", meta = (WorldContext = "WorldContextObject"))
	static bool CaptureSports(UObject* WorldContextObject, int32 Which, const FString& OutDir, const FString& FileName);

	/** G-155: the guard's eye beside the energy bar in one state */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI", meta = (WorldContext = "WorldContextObject"))
	static bool CaptureGuardEye(UObject* WorldContextObject, float Suspicion, ERYWatched Watched, float Noise, const FString& OutDir, const FString& FileName);

	/** G-173: the end screen with so many made-up players, as a screen of this size shows it */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|UIShot", meta = (WorldContext = "WorldContextObject"))
	static bool CaptureMatchEnd(UObject* WorldContextObject, int32 Players, const FString& OutDir, const FString& FileName, int32 Width = 1920, int32 Height = 1080);

	/** G-96: three made-up saved games in this folder's own saves (true), or away with them (false), for the pictures of the menu */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|UIShot")
	static void SampleSaves(bool bWrite);

	/** G-88: the HUD after the server has sent these quotas */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|UIShot", meta = (WorldContext = "WorldContextObject"))
	static bool CaptureQuotas(UObject* WorldContextObject, TArray<FResourceQuotaEntry> Quotas, const FString& OutDir, const FString& FileName);
};
