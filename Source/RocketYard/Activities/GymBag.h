#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "GymBag.generated.h"

class ACH_Prisoner;
class ACharacter;
class UCapsuleComponent;
class USoundAttenuation;
class USoundBase;
class UStaticMeshComponent;

/** How the bag hangs at one moment of the server's clock; every machine works out the swing from there by itself */
USTRUCT()
struct FRYBagSwing
{
	GENERATED_BODY()

	/** Leans out along the world's X and Y (radians), and how fast (radians per second) */
	UPROPERTY()
	FVector2f Tilt = FVector2f::ZeroVector;
	UPROPERTY()
	FVector2f Speed = FVector2f::ZeroVector;

	/** Where it comes to rest: straight down, or against somebody who stands in its way */
	UPROPERTY()
	FVector2f Rest = FVector2f::ZeroVector;

	/** Turned about its own chain */
	UPROPERTY()
	float Twist = 0.f;
	UPROPERTY()
	float TwistSpeed = 0.f;

	UPROPERTY()
	double Since = 0.0;
};

/**
 * G-124: the punch bag of the dorm yard. It hangs from the hook of SM_Dorm_Gym_Sandbag, which stays on the map.
 *
 * A pendulum the server decides: a punch, a body that walks into it, a ball or a weight that hits it change the swing, and only
 * then something is sent. In between every machine (also one that joins later) moves the bag with the same formula.
 */
UCLASS()
class ROCKETYARD_API AGymBag : public AActor
{
	GENERATED_BODY()

public:
	AGymBag();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	/** Where the hook holds the chain, in the space of SM_Dorm_Gym_Sandbag */
	static const FVector HookInFrame;

	/** The bag this prisoner could punch right now, on every machine: empty hands, on his feet, looks at it from near */
	static AGymBag* InFrontOf(const ACH_Prisoner* Prisoner, FHitResult& OutHit);

	/** Owning client: the left mouse button. True = it was a punch */
	static bool HandleClick(ACH_Prisoner* Prisoner);
	static FText HandsPrompt(const ACH_Prisoner* Prisoner);

	/** Server: the fist is on its way and lands after PunchDelay. The caller has checked who and how often */
	static void ServerPunch(ACH_Prisoner* Prisoner, bool bLeft);

	/** For pictures: hangs askew, degrees */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Gym")
	void Debug_Hang(float TiltX, float TiltY, float Twist) { Show(FVector2f(FMath::DegreesToRadians(TiltX), FMath::DegreesToRadians(TiltY)), FMath::DegreesToRadians(Twist)); }

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Gym", meta = (ClampMin = "0.1"))
	float PunchCooldown = 0.36f;

protected:
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Gym")
	TObjectPtr<USceneComponent> Hook;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Gym")
	TObjectPtr<UStaticMeshComponent> Bag;

	/** Goes along with the bag: balls and weights bounce off it, fists and looks find it */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Gym")
	TObjectPtr<UCapsuleComponent> Skin;

	/** Thinner than the bag and never moves: a body leans into the bag, but does not walk through it. The same on every machine, so
	 *  nobody is corrected by the server for a bag that hangs a little elsewhere */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Gym")
	TObjectPtr<UCapsuleComponent> Core;

	/** From the eyes to the bag (cm) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Gym")
	float PunchRange = 125.f;

	/** From the click to the fist on the bag (s); the clips are made for it */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Gym")
	float PunchDelay = 0.13f;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Gym")
	float PunchEnergy = 4.f;

	/** What a punch into the middle adds to the swing (radians per second) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Gym")
	float PunchSpeed = 1.5f;

	/** The bag never leans out further than this, whatever hits it (degrees) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Gym", meta = (ClampMax = "35"))
	float MostTilt = 30.f;

	/** G-190: and towards its own post never further than this (degrees): at 21 it would touch the post */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Gym", meta = (ClampMin = "1", ClampMax = "20.5"))
	float MostTiltToPost = 20.f;

	/** How heavy it is for a ball or a weight that hits it (kg) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Gym")
	float BagMass = 20.f;

	/** The part of the swing that is lost: 0 = swings for ever, 1 = does not swing back at all */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Gym", meta = (ClampMin = "0.01", ClampMax = "0.9"))
	float Damping = 0.05f;

	/** A bag that comes back pushes whoever stands there: times its own speed, and at most (cm/s) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Gym")
	FVector2D ShoveSpeed = FVector2D(2.6, 240.0);

	UPROPERTY()
	TArray<TObjectPtr<USoundBase>> PunchSounds;
	UPROPERTY()
	TArray<TObjectPtr<USoundBase>> ChainSounds;
	UPROPERTY()
	TObjectPtr<USoundAttenuation> NearSound;

private:
	/** What the swing is at this time */
	struct FNow
	{
		FVector2f Tilt = FVector2f::ZeroVector;
		FVector2f Speed = FVector2f::ZeroVector;
		float Twist = 0.f;
		float TwistSpeed = 0.f;
	};
	FNow At(double Time) const;
	double ServerNow() const;

	UPROPERTY(ReplicatedUsing = OnRep_Swing)
	FRYBagSwing Swing;

	UFUNCTION()
	void OnRep_Swing();

	/** By: whose fist it was; his own machine has heard it already */
	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_Hit(ACH_Prisoner* By, float Strength);

	UFUNCTION()
	void OnSkinHit(UPrimitiveComponent* HitComponent, AActor* OtherActor, UPrimitiveComponent* OtherComp, FVector NormalImpulse, const FHitResult& Hit);

	// Server
	void Land(ACH_Prisoner* Prisoner);
	void TouchBodies();
	/** Starts a new swing from here, never higher than MostTilt */
	void Go(FNow From, const FVector2f& Rest);

	void PlayHit(float Strength);
	/** G-190: the swing as the post lets it be: the nearer to the post, the shorter. The same on every machine */
	FVector2f BesidePost(const FVector2f& Tilt) const;
	/** Hangs the bag as Tilt and Twist say */
	void Show(const FVector2f& Tilt, float Twist);

	/** Clients: what the last news from the server would have jumped; dies away */
	FVector2f JumpTilt = FVector2f::ZeroVector;
	float JumpTwist = 0.f;
	FVector2f ShownTilt = FVector2f::ZeroVector;
	float ShownTwist = 0.f;

	/** Server: bodies near the bag, with the speed they had before it stopped them */
	struct FNear
	{
		TWeakObjectPtr<const ACharacter> Who;
		FVector2f Speed = FVector2f::ZeroVector;
		double NextShove = 0.0;
	};
	TArray<FNear> Near;
	double NextHitTime = 0.0;
	/** Owning client */
	double NextPunch = 0.0;
	bool bLeftNext = false;
};
