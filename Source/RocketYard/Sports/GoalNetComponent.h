#pragma once

#include "CoreMinimal.h"
#include "Components/StaticMeshComponent.h"
#include "GoalNetComponent.generated.h"

class ASportsBall;
class UMaterialInstanceDynamic;
class UTexture2D;

/**
 * G-192: the net of a football goal (SM_Dorm_GoalNet, origin as SM_Dorm_Goal).
 *
 * The server lets the net catch the ball: it sinks in, is slowed down and falls back, and no shot goes through. Every machine moves its own net by the ball and
 * the bodies it sees there: a sheet of knots that hang together, stay tied to the frame and swing back to where they hung. Their ways go into a small texture
 * that the material reads. A net nobody touches rests and costs nothing. Its hulls stop bodies only, not balls.
 */
UCLASS()
class ROCKETYARD_API UGoalNetComponent : public UStaticMeshComponent
{
	GENERATED_BODY()

public:
	UGoalNetComponent();

	/** On this goal */
	void Hang(const FTransform& Goal);

	/** How far the knot that is furthest from its place is away from it (cm) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Football")
	float GetBulge() const;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Football")
	bool IsResting() const { return !bMoves; }

	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

protected:
	/** So far the ball sinks in at most (cm); behind the goal stands a wall */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Football")
	float MaxGive = 45.f;

	/** How firmly it holds the ball (1/s2); it gets firmer the deeper the ball is in it */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Football")
	float Firmness = 700.f;

	/** It gives the ball back no faster than this (cm/s) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Football")
	float GiveBack = 110.f;

	/** How fast the net swings back (1/s2), how much a knot takes its neighbours along (1/s2), how fast it calms down (1/s) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Football")
	float SwingBack = 32.f;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Football")
	float Ripple = 420.f;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Football")
	float Calm = 1.5f;

private:
	enum class ESide : uint8 { Unknown, Front, Inside, Outside };

	/** A ball near this goal: on which side of the net it is, and where it was a moment ago (in the goal's space) */
	struct FBall
	{
		TWeakObjectPtr<ASportsBall> Ball;
		FVector Last = FVector::ZeroVector;
		ESide Side = ESide::Unknown;
		int32 Wall = INDEX_NONE;
	};
	TArray<FBall> Balls;

	/** What presses on the net now: a ball, or a body as an upright line with a radius */
	struct FPress
	{
		FVector From = FVector::ZeroVector;
		FVector To = FVector::ZeroVector;
		double HalfHeight = 0.0;
		double Radius = 0.0;
		bool bInside = true;
	};

	void Watch(FBall& Ball, float DeltaTime);
	void Catch(FBall& Ball, float DeltaTime);
	void FindPresses(TArray<FPress>& Out);
	bool Touches(const FPress& Press) const;
	void Move(float DeltaTime, const TArray<FPress>& Presses);
	void Press(const FPress& Press, double Part);
	void Draw();
	void Rest();

	TArray<FVector> Knots;
	TArray<FVector> Speeds;
	bool bMoves = false;

	/** The knots' ways now and a frame ago */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UTexture2D>> Ways;
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> Cords;
	int32 Shown = 0;
};
