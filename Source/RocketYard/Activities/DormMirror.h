#pragma once

#include "CoreMinimal.h"
#include "Engine/EngineTypes.h"
#include "GameFramework/Actor.h"
#include "DormMirror.generated.h"

class ACH_Prisoner;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class USceneCaptureComponent2D;
class UPointLightComponent;
class UStaticMeshComponent;
class UTextureRenderTarget2D;

/**
 * G-64: a mirror that works. Every machine makes its own over each sink (nothing goes over the network): a second camera stands
 * where the player's eye would be behind the glass and looks out through the glass, so its picture fits the glass exactly and
 * nothing behind the wall gets into it. It only draws while the local player is near, in front of it and sees it.
 * The capture belongs to nobody, so it shows what the owner does not see (his body) and not what only he sees (his arms).
 * The actor stands in the middle of the glass, +X points out of it.
 */
UCLASS()
class ROCKETYARD_API ADormMirror : public AActor
{
	GENERATED_BODY()
	friend class FRYDormMirrorTest;

public:
	ADormMirror();

	virtual void Tick(float DeltaSeconds) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

	/** Draws the reflection for an eye at this place, at once; Who = whose eye it is. For the picture script and the test, the game does it in Tick */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Dorm")
	void ReflectNow(const FVector& Eye, ACH_Prisoner* Who = nullptr);

	/** From the middle of the glass to its edge: to the side, up (cm) */
	static const FVector2D HalfSize;

	/** Farther away than this the glass is only dull (cm); it fades in over the last part */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Dorm")
	float Range = 420.f;

	/** What is farther from the mirrored eye is not drawn (cm) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Dorm")
	float ViewDistance = 2000.f;

	/** Height of the picture (pixels) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Dorm", meta = (ClampMin = "64", ClampMax = "2048"))
	int32 Pixels = 900;

	/** Soft light on whoever looks into the mirror: the room's light mostly comes from behind him (lumens) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Dorm")
	float FaceLumens = 55.f;

private:
	bool Aim(const FVector& Eye);
	void Show(float NewAmount);
	/** His tool floats in front of his own eyes: hidden in the picture, a copy lies in the body's hand instead */
	void DressBody(ACH_Prisoner* Prisoner);
	void Rest();

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> Glass;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<USceneCaptureComponent2D> Eyes;

	/** Lights only his body (lighting channel 1), only on this machine and only while the mirror works */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UPointLightComponent> FaceLight;

	UPROPERTY()
	TObjectPtr<UMaterialInterface> GlassMaterial;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> Material;

	UPROPERTY(Transient)
	TObjectPtr<UTextureRenderTarget2D> Picture;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> ToolCopies;

	TWeakObjectPtr<ACH_Prisoner> Dressed;
	uint8 OldAnimTick = 0;
	FLightingChannels OldChannels;
	float Amount = 0.f;
};
