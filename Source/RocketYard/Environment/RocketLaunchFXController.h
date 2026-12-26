#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/RocketYardTypes.h"
#include "RocketLaunchFXController.generated.h"

class ARocketSiteBase;
class UInstancedStaticMeshComponent;
class UPointLightComponent;
class UStaticMeshComponent;
struct FRYFlightState;
struct FRocketFlightRow;
class UAudioComponent;
class USoundBase;
class UMaterialInterface;
class UStaticMesh;

/**
 * Fire, smoke, light and sound of the scrap rocket's launch, and the prison's evening siren. Placed on the map, every machine has its own.
 * G-173: the flight itself is ARocketSiteBase's (RocketFlight.h). All of this is made of its time alone, the smoke too: a puff's place follows
 * from the moment it was blown out, so somebody who joins on the way sees the same trail.
 */
UCLASS(Blueprintable)
class ROCKETYARD_API ARocketLaunchFXController : public AActor
{
	GENERATED_BODY()

public:
	ARocketLaunchFXController();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaTime) override;

	/** For tests and the editor: the whole flight without a launch in the game (which starts it by itself) */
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

	/** G-53: what flies is ARocketSiteBase::GetRocketRoot: its origin is the middle of the pad's top */
	ARocketSiteBase* FindSite();
	void StartEffects();
	void StopEffects();

	// ---- G-173
	void UpdateFlames(const FRYFlightState& Flight, bool bRides);
	void UpdateSmoke(const FRYFlightState& Flight, const FRocketFlightRow& Set, const FVector& Eye, const FVector& EyeUp, bool bRides);
	void UpdateSound(const FRYFlightState& Flight, bool bRides);
	/** What the sun or the moon and the sky give to a thing of this machine's picture now */
	FLinearColor FindDaylight();

	/** One soft quad, facing the eye */
	struct FPuff
	{
		FVector At = FVector::ZeroVector;
		/** It is longer along this way (world) */
		FVector Along = FVector::ZeroVector;
		double Size = 0.0;
		double Long = 1.0;
		double Far = 0.0;
		float Roll = 0.f;
		float Opacity = 0.f;
		float Look = 0.f;
		float Age = 0.f;
		FLinearColor Colour = FLinearColor::Black;
	};
	TArray<FPuff> Puffs;
	TArray<FTransform> Places;
	TArray<float> Data;

	UPROPERTY(Transient)
	TObjectPtr<UInstancedStaticMeshComponent> SmokeQuads;
	UPROPERTY()
	TObjectPtr<UStaticMesh> SmokeQuad;
	UPROPERTY()
	TObjectPtr<UMaterialInterface> SmokeQuadMaterial;
	/** The roar is a 12 second sound that dies down: two voices take turns */
	UPROPERTY(Transient)
	TObjectPtr<UAudioComponent> SecondRoar;
	int32 RoarTurn = 0;

	TWeakObjectPtr<ARocketSiteBase> Site;
	TWeakObjectPtr<AActor> Atmosphere;
	double NextLook = 0.0;
	FVector LastRocket = FVector::ZeroVector;
	bool bFlightDone = false;
	bool bIsLaunching = false;
	bool bBoundToGameState = false;
	float LaunchElapsed = 0.0f;
	float PendingTestDelay = -1.0f;
	FTimerHandle GameStateBindTimer;
};
