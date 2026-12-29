// Rocket Yard - G-309: the pictures of the arrival on one machine: the ship, the figures, the camera, the sky and the subtitles.
// Everything is made of the seconds since the scene began (UCOMP_Intro::GetSeconds), so all machines see the same without anything being sent.
#pragma once

#include "CoreMinimal.h"
#include "Camera/CameraActor.h"
#include "IntroScene.generated.h"

class AIntroPuppet;
class AIslandAtmosphereController;
class APawn;
class APlayerController;
class UCOMP_Intro;
class UMaterialInstanceDynamic;
class UStaticMeshComponent;
class UWBP_Cinema;

namespace RYIntro
{
	constexpr int32 MaxPassengers = 8;

	enum class EShot : uint8 { Sea, Deck, Landing, Speech, Detector, Bridge, Yard, Cells, Num };

	/** When each picture begins; some take longer when there are more passengers */
	struct ROCKETYARD_API FPlan
	{
		explicit FPlan(int32 Passengers);
		EShot ShotAt(double Seconds) const;
		double StartOf(EShot Shot) const { return Starts[static_cast<int32>(Shot)]; }
		double LengthOf(EShot Shot) const { return Starts[static_cast<int32>(Shot) + 1] - StartOf(Shot); }

		double Starts[static_cast<int32>(EShot::Num) + 1];
		float Total = 0.f;
		/** The cell doors slam */
		float ShutAt = 0.f;
	};

	/** The guard's words at so many seconds; empty: he is silent */
	ROCKETYARD_API FString LineAt(double Seconds, const FPlan& Plan);
}

UCLASS(NotPlaceable, Transient)
class ROCKETYARD_API AIntroScene : public ACameraActor
{
	GENERATED_BODY()

public:
	AIntroScene();

	static AIntroScene* Start(UCOMP_Intro* Of);
	/** This machine is looking at it now */
	static bool Runs(const UWorld* World);

	virtual void Tick(float DeltaSeconds) override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
	/** The way of one figure through one picture. A point with Z 0 lies on the ground, any other has its own height */
	struct FWalk
	{
		TArray<FVector> Points;
		double Delay = 0.0;
		double Speed = 140.0;
		float EndYaw = 0.f;
		/** The points are the ship's own */
		bool bAboard = false;
		int32 Act = INDEX_NONE;
	};

	void SetUp();
	void BeginShot(RYIntro::EShot Shot);
	void MoveShip(RYIntro::EShot Shot, double Seconds, float DeltaSeconds);
	void MovePuppets(double Seconds, float DeltaSeconds, bool bJump);
	void MoveCamera(RYIntro::EShot Shot, double Seconds, double Length);
	void HideTheOthers(APlayerController* PC);
	void PutBack();
	UStaticMeshComponent* AddMesh(const TCHAR* Path, USceneComponent* Parent);
	/** StepUp: the highest thing he sets his foot on */
	double GroundUnder(const FVector& At, double Near, double StepUp) const;
	FVector Aboard(const FVector& Local) const;
	/** The ship's side is against the beach here, the gate of its rail in the middle */
	static FTransform Berth();

	UPROPERTY(Transient)
	TObjectPtr<USceneComponent> ShipRoot;
	UPROPERTY(Transient)
	TObjectPtr<USceneComponent> PlankRoot;
	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> Foam;
	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> FoamLooks;
	/** The passengers in their order, then the two guards */
	UPROPERTY(Transient)
	TArray<TObjectPtr<AIntroPuppet>> Puppets;
	UPROPERTY(Transient)
	TObjectPtr<UWBP_Cinema> Screen;

	TWeakObjectPtr<UCOMP_Intro> Intro;
	TWeakObjectPtr<APlayerController> Holder;
	TWeakObjectPtr<APawn> StilledPawn;
	TWeakObjectPtr<AIslandAtmosphereController> Sky;
	TArray<FWalk> Walks;
	TArray<float> Yaws;
	TArray<float> Heights;
	TArray<bool> bBeeped;
	RYIntro::EShot Shown = RYIntro::EShot::Num;
	/** The server's clock comes in small jumps: this one runs evenly after it */
	double Clock = 0.0;
	double NextSplash = 0.0;
	int32 NumPassengers = 0;
	bool bSetUp = false;
	bool bVoted = false;
};
