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
 * Uses a centered MeshCenterTilt pivot (zero wobble!). G-91: a tool shows the model of its level; the corn basket its pieces.
 */
UCLASS()
class ROCKETYARD_API AItemUpgradePreviewStage : public AActor
{
	GENERATED_BODY()

public:
	AItemUpgradePreviewStage();

	virtual void Tick(float DeltaSeconds) override;

	void SetStageActive(bool bActive);
	/** This tool (UCOMP_PrisonerTools::Pick...) comes on the stage and turns its working side to the camera */
	void ShowTool(int32 ToolIndex, int32 ToolLevel);
	/** The same tool at another level, turned as it is */
	void ShowLevel(int32 ToolLevel);
	void AddDragRotation(float DeltaYawDeg, float DeltaPitchDeg);
	void AddZoomDelta(float WheelDelta);
	void TriggerUpgradeFlash();

	/** G-82: the piece that the corn basket gets at this level (2..5) */
	static UStaticMesh* LoadBasketPiece(int32 Level);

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

	/** G-86: the rod's further hooks */
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<class UInstancedStaticMeshComponent> RodHooks;

	/** The corn basket's pieces of LV.2..LV.5 */
	UPROPERTY(VisibleAnywhere)
	TArray<TObjectPtr<UStaticMeshComponent>> BasketPieces;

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

	int32 ShownTool = 0;
	bool bStageActive = false;
	float UserYawDeg = -20.f;
	float UserPitchDeg = 6.f;
	float CameraDistCm = 118.f;
	float IdleTime = 0.f;
	float UpgradeFlashTimer = 0.f;
	float DragCooldownTimer = 0.f;
};
