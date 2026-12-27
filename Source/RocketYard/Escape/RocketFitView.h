// Rocket Yard - G-219: what is seen of the twelve fitting games (Escape/RocketFitRules.h): the board at the part's place on the rocket, its
// loose things and the worker's hands. It only draws what the rules say.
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

	/** The worker's machine: sounds, sparks and a jolt for an event of the game. OutNote: a word for the strip, or empty */
	void GameEvent(ACH_Prisoner* Prisoner, const FRYTaskEvent& Event, const RYFit::FGame& Game, FString& OutNote, ERYTactileHudTone& OutTone);
	/** The other machines: a bit of work that is seen and heard (RYFit::EKnock; NumKnocks: a mistake) */
	void GamePulse(int32 Kind);
	/** The strip: how far it is and the keys */
	static void GameHud(const RYFit::FGame& Game, FRYTactileHudState& Out, FString& OutStatus);

private:
	void Draw(const RYFit::FGame& Game, bool bHands);
	void DrawSpring(const RYFit::FGame& Game, bool bHands);
	void DrawSeam(const RYFit::FGame& Game, bool bHands);
	void DrawSill(const RYFit::FGame& Game, bool bHands);
	void DrawRivet(const RYFit::FGame& Game, bool bHands);
	void DrawCone(const RYFit::FGame& Game, bool bHands);
	void DrawPorthole(const RYFit::FGame& Game, bool bHands);
	void DrawPipes(const RYFit::FGame& Game, bool bHands);
	void DrawLeak(const RYFit::FGame& Game, bool bHands);
	void DrawRoll(const RYFit::FGame& Game, bool bHands);
	void DrawJacks(const RYFit::FGame& Game, bool bHands);
	void DrawTune(const RYFit::FGame& Game, bool bHands);
	void DrawIgnite(const RYFit::FGame& Game, bool bHands);

	void KnockSound(int32 Kind, const FVector& Where, bool bNear);
	/** Shows one more of this model for this frame */
	UStaticMeshComponent* Put(const TCHAR* Mesh, const FTransform& Where);
	void Tint(UStaticMeshComponent* Piece, const FLinearColor& Color, float Glow);
	/** A gloved hand round a bar at Grip that runs along Thumb; the arm in its sleeve comes in over the lower edge of the picture on that side */
	void PutHand(const FVector& Grip, const FVector& Thumb, bool bLeft = false);
	/** The hammer waits at the lower right edge of the picture; only for a blow (Since: s since then) its face falls on Contact, along Strike */
	void PutHammer(const FVector& Contact, const FVector& Strike, const FVector& HandleTo, double Since);
	/** A tool whose tip is at Tip, in the right hand */
	void PutTool(const TCHAR* Mesh, const FVector& Tip);
	/** A shining ring round what is to be done next */
	void PutMark(const FVector& Where, double Size, const FLinearColor& Color, bool bBeats = true);
	/** A hose or a lead along the curve A, B, C, D, of bits that are 1 cm long */
	void PutLine(const TCHAR* Bit, const FVector& A, const FVector& B, const FVector& C, const FVector& D, int32 Count);
	/** Something burns there in this frame */
	void Shine(const FVector& Where, const FLinearColor& Color, float Candelas);
	/** Glides Now to Goal; at once on a board that has just been laid */
	float Slide(float& Now, double Goal, float Speed) const;
	FVector ToWorld(const FVector& OnBoard) const { return GetActorTransform().TransformPosition(OnBoard); }

	UPROPERTY() TObjectPtr<class UPointLightComponent> WorkLight;
	UPROPERTY() TObjectPtr<class UPointLightComponent> WorkGlow;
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

	FRYSoundThrottle WetSound, ClickSound, ArcSound;

	TSharedPtr<RYFit::FGame> Shown;
	/** Seconds the others' picture still moves */
	float Settles = 0.f;
};
