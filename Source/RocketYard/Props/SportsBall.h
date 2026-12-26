#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Sports/SportsMatchRules.h"
#include "SportsBall.generated.h"

class ACH_Prisoner;
class UPhysicalMaterial;
class USoundAttenuation;
class USoundBase;
class USphereComponent;
class UStaticMesh;
class UStaticMeshComponent;

UENUM(BlueprintType)
enum class ESportsBallType : uint8
{
	/** Pushed along by the body; the left mouse button of empty hands kicks it hard. [E] picks up either ball; hold the button and let go to throw it where you look (G-95, G-113) */
	Football,
	Basketball
};

/**
 * G-31: a ball to play with in the dorm yard.
 *
 * Only the server runs the physics and decides kicks, pick-ups and throws; clients follow the replicated movement smoothly.
 * The physics body is the root sphere. The visible ball is a child without collision, so every machine can draw a held
 * ball in the right place (in front of the own camera, between the hands of the others) without touching the real one.
 */
UCLASS()
class ROCKETYARD_API ASportsBall : public AActor
{
	GENERATED_BODY()

public:
	ASportsBall();

	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void OnRep_ReplicatedMovement() override;
	virtual void PostNetReceive() override;

	/** The nearest free ball this prisoner can reach; ExtraReach is the server's allowance for network delay */
	static ASportsBall* FindInReach(const ACH_Prisoner* Prisoner, float ExtraReach = 0.f);

	/** G-103, server: the drop key: out of his hands and down before him, not through a wall */
	void DropFrom(ACH_Prisoner* Holder);

	/** The prisoner that has the ball in the hands (every machine), or null */
	ACH_Prisoner* GetHolder() const;

	/** Server: a kick where the prisoner faces, from a pass (0) to a hard shot (1); looking up lifts the ball */
	void Kick(const ACH_Prisoner* Kicker, float Charge);

	/** Server: throws the held ball where the prisoner looks, harder with Charge (0..1) */
	void Throw(ACH_Prisoner* Thrower, float Charge);

	/** G-151, server: puts a free ball on this spot of the ground, where it lies still */
	void PutOnSpot(const FVector& Ground);

	/** G-151, server: who let it out of his hands; null as soon as a foot or a body has played it since */
	ACH_Prisoner* GetLetGoBy() const { return LetGoBy.Get(); }

	/** G-179, server: whose hands, foot or body it came from last; null after it was put on a spot */
	ACH_Prisoner* GetLastBy() const { return LastBy.Get(); }

	/** G-179, server: how it left somebody's hands last */
	struct FShot
	{
		TWeakObjectPtr<ACH_Prisoner> By;
		ERYShot Kind = ERYShot::Throw;
		/** Where he stood, and where the ball was let go */
		FVector From = FVector::ZeroVector;
		FVector At = FVector::ZeroVector;
	};
	const FShot& GetShot() const { return Shot; }

	/** G-179, server: from the holder's hand at At, down through the ring (its middle) or, as a lay-up, over its edge into it */
	void PutInRing(ACH_Prisoner* Holder, ERYShot Kind, const FVector& At, const FVector& Ring, const FVector& ShotFrom);
	/** G-179, server: struck out of the holder's hands, and away with this speed */
	void KnockOut(ACH_Prisoner* Holder, const FVector& Velocity, const ACH_Prisoner* By);

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ball")
	ESportsBallType BallType = ESportsBallType::Football;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ball")
	TObjectPtr<UStaticMesh> BallMesh;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ball", meta = (ClampMin = "5", ClampMax = "40"))
	float BallRadius = 11.f;

	/** G-113: every football is this big, whatever BallRadius the one in the map was saved with */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Ball", meta = (ClampMin = "5", ClampMax = "40"))
	float FootballRadius = 19.f;

	/** Both arms around the ball, seen only by the player who holds it in first person (origin = the ball's centre, facing +Y) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ball")
	TObjectPtr<UStaticMesh> HandsMesh;

	/** How far from the prisoner the key reaches the ball (cm) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ball")
	float Reach = 170.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ball|Play")
	float KickSpeed = 2300.f;

	/** G-179: a short tap: a pass */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Ball|Play")
	float PassSpeed = 950.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ball|Play")
	float MinThrowSpeed = 280.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ball|Play")
	float MaxThrowSpeed = 1500.f;

	/** Part of the throw speed that is added upwards, so a throw at the ring makes an arc */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ball|Play")
	float ThrowLift = 0.4f;

	/** A ball pushed by a walking body rolls this much faster than the body */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ball|Play")
	float DribbleLead = 1.2f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ball|Play", meta = (ClampMin = "0", ClampMax = "0.95"))
	float Bounciness = 0.62f;

	/** G-151: so much of a bounce the goal's net swallows, so a hard shot stays in it */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Ball|Play", meta = (ClampMin = "0", ClampMax = "1"))
	float NetCatch = 0.9f;

	/** Further than this from its place (or in the sea) the ball comes back after a few seconds */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ball|Return")
	float HomeRadius = 6000.f;

	/** A ball nobody touched for this long comes back to its place (a ball on the roof or behind the fence) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ball|Return")
	float ReturnAfter = 90.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ball|Sound")
	TArray<TObjectPtr<USoundBase>> KickSounds;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ball|Sound")
	TArray<TObjectPtr<USoundBase>> BounceSounds;

	/** On the ring, the backboard and the goal posts */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ball|Sound")
	TObjectPtr<USoundBase> MetalSound;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ball|Sound")
	TObjectPtr<USoundAttenuation> SoundAttenuation;

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Ball")
	TObjectPtr<USphereComponent> Body;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Ball")
	TObjectPtr<UStaticMeshComponent> Visual;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Ball")
	TObjectPtr<UStaticMeshComponent> Hands;

private:
	enum class EBallSound : uint8 { Kick, Bounce, Metal };

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_Sound(uint8 Kind, float Strength);

	UFUNCTION()
	void OnBodyHit(UPrimitiveComponent* HitComponent, AActor* OtherActor, UPrimitiveComponent* OtherComp, FVector NormalImpulse, const FHitResult& Hit);

	/** The body, the drawn ball and the static hands take the size of BallRadius */
	void ApplySize();

	// Server
	void ServerTick(float DeltaSeconds);
	/** A ball that has grown since it was placed starts on the ground, not in it */
	void RiseFromGround();
	bool CanKeepHolding(const ACH_Prisoner* Holder) const;
	/** Bodies push, carry along and stop the ball */
	void TouchBodies();
	/** The rope net slows a ball that falls through the ring (the net itself has no collision) */
	void PassThroughNet(float DeltaSeconds);
	void SetBallVelocity(const FVector& Velocity);
	void GoHome();
	/** The ball is let go without a throw: never on the far side of the wall the holder stands at */
	void PutDownSafely();
	/** Client: moves this copy along with the server's ball */
	void FollowServer(float DeltaSeconds);

	/** Draws the ball: between the hands / before the camera when held, else on the body */
	void UpdateVisual();

	UPROPERTY(Transient)
	TObjectPtr<UPhysicalMaterial> BallMaterial;

	UPROPERTY(Transient)
	TArray<TObjectPtr<AActor>> Hoops;

	FTransform Home;
	/** The body that has just kicked or thrown the ball does not touch it for a moment */
	TWeakObjectPtr<const AActor> IgnoredBody;
	double IgnoreUntil = 0.0;
	double LastTouchTime = 0.0;
	TWeakObjectPtr<ACH_Prisoner> LetGoBy;
	TWeakObjectPtr<ACH_Prisoner> LastBy;
	FShot Shot;
	void NoteShot(ACH_Prisoner* By, ERYShot Kind, const FVector& From);

	/** G-179: the way of a lay-up from the hand over the edge of the ring; Time below 0 = none */
	struct FLob
	{
		FVector From = FVector::ZeroVector;
		FVector To = FVector::ZeroVector;
		float Rise = 0.f;
		float Time = -1.f;
		float Length = 0.5f;
	};
	FLob Lob;
	/** True while it flies along Lob */
	bool TickLob(float DeltaSeconds);
	double NextSoundTime = 0.0;
	float LostTime = 0.f;
	/** Where the holder was last, also when he has left the game */
	FVector HolderSpot = FVector::ZeroVector;
	/** The wall the ball touched last (pointing to the ball), so a body does not keep pressing it in */
	FVector WallNormal = FVector::ZeroVector;
	double WallTime = -1.0;
	double LastPushTime = -1.0;

	// Clients: the last movement the server sent
	FVector NetLocation = FVector::ZeroVector;
	FVector NetVelocity = FVector::ZeroVector;
	FQuat NetRotation = FQuat::Identity;
	double NetTime = -1.0;
	bool bWasHeld = false;
	/** URYFirstPersonHands::TickBeforeHandsOf */
	TWeakObjectPtr<ACH_Prisoner> BeforeHandsOf;
};
