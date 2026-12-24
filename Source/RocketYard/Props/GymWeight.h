#pragma once

#include "CoreMinimal.h"
#include "Core/InteractableInterface.h"
#include "GameFramework/Actor.h"
#include "GymWeight.generated.h"

class ACH_Prisoner;
class UPhysicalMaterial;
class USoundAttenuation;
class USoundBase;
class UStaticMeshComponent;

/**
 * G-124: a dumbbell or a plate of the dorm yard's gym. [E] takes it, [Q] puts it down, the held left mouse button throws it, a short
 * click with a dumbbell is one curl.
 *
 * Built like the ball (ASportsBall): only the server runs the physics, everybody else follows its movement; what is drawn is a child
 * without collision, so every machine puts a held one where its own picture has the hand. At its place in the rack it does not
 * simulate at all until somebody touches it.
 */
UCLASS()
class ROCKETYARD_API AGymWeight : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	AGymWeight();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void PostInitializeComponents() override;
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void OnRep_ReplicatedMovement() override;
	virtual void PostNetReceive() override;

	/** Server: everything that belongs on this rack (SM_Dorm_Gym_Dumbbells) or on this foot (SM_Dorm_Gym_PlateStack) */
	static void SpawnOn(UWorld* World, FName Stand, const FTransform& Where);
	/** For pictures: one of them */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Gym", meta = (WorldContext = "Context"))
	static AGymWeight* SpawnOne(const UObject* Context, int32 Kind, const FTransform& Where);

	/** What this prisoner has in his hands (every machine) */
	static AGymWeight* CarriedBy(const ACH_Prisoner* Prisoner);
	static AGymWeight* DumbbellOf(const ACH_Prisoner* Prisoner);

	bool IsDumbbell() const;
	ACH_Prisoner* GetHolder() const;

	/** Own view, once a frame before the hands are posed: Charge 0-1 of a throw, Curl 0-1 of the way through one curl (0: none) */
	void ShowInOwnView(const ACH_Prisoner& Holder, float Charge, float Curl);

	/** G-103, server: the drop key */
	void DropFrom(ACH_Prisoner* Holder);
	/** Server: where he looks, harder with Charge (0..1). The caller has checked who and how often */
	void Throw(ACH_Prisoner* Thrower, float Charge);
	/** Server: one curl, when he has the energy for it */
	bool ServerCurl(ACH_Prisoner* Prisoner);
	/** Owning client: his own view of the curl starts at once */
	void ShowCurl();
	bool IsCurling() const;
	/** Server: since when the one who has it has had it */
	double GetHeldSince() const { return HeldSince; }

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::Grab; }
	virtual ERYUse GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYUse::Take; }

	/** G-148, editor only: his view turns by PerFrame in each of these frames, a curl runs meanwhile when CurlFrames > 0. Returns how far the thing
	 *  slides in his hands at most (cm, of the hands' full size); the frame's order is the game's: controller, body, weight, hands, camera */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Gym")
	float Debug_TurnView(ACH_Prisoner* Holder, FRotator PerFrame, int32 Frames, int32 CurlFrames);

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Gym")
	float ThrowEnergy = 9.f;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Gym")
	float CurlEnergy = 15.f;

	/** The clip is as long */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Gym")
	float CurlSeconds = 1.2f;

protected:
	/** The physics; not drawn */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Gym")
	TObjectPtr<UStaticMeshComponent> Body;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Gym")
	TObjectPtr<UStaticMeshComponent> Visual;

	/** Which one it is: a line of the table in GymWeight.cpp */
	UPROPERTY(ReplicatedUsing = OnRep_Kind)
	uint8 Kind = 0;

	UFUNCTION()
	void OnRep_Kind();

	/** Slowest and hardest throw of an eight-kilo one (cm/s); a heavier one flies slower */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Gym")
	FVector2D ThrowSpeed = FVector2D(200.0, 820.0);

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Gym")
	float TakeRange = 260.f;

	/** Further away than this or in the sea it comes back after a few seconds; nobody has touched it for ReturnAfter (s): it is put back too */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Gym")
	float HomeRadius = 5000.f;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Gym")
	float ReturnAfter = 150.f;

	/** A thrown one that hits somebody pushes him this hard at most (cm/s); it hurts nobody */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Gym")
	float MostShove = 260.f;

	UPROPERTY()
	TArray<TObjectPtr<UStaticMesh>> Meshes;
	UPROPERTY()
	TArray<TObjectPtr<USoundBase>> ThudSounds;
	UPROPERTY()
	TArray<TObjectPtr<USoundBase>> ClankSounds;
	UPROPERTY()
	TObjectPtr<USoundBase> WhooshSound;
	UPROPERTY()
	TObjectPtr<USoundAttenuation> NearSound;

private:
	enum class ESound : uint8 { Thud, Clank, Whoosh };
	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_Sound(uint8 What, float Strength);

	UFUNCTION()
	void OnBodyHit(UPrimitiveComponent* HitComponent, AActor* OtherActor, UPrimitiveComponent* OtherComp, FVector NormalImpulse, const FHitResult& Hit);

	void ApplyKind();
	/** In somebody's hands it is in nobody's way */
	void SetInHands(bool bHeld);

	// Server
	void ServerTick(float DeltaSeconds);
	bool CanKeepHolding(const ACH_Prisoner* Holder) const;
	void TouchBodies();
	/** From now on the physics move it; what leaned on it falls too */
	void Wake(bool bNeighbours);
	void PutDownSafely(const FVector& Before);
	void GoHome();

	// Every other machine
	void FollowServer(float DeltaSeconds);
	void UpdateVisual();
	/** G-148: in the picture of the one who holds it, it goes before his hands, which close round where it is in this frame. Null: after the bodies, as always */
	void TickBeforeHandsOf(ACH_Prisoner* Prisoner);

	UPROPERTY(Transient)
	TObjectPtr<UPhysicalMaterial> Iron;

	FTransform Home;
	bool bAtHome = true;
	bool bInHands = false;
	bool bWasHeld = false;
	TWeakObjectPtr<const AActor> IgnoredBody;
	double IgnoreUntil = 0.0;
	double LastTouchTime = 0.0;
	double NextSoundTime = 0.0;
	double NextShoveTime = 0.0;
	double NextCurlTime = 0.0;
	double HeldSince = 0.0;
	float LostTime = 0.f;
	FVector HolderSpot = FVector::ZeroVector;
	/** Own view: since when he curls it; below 0 = he does not */
	double CurlStart = -1.0;
	TWeakObjectPtr<ACH_Prisoner> BeforeHandsOf;

	FVector NetLocation = FVector::ZeroVector;
	FVector NetVelocity = FVector::ZeroVector;
	FQuat NetRotation = FQuat::Identity;
	double NetTime = -1.0;
};
