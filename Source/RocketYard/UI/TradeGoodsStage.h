#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "TradeGoodsStage.generated.h"

class UPointLightComponent;
class USceneCaptureComponent2D;
class USceneComponent;
class UStaticMeshComponent;
class UTextureRenderTarget2D;
struct FStreamableHandle;

/** One place of the rack: what stands there and how it is turned */
USTRUCT()
struct FTradeGoodsPlace
{
	GENERATED_BODY()

	/** Pieces of the model; made when the first thing needs them, kept for the next one */
	UPROPERTY()
	TArray<TObjectPtr<UStaticMeshComponent>> Pieces;

	FName ItemId;
	/** The model's own turn and fill (DT_TradeGoods), the middle of its box, the box's half and the ball round it */
	FQuat Turn = FQuat::Identity;
	float Fill = 0.8f;
	FVector Middle = FVector::ZeroVector;
	FVector Half = FVector::OneVector;
	double Ball = 1.0;
	/** Turned from there by the window (degrees) */
	float Yaw = 0.f;
	float Pitch = 0.f;
	bool bLoading = false;
};

/**
 * G-98: the goods of a trade window as 3D models, all in one picture. One camera far below the island sees a rack of places
 * (Places small ones and a big one for the chosen thing); each card of the window shows its own part of that picture
 * (M_UI_TradeGoods, parameter "Part"). So the window costs one small camera picture, however many things are on the counter.
 */
UCLASS()
class ROCKETYARD_API ATradeGoodsStage : public AActor
{
	GENERATED_BODY()

public:
	ATradeGoodsStage();
	virtual void Tick(float DeltaSeconds) override;

	/** The small places */
	static constexpr int32 Places = 12;

	/** Only the machine that looks at the window has one */
	static ATradeGoodsStage* SpawnFor(UWorld* World);

	/** These things (DT_TradeGoods) stand in the small places, in this order; None or no row = the place is empty.
	 *  Models that are not loaded yet appear as soon as they are */
	void ShowGoods(const TArray<FName>& ItemIds);

	/** The big place; it turns slowly by itself */
	void ShowChosen(FName ItemId);

	/** The small place whose thing turns (the mouse is over its card); INDEX_NONE = none, it goes back to how it stood */
	void SetTurning(int32 Place);

	/** The player turns the chosen thing with the mouse (degrees) */
	void DragChosen(float Yaw, float Pitch);

	/** The part of the picture of a small place (INDEX_NONE = the big one): left, top, width, height, 0..1 */
	static FLinearColor GetPart(int32 Place);

	UTextureRenderTarget2D* GetPicture() const { return Picture; }

	/** Takes the picture now (window pictures in the editor); in the game it is taken in Tick when something moved */
	void TakePicture();

protected:
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

	/** For the editor's scripts: these things on the rack, one of them chosen, all turned by Yaw; everything is loaded first */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|UIShot")
	UTextureRenderTarget2D* ShowForPicture(const TArray<FName>& ItemIds, FName Chosen, float Yaw, float Pitch);

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USceneComponent> RootScene;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USceneCaptureComponent2D> Camera;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UPointLightComponent> KeyLight;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UPointLightComponent> RimLight;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UPointLightComponent> FillLight;

	UPROPERTY(Transient)
	TObjectPtr<UTextureRenderTarget2D> Picture;

	/** The small places, then the big one */
	UPROPERTY(Transient)
	TArray<FTradeGoodsPlace> Rack;

private:
	void MakePicture();
	void PutOn(int32 Index, FName ItemId);
	/** The place's models have come */
	void Fill(int32 Index);
	void OnLoaded(FName ItemId);
	void Pose(int32 Index);
	/** So that it fills its place and never leaves it, whichever way round it stands */
	double GetScale(int32 Index) const;
	void RefreshCameraList();

	/** What was on the rack stays loaded while the window is open: Buy and Sell change at once */
	TMap<FName, TSharedPtr<FStreamableHandle>> Loads;

	int32 Turning = INDEX_NONE;
	/** The chosen thing does not turn by itself for so long after the mouse */
	float DragPause = 0.f;
	/** Something changed since the last picture */
	bool bDirty = false;
	float SincePicture = 0.f;
	/** A new model's textures are still coming: a few more pictures */
	float Settling = 0.f;
	float SinceStreaming = 1000.f;
};
