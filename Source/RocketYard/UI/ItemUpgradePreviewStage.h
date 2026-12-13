#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ItemUpgradePreviewStage.generated.h"

class USceneComponent;
class UStaticMeshComponent;
class UStaticMesh;
class USceneCaptureComponent2D;
class UTextureRenderTarget2D;
class UPointLightComponent;

/**
 * Isolated 360-degree 3D Studio Stage rendered to a transparent RenderTarget2D
 * for the Rocket Yard Item Upgrade Workbench.
 * Uses PRM_UseShowOnlyList so ONLY the inspected 3D tool renders over the painted forge pedestal.
 */
UCLASS()
class ROCKETYARD_API AItemUpgradePreviewStage : public AActor
{
	GENERATED_BODY()

public:
	AItemUpgradePreviewStage();

	virtual void Tick(float DeltaSeconds) override;

	void SetStageActive(bool bActive);
	void ShowToolMesh(int32 ToolIndex, UStaticMesh* MainMesh, UStaticMesh* OptionalReelMesh = nullptr);
	void AddDragRotation(float DeltaYawDeg, float DeltaPitchDeg);
	void AddZoomDelta(float WheelDelta);
	void TriggerUpgradeFlash();

	UTextureRenderTarget2D* GetRenderTarget() const { return RenderTarget.Get(); }

protected:
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USceneComponent> RootScene;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USceneComponent> ItemPivot;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UStaticMeshComponent> PreviewMesh;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UStaticMeshComponent> SecondaryReelMesh;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USceneCaptureComponent2D> SceneCapture;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UPointLightComponent> KeyLight;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UPointLightComponent> RimLight;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UPointLightComponent> FillLight;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UPointLightComponent> UpgradeFlashLight;

	UPROPERTY(Transient)
	TObjectPtr<UTextureRenderTarget2D> RenderTarget;

private:
	bool bStageActive = false;
	float UserYawDeg = -28.f;
	float UserPitchDeg = 12.f;
	float CameraDistCm = 118.f;
	float IdleTime = 0.f;
	float UpgradeFlashTimer = 0.f;
	float DragCooldownTimer = 0.f;
};
