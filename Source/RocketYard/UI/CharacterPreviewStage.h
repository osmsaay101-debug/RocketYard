#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "CharacterPreviewStage.generated.h"

class USceneComponent;
class USkeletalMeshComponent;
class USceneCaptureComponent2D;
class UTextureRenderTarget2D;
class UPointLightComponent;

UCLASS()
class ROCKETYARD_API ACharacterPreviewStage : public AActor
{
	GENERATED_BODY()

public:
	ACharacterPreviewStage();

	virtual void Tick(float DeltaSeconds) override;

	void SetStageActive(bool bActive);
	FString CycleAnimation();
	UTextureRenderTarget2D* GetRenderTarget() const { return RenderTarget.Get(); }

protected:
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USceneComponent> RootScene;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USceneComponent> CharPivot;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USkeletalMeshComponent> CharacterMesh;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USceneCaptureComponent2D> SceneCapture;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UPointLightComponent> KeyLight;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UPointLightComponent> RimLight;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UPointLightComponent> FillLight;

	UPROPERTY(Transient)
	TObjectPtr<UTextureRenderTarget2D> RenderTarget;

private:
	int32 CurrentAnimIndex = 0;
	bool bIsActive = false;

	void ApplyAnimationByIndex(int32 Index);

	/** G-50: the prisoner of row Prisoner_<Index+1>; past the last one it starts again */
	void ApplyLook(int32 Index);
	int32 LookIndex = 0;
};
