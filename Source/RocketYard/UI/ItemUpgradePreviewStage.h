#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ItemUpgradePreviewStage.generated.h"

class UInstancedStaticMeshComponent;
class ULightComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UPointLightComponent;
class USceneCaptureComponent2D;
class USceneComponent;
class USpotLightComponent;
class UStaticMesh;
class UStaticMeshComponent;
class UTextureRenderTarget2D;

/**
 * G-152: the bench of the upgrade page, far below the island. One camera looks down on worn planks with a work mat; the chosen tool
 * lies on it as the model of its level (G-91; the corn basket with its pieces) and can be turned with the mouse.
 * Only the machine that has the page open has it, a picture is taken only when something on it moves, and while the page is
 * closed nothing of it is drawn, lit or ticked and the picture is given back.
 * It needs no shadow maps (off at low shadow quality): the bench's own shadows are part of its colours, the tool and the hammer
 * throw theirs by a small second picture taken from the lamp.
 */
UCLASS()
class ROCKETYARD_API AItemUpgradePreviewStage : public AActor
{
	GENERATED_BODY()

public:
	AItemUpgradePreviewStage();
	virtual void Tick(float DeltaSeconds) override;

	static AItemUpgradePreviewStage* SpawnFor(UWorld* World);

	void SetStageActive(bool bActive);
	/** How large the page is on the screen (pixels). A wider screen sees more of the bench, the middle stays the same */
	void SetPictureSize(const FIntPoint& Pixels);
	UTextureRenderTarget2D* GetRenderTarget() const { return RenderTarget; }

	/** This tool (UCOMP_PrisonerTools::Pick...) is laid on the mat; one that he does not own is only a dark shape */
	void ShowTool(int32 ToolIndex, int32 ToolLevel, bool bOwned);
	/** The hammer strikes the tool on the mat; HitAfter seconds later it is this level's model */
	void StrikeTo(int32 ToolLevel);
	static constexpr float HitAfter = 0.27f;

	/** The player turns the tool with the mouse (degrees); it is lifted for that and lies down again soon after */
	void AddDragRotation(float Yaw, float Pitch);

	/** Everything at rest, then a finished picture at once (pictures in the editor; nothing ticks there) */
	void TakePicture();

	/** G-82: the piece that the corn basket gets at this level (2..5) */
	static UStaticMesh* LoadBasketPiece(int32 Level);

protected:
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USceneComponent> RootScene;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USceneCaptureComponent2D> Camera;

	/** Sees the tool and the hammer as the lamp does: how near they are is their shadow on ShadowSheet */
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USceneCaptureComponent2D> LampEye;

	/** Right above the mat, clear but for the shadow */
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UStaticMeshComponent> ShadowSheet;

	/** Planks and wall, what stands around the mat, the hammer */
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UStaticMeshComponent> BenchTop;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UStaticMeshComponent> BenchKit;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UStaticMeshComponent> Hammer;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UStaticMeshComponent> ToolMesh;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UStaticMeshComponent> ReelMesh;

	/** G-86: the rod's further hooks */
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UInstancedStaticMeshComponent> RodHooks;

	/** The corn basket's pieces of LV.2..LV.5 */
	UPROPERTY(VisibleAnywhere)
	TArray<TObjectPtr<UStaticMeshComponent>> BasketPieces;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USpotLightComponent> KeyLight;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UPointLightComponent> FillLight;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UPointLightComponent> RimLight;

	/** Only for the moment of a strike */
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UPointLightComponent> SparkLight;

	UPROPERTY(Transient)
	TObjectPtr<UTextureRenderTarget2D> RenderTarget;

	UPROPERTY(Transient)
	TObjectPtr<UTextureRenderTarget2D> LampTarget;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> ShadowLook;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInterface> MissingLook;

private:
	void SetUpPart(UStaticMeshComponent* Part, USceneComponent* Parent);
	void MakeRenderTarget();
	void MakeShadowLook();
	void PutOnMat(int32 ToolLevel);
	/** Where the tool is now: as it lies, turned by the player, not deeper than the mat */
	void PoseTool();
	void PoseHammer();
	/** Something has moved: one more picture */
	void Touch() { bPictureDue = true; }
	/** The textures of everything on the bench in full for the next seconds; the players' own eyes are far away from here */
	void KeepSharp(float Seconds);

	int32 ShownTool = 0;
	int32 ShownLevel = 0;
	bool bShownOwned = true;
	bool bStageActive = false;
	FIntPoint PictureSize = FIntPoint(1920, 1080);

	/** The tool as it lies: its turn, its scale and the middle of its box (unscaled) */
	FQuat Lying = FQuat::Identity;
	float Scale = 1.f;
	FVector Middle = FVector::ZeroVector;
	FBox ToolBox = FBox(ForceInit);

	float Yaw = 0.f;
	float Pitch = 0.f;
	/** Not laid down again for so long after the mouse */
	float DragPause = 0.f;
	/** Seconds since it was put on the mat and since the last strike began; far above = at rest */
	float SincePut = 1000.f;
	float SinceStrike = 1000.f;
	int32 StrikeLevel = 0;

	bool bPictureDue = false;
	float SinceNew = 1000.f;
	float SinceStreaming = 1000.f;
};
