#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/RocketYardTypes.h"
#include "RocketLaunchFXController.generated.h"

class UPointLightComponent;
class UStaticMeshComponent;
class UAudioComponent;
class USoundBase;
class UMaterialInterface;
class UStaticMesh;

UCLASS(Blueprintable)
class ROCKETYARD_API ARocketLaunchFXController : public AActor
{
	GENERATED_BODY()

public:
	ARocketLaunchFXController();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaTime) override;

	/** Call from Blueprint or C++ to start the 12s volcanic crater liftoff sequence! */
	UFUNCTION(BlueprintCallable, CallInEditor, Category = "RocketYard|LaunchFX")
	void TriggerRocketLaunch();

	/** Reset rocket & VFX back to the crater launch pad for re-testing */
	UFUNCTION(BlueprintCallable, CallInEditor, Category = "RocketYard|LaunchFX")
	void ResetRocket();

	UFUNCTION(BlueprintPure, Category = "RocketYard|LaunchFX")
	bool IsBoundToGameState() const { return bBoundToGameState; }

	/** Tick this in Details panel & hit Play (Alt+P) to watch the full Rocket Launch VFX immediately! */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|LaunchFX|Test")
	bool bTestLaunchOnBeginPlay = false;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|LaunchFX|Test")
	float TestLaunchDelaySeconds = 2.0f;

	/** Linked rocket actor on the crater pad (auto-finds RocketSilo_Rocket_Preview if unset) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|LaunchFX|Refs")
	TObjectPtr<AActor> TargetRocketActor;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|LaunchFX|Audio")
	TObjectPtr<USoundBase> LaunchRoarSound;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|LaunchFX|Audio")
	TObjectPtr<USoundBase> EveningSirenSound;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|LaunchFX|Visuals")
	TObjectPtr<UMaterialInterface> FlameInnerMaterial;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|LaunchFX|Visuals")
	TObjectPtr<UMaterialInterface> FlameOuterMaterial;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|LaunchFX|Visuals")
	TObjectPtr<UMaterialInterface> SmokeCloudMaterial;

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|LaunchFX")
	TObjectPtr<USceneComponent> RootScene;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|LaunchFX")
	TObjectPtr<UPointLightComponent> ThrusterGlowLight;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|LaunchFX")
	TObjectPtr<UStaticMeshComponent> FlameOuterCone;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|LaunchFX")
	TObjectPtr<UStaticMeshComponent> FlameInnerCone;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|LaunchFX")
	TObjectPtr<UAudioComponent> LaunchAudioComp;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|LaunchFX")
	TObjectPtr<UAudioComponent> SirenAudioComp;

private:
	UFUNCTION()
	void HandlePhaseChanged(EDayPhase NewPhase);

	void HandleGameStateSet(AGameStateBase* GameState);
	void TryBindGameState();

	void InitSmokePlumes();
	void UpdateSmokePlumes(float Elapsed);

	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> SmokePlumes;

	FVector InitialRocketLoc = FVector::ZeroVector;
	FRotator InitialRocketRot = FRotator::ZeroRotator;
	bool bHasInitialLoc = false;
	bool bIsLaunching = false;
	bool bBoundToGameState = false;
	float LaunchElapsed = 0.0f;
	float PendingTestDelay = -1.0f;
	FTimerHandle GameStateBindTimer;
};
