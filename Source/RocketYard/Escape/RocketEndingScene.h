// Rocket Yard - G-312: the pictures of the flight's end on one machine: the camera, the space with moon and earth, the alarm, the crash and the
// explosion. All see the same, passengers and those who stayed. The rocket itself is moved by ARocketSiteBase (RYEnding::At).
#pragma once

#include "CoreMinimal.h"
#include "Camera/CameraActor.h"
#include "Environment/RYSmokeQuads.h"
#include "Escape/RocketEnding.h"
#include "RocketEndingScene.generated.h"

class AIslandAtmosphereController;
class APlayerController;
class ARocketSiteBase;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class USkyAtmosphereComponent;
class UStaticMeshComponent;
class UVolumetricCloudComponent;
class UWBP_Cinema;

UCLASS(NotPlaceable, Transient)
class ROCKETYARD_API ARocketEndingScene : public ACameraActor
{
	GENERATED_BODY()

public:
	ARocketEndingScene();

	static void Begin(ARocketSiteBase* InSite);

	virtual void Tick(float DeltaSeconds) override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
	/** A piece of the rocket after it blew up */
	struct FPiece
	{
		TArray<TWeakObjectPtr<UStaticMeshComponent>> Meshes;
		TArray<FTransform> Before;
		FVector Middle = FVector::ZeroVector;
		FVector Speed = FVector::ZeroVector;
		FVector Axis = FVector::UpVector;
		double Spin = 0.0;
	};

	void TakePicture(APlayerController* PC);
	void PutBack();

	void TickMoon(double T, float DeltaSeconds);
	void SetUpSpace();
	void HoldSpaceSky();
	void ShowStreaks(double T);
	void AddMoonDust(double Since);

	void TickBlast(double Since);
	void BreakUp(APlayerController* PC);
	static FVector WayOf(const FPiece& Piece, double Since);
	void AddBlast(double Since);

	UStaticMeshComponent* AddMesh(const TCHAR* Path, const TCHAR* Material = nullptr);
	void AddPuff(const FVector& At, double Size, float Opacity, float Age, const FLinearColor& Colour, int32 Look, float Roll);
	void PlayNear(const TCHAR* Path, float Volume, float Pitch = 1.f) const;
	/** Pad space to the world */
	FVector World(const FVector& OnPad) const;

	UPROPERTY(Transient)
	TObjectPtr<UWBP_Cinema> Screen;
	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> Moon;
	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> Earth;
	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> Streaks;
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> StreakLook;
	UPROPERTY(Transient)
	TObjectPtr<UInstancedStaticMeshComponent> Smoke;

	TWeakObjectPtr<ARocketSiteBase> Site;
	TWeakObjectPtr<APlayerController> Holder;
	TWeakObjectPtr<AIslandAtmosphereController> Atmosphere;
	TWeakObjectPtr<USkyAtmosphereComponent> Sky;
	TWeakObjectPtr<UVolumetricCloudComponent> Clouds;
	FLinearColor SkyBefore = FLinearColor::White;
	FTransform DomeBefore;
	TArray<TWeakObjectPtr<AActor>> Hidden;
	TArray<FPiece> Pieces;
	FVector BlastPlace = FVector::ZeroVector;
	TArray<FRYPuff> Puffs;
	FRYPuffStore Store;
	double BeepSeen = -1.0;
	int32 Beeps = -1;
	bool bHasPicture = false;
	bool bSpace = false;
	bool bHit = false;
};
