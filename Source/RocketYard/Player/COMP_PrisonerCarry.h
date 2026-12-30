#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "COMP_PrisonerCarry.generated.h"

class ACaveOddity;
class ACH_Prisoner;
class UStaticMeshComponent;
struct FRYAnimInputs;

/** G-103: what the drop key lets go of */
enum class ERYInHands : uint8
{
	Nothing,
	/** A living fish */
	Fish,
	/** A bought tool; pick, axe and rod are everybody's own and stay with him */
	Tool,
	/** CarriedActor: goods, finds, a basket, a ball, a chair, the cart's box */
	Thing,
	/** The other side of a find somebody else carries */
	OtherSide,
	/** A glass of the club ship */
	Drink,
	/** Something from the canteen (G-115) */
	Treat,
	/** G-126 */
	Cigarette
};

/** F3-08: what the prisoner carries in front of them (logs, crates, catches); snapped to the carry point, no physics. */
UCLASS(ClassGroup = (RocketYard), meta = (BlueprintSpawnableComponent))
class ROCKETYARD_API UCOMP_PrisonerCarry : public UActorComponent
{
	GENERATED_BODY()

public:
	UCOMP_PrisonerCarry();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

	/** Server only. G-316: these two were RPCs any client could send (drop while tased or with hands up, take a thing
	 *  through bars); every caller is the server's own code, so they are plain calls now. */
	void Server_AttachCarriedActor(AActor* TargetActor);
	void Server_DropCarriedActor();

	/** Server only, no RPC: the caller has checked that the prisoner may take this actor (G-31: the ball's own rules) */
	void AttachCheckedActor(AActor* TargetActor);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Carry")
	AActor* GetCarriedActor() const { return CarriedActor.Get(); }

	// ---- G-103 [Q]: lets go of what is in his hands, whatever it is
	/** Owning client: let go of it now */
	void HandleDropKey();
	/** G-156, owning client: with something in his hands that can be thrown, a short press lets go of it and a long one throws it; anything else
	 *  leaves the hands as the key goes down */
	void HandleDropKeyDown();
	void HandleDropKeyUp();
	/** G-156: 0..1, how far he has swung back; 0 on every machine but his own */
	float GetThrowCharge() const;
	/** The client says only "let go": what it is, where it lands and whether it may, the server finds out itself */
	UFUNCTION(Server, Reliable)
	void Server_DropHeld();
	/** G-156: "I held the key so long, throw": the server takes his body and his view as it has them itself */
	UFUNCTION(Server, Reliable)
	void Server_ThrowHeld(float HoldSeconds);
	/** Every machine: what the key would let go of; the one answer for the prompt and the server */
	ERYInHands WhatIsInHands() const;
	/** On his feet and nothing else keeps his hands: no seat, no shock, no work at a station */
	bool MayDrop() const;
	/** The key and its words for the prompt card, empty when there is nothing to let go of. bAlone: there is no other line to hang it on */
	FString GetDropHint(bool bAlone) const;
	/** G-169, server: the sea takes him (AOpenSeaShark). A fish swims off, finds and balls go back their own way, and any other thing waits on the dry
	 *  ground at Dry (his feet were there). Tools, money and bag stay with him */
	void LoseAtSea(const FVector& Dry);
	/** G-175, server: whatever is in his hands goes to the ground where he is, he may or may not: he is about to be somewhere else, or gone. His own
	 *  tools stay with him */
	void EmptyHands();
	/** Dry ground before his feet, never behind a wall; else right below him. False: there is none */
	static bool FindGroundBefore(const ACH_Prisoner& From, float Far, const AActor* Ignored, FVector& OutGround);

	// ---- G-61: how everybody else sees it, on every machine: in the hands of the body. No game rule reads any of this.
	/** This machine shows the body, not the prisoner's own view */
	bool IsShownOnBody() const;
	/** Call every frame while something is held. Half its size: along the body's forward, right and up. Returns its middle and the body's yaw (world) */
	FTransform HoldInBodyHands(const FVector& Half);
	/** The same for something that has a place of its own (Middle, world): only the hands go there */
	void HoldInBodyHandsAt(const FVector& Half, const FVector& Middle);
	/** G-181, in the same frame after HoldInBodyHands: one of the two hands (FRYHandRig::Left, Right) lets go and slaps what the other one holds.
	 *  Palm: its middle, from the middle of the thing; all three along the body's forward, right and up */
	void SwingHoldingHand(int32 Side, const FVector& At, const FVector& Palm, const FVector& Fingers, float Weight);
	/** G-188, in the same frame after HoldInBodyHands: the right palm lies on a ball that he bounces (Palm: world), the left hand is out of the way */
	void BounceInBodyHand(const FVector& Palm, float Weight);
	/** ... measured on a mesh that hangs before him */
	void HoldMeshInBodyHands(const UStaticMeshComponent* Mesh);
	/** For the body's animation; false when nothing was held in this or the last frame */
	bool FillBodyHold(FRYAnimInputs& Out) const;

protected:
	/** Replicated so every client attaches it too (F3-11) */
	UPROPERTY(ReplicatedUsing = OnRep_CarriedActor, BlueprintReadOnly, Category = "RocketYard|Carry")
	TObjectPtr<AActor> CarriedActor;

	UFUNCTION()
	void OnRep_CarriedActor(AActor* PreviousCarried);

	/** G-103: the server takes one drop of a prisoner in this time (s) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Carry", meta = (ClampMin = "0.1"))
	float DropCooldown = 0.35f;

	/** G-156: the server takes one throw of a prisoner in this time (s) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Carry", meta = (ClampMin = "0.1"))
	float ThrowCooldown = 0.4f;

	/** G-103: so far before his feet things without a rule of their own land (cm) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Carry", meta = (ClampMin = "30"))
	float DropDistance = 60.f;

private:
	ACH_Prisoner* Prisoner() const;
	/** G-103, server: the carried thing goes to the ground the way its own class does it */
	void DropThing();
	double NextDropTime = 0.0;
	/** G-156, his own machine: since when he holds the key, and what for; below 0: he does not */
	double SwingSince = -1.0;
	TWeakObjectPtr<ACaveOddity> Swings;
	/** What he swings right now; null when it has left his hands or something else keeps them */
	ACaveOddity* SwungNow() const;
	/** A carried root that simulates physics would fall out of the hands: off while carried, back on when dropped */
	static void SetCarriedPhysics(AActor* Actor, bool bCarried);
	/** Finds of the cave, balls, chairs and the hopper draw themselves; anything else follows CarryAttachPoint */
	void RefreshCarryPoint();

	/** Half the width the two palms clasp from the sides; wider things lie on both hands */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Carry")
	float WidestClasp = 26.f;

	/** How far before the middle of the body the belly ends (cm) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Carry")
	float BellyFront = 24.f;

	/** Farthest a palm reaches before the middle of the body (cm) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Carry")
	float PalmReach = 58.f;

	FVector HoldHalf = FVector::ZeroVector;
	FVector HoldMiddle = FVector::ZeroVector; // the body mesh's space
	uint64 HoldFrame = 0; // the frame after the last call; 0: never
	/** G-181: SwingHoldingHand */
	struct FSwing
	{
		int32 Side = INDEX_NONE;
		FVector At = FVector::ZeroVector;
		FVector Palm = FVector::RightVector;
		FVector Fingers = FVector::UpVector;
		float Weight = 0.f;
		uint64 Frame = 0;
	};
	FSwing Swing;
	/** G-188: BounceInBodyHand */
	FVector BouncePalm = FVector::ZeroVector; // the body mesh's space
	float BounceWeight = 0.f;
	uint64 BounceFrame = 0;
	FVector CarryPointRest = FVector::ZeroVector;
	bool bCarryPointMoved = false;
	TWeakObjectPtr<AActor> MeasuredActor;
	FBox MeasuredBox = FBox(ForceInit);
};
