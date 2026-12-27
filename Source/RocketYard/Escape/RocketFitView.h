// Rocket Yard - G-219: what is seen of the twelve fitting games (Escape/RocketFitRules.h): the board at the part's place on the rocket, its
// loose things, the worker's gloved hands and the tin can that rattles when it gets too loud. It only draws what the rules say.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Tactile/RYTactileFX.h"
#include "Tactile/RYTactileStation.h"
#include "RocketFitView.generated.h"

class ACH_Prisoner;
class UStaticMesh;
class UStaticMeshComponent;
struct FRYTaskEvent;
namespace RYFit { class FGame; }

/** How far the view stands from a flat board so that all of it is seen, on any screen. Plain maths (test: RocketYard.RocketFit) */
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
struct FRocketFitPieces
{
	GENERATED_BODY()

	UPROPERTY() TObjectPtr<UStaticMesh> Mesh;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Shown;
	int32 Used = 0;
};

/**
 * Every machine has its own, in the place of the ARocketFitSpot (+X out to the player); nothing is replicated. The worker's machine draws his
 * copy of the rules every frame, with his hands; the others see the same board as far as the server told them. No collision.
 */
UCLASS(NotPlaceable, NotBlueprintable)
class ROCKETYARD_API ARocketFitView : public AActor
{
	GENERATED_BODY()

public:
	ARocketFitView();
	virtual void Tick(float DeltaSeconds) override;

	/** The worker's own machine, every frame */
	void ShowWorker(const RYFit::FGame& Game, float DeltaSeconds);
	/** The other machines, whenever the state changed */
	void ShowOthers(const TSharedPtr<RYFit::FGame>& Game);
	/** Every machine: how loud it is in the silo, 0..1; bJump: all of a sudden */
	void SetNoise(float Loud, bool bJump);

	/** The worker's machine: sounds, sparks and a jolt for an event of the game. OutNote: a word for the strip, or empty */
	void GameEvent(ACH_Prisoner* Prisoner, const FRYTaskEvent& Event, const RYFit::FGame& Game, FString& OutNote, ERYTactileHudTone& OutTone);
	/** The other machines: a bit of work that is seen and heard (RYFit::EKnock; NumKnocks: a mistake) */
	void GamePulse(int32 Kind);
	/** The strip: how far it is and the keys */
	static void GameHud(const RYFit::FGame& Game, FRYTactileHudState& Out, FString& OutStatus);

private:
	void Draw(const RYFit::FGame& Game, bool bHands);
	void DrawSpring(const RYFit::FGame& Game, bool bHands);
	void DrawBlister(const RYFit::FGame& Game, bool bHands);
	void DrawWedge(const RYFit::FGame& Game, bool bHands);
	void DrawStretch(const RYFit::FGame& Game, bool bHands);
	void DrawLower(const RYFit::FGame& Game, bool bHands);
	void DrawPorthole(const RYFit::FGame& Game, bool bHands);
	void DrawPipes(const RYFit::FGame& Game, bool bHands);
	void DrawLeak(const RYFit::FGame& Game, bool bHands);
	void DrawRoll(const RYFit::FGame& Game, bool bHands);
	void DrawJacks(const RYFit::FGame& Game, bool bHands);
	void DrawTune(const RYFit::FGame& Game, bool bHands);
	void DrawPuff(const RYFit::FGame& Game, bool bHands);

	void KnockSound(int32 Kind, const FVector& Where, bool bNear);
	/** Shows one more of this model for this frame */
	UStaticMeshComponent* Put(const TCHAR* Mesh, const FTransform& Where);
	void Tint(UStaticMeshComponent* Piece, const FLinearColor& Color, float Glow);
	/** A gloved hand round a bar at Grip that runs along Thumb; the arm goes toward Elbow */
	void PutGlove(const FVector& Grip, const FVector& Thumb, const FVector& Elbow, bool bLeft = false);
	/** The hammer whose face rests on Contact and strikes along Strike; Lift 0 on it .. 1.4 far back */
	void PutHammer(const FVector& Contact, const FVector& Strike, const FVector& HandleTo, double Lift);
	/** Glides Now to Goal; at once on a board that has just been laid */
	float Slide(float& Now, double Goal, float Speed) const;
	FVector ToWorld(const FVector& OnBoard) const { return GetActorTransform().TransformPosition(OnBoard); }

	UPROPERTY() TObjectPtr<class UPointLightComponent> WorkLight;
	UPROPERTY(Transient)
	TMap<FName, FRocketFitPieces> Pieces;
	/** Drawn with a colour of its own in this frame */
	TSet<const UStaticMeshComponent*> Tinted;

	/** What the picture adds to the rules. The meaning of the numbers is each game's own */
	struct FEyes
	{
		float Share[32] = {};
		float Aside[4] = {};
		float Swing = 0.6f;
		FVector Hand = FVector::ZeroVector;
	};
	FEyes Eyes;
	int32 Board = -1;
	bool bFresh = true;
	float Step = 0.f;
	double Clock = 0.0;

	FRYSpring CanSwing, CanSway;
	FRYSoundThrottle CanSound, WetSound, ClickSound;
	float Noise = 0.f;
	float CanTimer = 0.f;

	TSharedPtr<RYFit::FGame> Shown;
	/** Seconds the others' picture still moves */
	float Settles = 0.f;
};
