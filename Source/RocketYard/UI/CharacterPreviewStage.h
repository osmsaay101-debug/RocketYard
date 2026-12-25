#pragma once

#include "CoreMinimal.h"
#include "Core/RYAvatarTypes.h"
#include "GameFramework/Actor.h"
#include "CharacterPreviewStage.generated.h"

class UCOMP_Avatar;
class UPointLightComponent;
class USceneCaptureComponent2D;
class USceneComponent;
class USkeletalMeshComponent;
class UStaticMeshComponent;
class UTextureRenderTarget2D;

/** What the camera of the stage looks at */
enum class ERYStageView : uint8 { Body, Chest, Head, Legs };

/** G-161: the place far below the map where the character editor of the main menu shows the prisoner: body, camera and lamps of its own */
UCLASS()
class ROCKETYARD_API ACharacterPreviewStage : public AActor
{
	GENERATED_BODY()

public:
	ACharacterPreviewStage();

	virtual void Tick(float DeltaSeconds) override;

	void SetStageActive(bool bActive);
	void Show(const FRYAvatar& Look);

	void SetView(ERYStageView InView) { View = InView; Zoom = 1.f; }
	/** Under 1: nearer */
	void AddZoom(float Factor) { Zoom = FMath::Clamp(Zoom * Factor, 0.55f, 1.35f); }
	void Turn(float Degrees) { Yaw += Degrees; }
	/** 0 stands, 1 walks, 2 runs, 3 carries */
	void PlayClip(int32 Index);
	static constexpr int32 NumClips = 4;

	UTextureRenderTarget2D* GetRenderTarget() const { return RenderTarget; }

	/** Everything at its place at once, and one picture (editor pictures of the window) */
	void TakePicture();

	/** Width and height of the picture */
	static constexpr int32 Width = 760;
	static constexpr int32 Height = 920;

protected:
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USceneComponent> RootScene;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USceneComponent> CharPivot;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USkeletalMeshComponent> CharacterMesh;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UCOMP_Avatar> Avatar;

	/** Floor and wall behind him */
	UPROPERTY(VisibleAnywhere)
	TArray<TObjectPtr<UStaticMeshComponent>> Backdrop;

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
	void PlaceCamera(float DeltaSeconds);

	ERYStageView View = ERYStageView::Body;
	float Zoom = 1.f;
	float Yaw = 0.f;
	float YawNow = 0.f;
	float SharpFor = 0.f; // seconds until the textures are asked for again
	/** Where the camera is: x = its distance, z = the height it looks at (over the soles) */
	FVector2D Eye = FVector2D::ZeroVector;
	int32 Clip = INDEX_NONE;
};
