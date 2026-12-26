// Rocket Yard - G-173: what lies on the middle board of the rocket's rig while one of the tasks of Escape/RocketTasks.h is done there: rivets,
// panel, rust, hoist, valves, straps, cables, switches, and the worker's gloved hands with their tools. It only draws what the rules say.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Tactile/RYTactileFX.h"
#include "Tactile/RYTactileStation.h"
#include "RocketTaskView.generated.h"

class ACH_Prisoner;
class UStaticMesh;
class UStaticMeshComponent;
struct FRYTaskEvent;
namespace RYRocket { class FLogic; }

/** How far the view stands from a flat board so that all of it is seen, on any screen. Plain maths (test: RocketYard.HandGamesRocket) */
struct ROCKETYARD_API FRocketFraming
{
	/** Half of what is seen at 1 cm: X to the side, Y up. Fov is the camera's, across a picture of CameraAspect. bKeepsHeight: the engine keeps
	 *  what is seen up and down (AspectRatio_MaintainYFOV), a screen that is less wide cuts the sides; else it keeps the sides */
	static FVector2D HalfView(float Fov, float ScreenAspect, bool bKeepsHeight, float CameraAspect = 16.f / 9.f);
	/** Distance (cm) from which a board with these half sizes is seen with a little room round it; never nearer than Nearest */
	static double Distance(const FVector2D& HalfBoard, const FVector2D& HalfSeen, double Nearest);
	/** HalfView on the screen of this machine's player */
	static FVector2D OnScreenOf(const UObject* WorldContext, float Fov);
};

/** One model and the components that show it; as many as were wanted at once so far */
USTRUCT()
struct FRocketTaskPieces
{
	GENERATED_BODY()

	UPROPERTY() TObjectPtr<UStaticMesh> Mesh;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Shown;
	int32 Used = 0;
};

/**
 * Every machine has its own, attached to the rig where the middle board is (+X to the player); nothing is replicated. The worker's machine
 * draws his copy of the rules every frame, with his hands; the others get the state from the site and see things glide there.
 * No collision; the rig's own box is what [E] hits.
 */
UCLASS(NotPlaceable, NotBlueprintable)
class ROCKETYARD_API ARocketTaskView : public AActor
{
	GENERATED_BODY()

public:
	ARocketTaskView();
	virtual void Tick(float DeltaSeconds) override;

	/** The worker's own machine, every frame */
	void ShowWorker(const RYRocket::FLogic& Work, float DeltaSeconds);
	/** The other machines, whenever the state changed */
	void ShowOthers(const TSharedPtr<RYRocket::FLogic>& Work);

	/** The worker's machine: sounds, sparks and a jolt for an event of these tasks. OutNote: a word for the strip, or empty */
	void TaskEvent(ACH_Prisoner* Prisoner, const FRYTaskEvent& Event, const RYRocket::FLogic& Work, FString& OutNote, ERYTactileHudTone& OutTone);
	/** The other machines: a bit of work that is seen and heard (RYRocket::EWork) */
	void TaskPulse(int32 Kind);
	/** The strip: how far it is and the keys */
	static void TaskHud(const RYRocket::FLogic& Work, FRYTactileHudState& Out, FString& OutStatus);

private:
	void Draw(const RYRocket::FLogic& Work, bool bHands);
	void DrawRivets(const RYRocket::FLogic& Work, bool bHands);
	void DrawPanel(const RYRocket::FLogic& Work, bool bHands);
	void DrawSand(const RYRocket::FLogic& Work, bool bHands);
	void DrawHoist(const RYRocket::FLogic& Work, bool bHands);
	void DrawValves(const RYRocket::FLogic& Work, bool bHands);
	void DrawStraps(const RYRocket::FLogic& Work, bool bHands);
	void DrawCables(const RYRocket::FLogic& Work, bool bHands);
	void DrawSpark(const RYRocket::FLogic& Work, bool bHands);

	/** Shows one more of this model for this frame */
	UStaticMeshComponent* Put(const TCHAR* Mesh, const FTransform& Where);
	void Tint(UStaticMeshComponent* Piece, const FLinearColor& Color, float Glow);
	/** A gloved hand round a bar at Grip that runs along Thumb; the arm goes toward Elbow */
	void PutGlove(const FVector& Grip, const FVector& Thumb, const FVector& Elbow, bool bLeft = false);
	/** Glides Now to Goal; at once on a board that has just been laid */
	float Slide(float& Now, double Goal, float Speed) const;
	const FVector& Slide(FVector& Now, const FVector& Goal, float Speed) const;
	/** Where a piece of the task lies (board space) */
	FVector PieceAt(const RYRocket::FLogic& Work, int32 Piece) const;
	FVector ToWorld(const FVector& OnBoard) const { return GetActorTransform().TransformPosition(OnBoard); }

	UPROPERTY(Transient)
	TMap<FName, FRocketTaskPieces> Pieces;
	/** Drawn with a colour of its own in this frame */
	TSet<const UStaticMeshComponent*> Tinted;

	/** What the picture adds to the rules: everything glides. The meaning of the numbers is each task's own */
	struct FEyes
	{
		float Share[40] = {};
		float Aside[6] = {};
		float Glow[6] = {};
		FVector Spot[6] = { FVector::ZeroVector, FVector::ZeroVector, FVector::ZeroVector, FVector::ZeroVector, FVector::ZeroVector, FVector::ZeroVector };
		FVector Hand = FVector::ZeroVector;
		FVector Thumb = FVector(0.f, 0.f, 1.f);
		float Swing = 0.f;
		float Front = 0.f;
		FRYSpring Needle[3];
	};
	FEyes Eyes;
	int32 Board = -1;
	bool bFresh = true;
	float Step = 0.f;

	TSharedPtr<RYRocket::FLogic> Shown;
	/** Seconds the others' picture still moves */
	float Settles = 0.f;
	FRYSoundThrottle Rub;
};
