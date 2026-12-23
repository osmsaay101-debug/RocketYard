#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "Core/RocketYardTypes.h"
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

	/** G-82: the upgrade screen with this tool chosen, the pieces of this level on its model */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|UIShot", meta = (WorldContext = "WorldContextObject"))
	static bool CaptureUpgradeScreen(UObject* WorldContextObject, int32 ToolIdx, int32 Level, const FString& OutDir, const FString& FileName);

	/** G-93: a screen in a chosen state: widgets shown or hidden and texts written by their names, notices up
	 *  ("2|text": severity and text; HUD only). ClassPath: a widget class, native or blueprint */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|UIShot", meta = (WorldContext = "WorldContextObject"))
	static bool CaptureWidgetState(UObject* WorldContextObject, const FString& ClassPath, const TArray<FName>& Show, const TArray<FName>& Hide,
		const TMap<FName, FString>& Texts, const TArray<FString>& Notices, const FString& OutDir, const FString& FileName);

	/** G-93: the hint panel of the tool jobs and stations with a made-up state */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|UIShot", meta = (WorldContext = "WorldContextObject"))
	static bool CaptureTactileHud(UObject* WorldContextObject, const FString& OutDir, const FString& FileName);

	/** G-96: three made-up saved games in this folder's own saves (true), or away with them (false), for the pictures of the menu */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|UIShot")
	static void SampleSaves(bool bWrite);

	/** G-88: the HUD after the server has sent these quotas */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|UIShot", meta = (WorldContext = "WorldContextObject"))
	static bool CaptureQuotas(UObject* WorldContextObject, TArray<FResourceQuotaEntry> Quotas, const FString& OutDir, const FString& FileName);
};
