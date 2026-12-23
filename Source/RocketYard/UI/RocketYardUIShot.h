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

	/** G-88: the HUD after the server has sent these quotas */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|UIShot", meta = (WorldContext = "WorldContextObject"))
	static bool CaptureQuotas(UObject* WorldContextObject, TArray<FResourceQuotaEntry> Quotas, const FString& OutDir, const FString& FileName);
};
