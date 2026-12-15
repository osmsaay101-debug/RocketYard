#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "RYTestLibrary.generated.h"

/**
 * Helpers for the automated PIE tests in Tools/Tests (not used by gameplay).
 * Anything a Python test calls runs inside the editor's script guard, where Client RPCs run locally
 * on the server instead of being sent. CallLater runs the call on a later world tick, outside that
 * guard, so the test exercises the same network path as real input. Does nothing in Shipping builds.
 */
UCLASS()
class ROCKETYARD_API URYTestLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	/** Runs "FunctionName Arg1 Arg2 ..." on Target after DelaySeconds (0 = next tick). Object arguments are full path names. */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static void CallLater(UObject* Target, const FString& Command, float DelaySeconds = 0.f);

	/** Moves Target to Location (no sweep, so overlaps fire) after DelaySeconds (0 = next tick) */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static void MoveLater(AActor* Target, FVector Location, float DelaySeconds = 0.f);

private:
	static void RunLater(UWorld* World, float DelaySeconds, TFunction<void()>&& Fn);
};
