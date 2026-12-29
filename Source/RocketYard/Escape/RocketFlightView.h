// Rocket Yard - G-173: what the player of this machine sees of the flight. Nothing of it is replicated.
#pragma once

#include "CoreMinimal.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraShakeBase.h"
#include "RocketFlightView.generated.h"

class ACH_Prisoner;
class AIslandAtmosphereController;
class APlayerController;
class ARocketSiteBase;
class ULightComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class USkyAtmosphereComponent;
class UStaticMesh;
class UStaticMeshComponent;
class UVolumetricCloudComponent;
struct FRYFlightState;
struct FRocketFlightRow;

/** The trembling of the motors: it goes on for as long as somebody holds it (UCameraShakeBase::ShakeScale), and it is small and slow enough
 *  not to make anybody sick */
UCLASS()
class ROCKETYARD_API URYRocketShakePattern : public UCameraShakePattern
{
	GENERATED_BODY()

private:
	float Elapsed = 0.f;

	virtual void GetShakePatternInfoImpl(FCameraShakeInfo& OutInfo) const override;
	virtual void StartShakePatternImpl(const FCameraShakePatternStartParams& Params) override;
	virtual void UpdateShakePatternImpl(const FCameraShakePatternUpdateParams& Params, FCameraShakePatternUpdateResult& OutResult) override;
	virtual bool IsFinishedImpl() const override { return false; }
};

UCLASS()
class ROCKETYARD_API URYRocketCameraShake : public UCameraShakeBase
{
	GENERATED_BODY()

public:
	URYRocketCameraShake(const FObjectInitializer& ObjectInitializer);
};

/**
 * One machine's view of the flight, from the ignition until the end screen covers it.
 * - A passenger sits and looks about in the cabin; soon after the lift-off his view goes out between the bars of the door to a place on
 *   the hull. From there he sees the island get smaller, then the horizon, and the sky turns black (only on his machine: the sky, the fog,
 *   the clouds, the stars and more sea are changed and put back at the end).
 * - Who stays behind looks up through his own eyes until the rocket has left the cave. Then he sees it from behind his own head if there is
 *   nothing in the way, else (in the cave, in a house, under water) from a free place round the crater.
 */
UCLASS(NotPlaceable, Transient)
class ROCKETYARD_API ARocketFlightView : public ACameraActor
{
	GENERATED_BODY()

public:
	ARocketFlightView();

	/** Every machine, when the motors are lit */
	static void Begin(ARocketSiteBase* InSite);

	virtual void Tick(float DeltaSeconds) override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

	/** The player of this machine sits in the rocket */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Flight")
	bool IsPassenger() const { return Part == EPart::Flies; }

	/** The view has left the player's own eyes */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Flight")
	bool HasView() const { return bHasView; }

protected:
	/** More sea for who sees it from high above: the island's own ends after 2 km. G-297: it bends down like the earth, and the air glows along its rim */
	UPROPERTY()
	TObjectPtr<UStaticMesh> SeaMesh;
	UPROPERTY()
	TObjectPtr<UMaterialInterface> SeaMaterial;
	UPROPERTY()
	TObjectPtr<UStaticMesh> HazeMesh;
	UPROPERTY()
	TObjectPtr<UMaterialInterface> HazeMaterial;
	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> FarSea;
	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> Haze;
	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> HazeLooks;

private:
	enum class EPart : uint8 { Unknown, Flies, Watches };

	void TickPassenger(APlayerController* PC, ACH_Prisoner* Me, const FRYFlightState& Flight, const FRocketFlightRow& Set, float DeltaSeconds);
	void TickWatcher(APlayerController* PC, ACH_Prisoner* Me, const FRYFlightState& Flight, const FRocketFlightRow& Set, float DeltaSeconds);
	void TickShake(APlayerController* PC, const FRYFlightState& Flight, const FRocketFlightRow& Set);
	void TickSky(const FRYFlightState& Flight);

	void TakeView(APlayerController* PC, float BlendSeconds);
	/** Straight ahead there is nothing between From and To */
	bool IsFree(const FVector& From, const FVector& To, const AActor* Ignored) const;
	bool FindPlaceBehind(const ACH_Prisoner* Me, FVector& Out) const;
	FVector FindPlaceAtCrater(const FVector& Near) const;
	void FindSky();
	UStaticMeshComponent* AddSkyPart(UStaticMesh* Mesh, UMaterialInterface* Material, const FVector& At, double Scale);
	/** The round white spot of the sun or the moon on the sea looks like a second sun from up there (G-297): 0 takes it away, 1 puts it back */
	void SetGlint(float Share);
	void PutBack();

	TWeakObjectPtr<ARocketSiteBase> Site;
	EPart Part = EPart::Unknown;
	bool bHasView = false;
	/** World seconds: the picture is black, the view changes now */
	double DarkAt = -1.0;

	// ---- a passenger's way out, in the rocket's own directions
	FInterpCurveVector Way;
	/** Pitch, yaw, field of view */
	FInterpCurveVector Look;
	float Moved = 0.f;

	// ---- what was changed and is put back
	TWeakObjectPtr<APlayerController> Holder;
	TWeakObjectPtr<UCameraShakeBase> Shake;
	TWeakObjectPtr<AIslandAtmosphereController> Atmosphere;
	TWeakObjectPtr<USkyAtmosphereComponent> Sky;
	TWeakObjectPtr<UVolumetricCloudComponent> Clouds;
	FLinearColor SkyBefore = FLinearColor::White;
	FTransform DomeBefore;
	FVector SunScale = FVector::OneVector, MoonScale = FVector::OneVector;
	TArray<TPair<TWeakObjectPtr<ULightComponent>, float>> Glints;
	float Glint = 1.f;
	double SeaHeight = 0.0;
	bool bSkyFound = false;
	bool bDomeMoved = false;
};
