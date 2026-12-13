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
 * Uses a centered MeshCenterTilt pivot (zero wobble!) and displays cumulative LV.2..LV.5 3D attachments.
 */
UCLASS()
class ROCKETYARD_API AItemUpgradePreviewStage : public AActor
{
	GENERATED_BODY()

public:
	AItemUpgradePreviewStage();

	virtual void Tick(float DeltaSeconds) override;

	void SetStageActive(bool bActive);
	void ShowToolMesh(int32 ToolIndex, int32 ToolLevel, UStaticMesh* MainMesh, UStaticMesh* OptionalReelMesh = nullptr);
	void UpdateToolUpgradeAttachments(int32 ToolIndex, int32 ToolLevel);
	void AddDragRotation(float DeltaYawDeg, float DeltaPitchDeg);
	void AddZoomDelta(float WheelDelta);
	void TriggerUpgradeFlash();

	static UStaticMesh* LoadUpgradeAttachmentMesh(int32 ToolIndex, int32 TierLevel);

	UTextureRenderTarget2D* GetRenderTarget() const { return RenderTarget.Get(); }

protected:
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USceneComponent> RootScene;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USceneComponent> ItemPivot;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USceneComponent> MeshCenterTilt;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UStaticMeshComponent> PreviewMesh;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UStaticMeshComponent> SecondaryReelMesh;

	/** Cumulative 3D upgrade attachment components (indices 0..3 = LV.2..LV.5) */
	UPROPERTY(VisibleAnywhere)
	TArray<TObjectPtr<UStaticMeshComponent>> UpgradeAttachMeshes;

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
	void RefreshShowOnlyList();

	bool bStageActive = false;
	float UserYawDeg = -20.f;
	float UserPitchDeg = 6.f;
	float CameraDistCm = 118.f;
	float IdleTime = 0.f;
	float UpgradeFlashTimer = 0.f;
	float DragCooldownTimer = 0.f;
};
