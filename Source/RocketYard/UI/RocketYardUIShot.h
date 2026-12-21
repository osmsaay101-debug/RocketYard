#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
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
};
