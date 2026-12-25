// Rocket Yard - G-45: the braked mine cart of the daily cave and its hopper.
// Down it rolls by itself, faster and faster: whoever stands at the brake holds [E]. A bend taken too fast tips it over.
// Up it is pushed from behind. The hopper comes off the chassis, is carried away and emptied at the upper station.
// The server moves the cart along the track; the others follow its place and speed. Nobody sends more than "this key".
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "BrakeCart.generated.h"

class ACaveHopper;
class ACH_Prisoner;
class ADailyCave;
class UBoxComponent;
class UMaterialInstanceDynamic;
class UStaticMeshComponent;

/** What everybody has to know to see the cart where the server has it */
USTRUCT()
struct FCaveCartMotion
{
	GENERATED_BODY()

	/** Centimetres along the track (0 = inside the elevator), and its speed; > 0 = downhill */
	UPROPERTY() float Along = 0.f;
	UPROPERTY() float Speed = 0.f;
	/** Server time of the two numbers above */
	UPROPERTY() float Time = 0.f;
	/** The brake is set: the cart stands */
	UPROPERTY() bool bLocked = true;
	/** Somebody pulls the brake right now */
	UPROPERTY() bool bBraking = false;
	/** Lies on its side: -1 or 1; 0 = stands on the rails */
	UPROPERTY() int8 Tipped = 0;
	/** How often somebody has already heaved at the fallen cart */
	UPROPERTY() uint8 Heaves = 0;
};

/** G-73: what somebody who pushes the cart has under his hands, in the world and as this machine shows the cart */
struct FRYPushHold
{
	/** Left and right hand: the point of the end wall's upper edge that the palm leans on (of the end beam when the tub is away) */
	FVector Rim[2] = { FVector::ZeroVector, FVector::ZeroVector };
	/** From him into the cart, along the track; the wall looks the other way */
	FVector Into = FVector::ForwardVector;
	/** Speed of the cart the way he pushes (cm/s); below 0 it rolls against him */
	float Speed = 0.f;
	/** 0 = it nearly runs by itself, 1 = he can hardly move it */
	float Effort = 0.f;
	/** false: no tub, his hands are on the low end beam */
	bool bTub = true;
};

UCLASS()
class ROCKETYARD_API ABrakeCart : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ABrakeCart();

	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** [F] on the brake lever, the step behind the cart, or the fallen cart */
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override;
	virtual ERYUse GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const override;

	/** Line for somebody who rides the cart or carries the hopper, whatever he looks at; empty for everybody else */
	static FText HandsPrompt(const ACH_Prisoner* Prisoner);
	/** The cart this prisoner sits in or stands on the step of */
	static ABrakeCart* RiddenBy(const ACH_Prisoner* Prisoner);

	/** G-73: true while he pushes a cart. Good for every machine: his own knows it at once, the others hear it from the server */
	static bool GetPushHold(const ACH_Prisoner* Who, FRYPushHold& Out);

	/** Server: the [E] key of somebody who rides (the brakeman holds it) */
	void SeatKey(ACH_Prisoner* Rider, bool bDown);
	/** Server: gets off beside the track */
	void GetOff(ACH_Prisoner* Rider);
	/** Server: a free place in the hopper */
	bool Ride(ACH_Prisoner* Prisoner);
	bool HasFreeSeat() const;

	/** Server */
	void StartIn(ADailyCave* InCave);
	/** Server: back into the elevator, brake set. G-80: what is in the tub stays in it for the new day */
	void ResetForDay();
	/** Server: the ground shook, the brake gives way */
	void Jolt();

	bool IsInCage() const { return Motion.Along < 30.f; }
	/** Neither inside nor clear of the elevator's door */
	bool IsInDoor() const { return !IsInCage() && Motion.Along < GateAlong - 5.f; }
	bool IsStill() const { return FMath::Abs(Motion.Speed) < 12.f; }
	bool IsTipped() const { return Motion.Tipped != 0; }
	bool WasUsedNow(AController* Who);

	ADailyCave* GetCave() const { return Cave; }
	ACaveHopper* GetHopper() const { return Hopper; }
	UStaticMeshComponent* GetChassis() const { return Chassis; }

	/** Pictures: puts the cart somewhere at once */
	void Debug_Put(ADailyCave* InCave, float Along, int32 Tipped);

	/** G-73, pictures in the editor: he pushes it, the cart rolls at this speed (> 0 = downhill) */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test") void Debug_Push(ACH_Prisoner* Who, float Speed);
	/** G-73, pictures in the editor: puts him to one end of the cart (Gap cm away from it, turned by Yaw), lets his body move for so long;
	 *  tells how far the palms end from the edge and how much the planted feet slide */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test") FString Debug_PushPose(ACH_Prisoner* Who, bool bUphill, float Speed, float Gap, float Across, float Yaw, float Seconds);

	/** The hopper's underside over the chassis' origin */
	static constexpr float HopperZ = 42.f;
	/** Half the cart's length, buffers included */
	static constexpr float HalfLength = 95.f;
	/** Uphill it stops here while the elevator is away */
	static constexpr float GateAlong = 300.f;
	static constexpr int32 NumSeats = 3; // 0 = the step at the brake

	UPROPERTY(Replicated) TObjectPtr<ADailyCave> Cave;
	UPROPERTY(Replicated) TObjectPtr<ACaveHopper> Hopper;

protected:
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Cart") TObjectPtr<USceneComponent> RootScene;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Cart") TObjectPtr<UStaticMeshComponent> Chassis;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Cart") TArray<TObjectPtr<UStaticMeshComponent>> Wheels;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Cart") TObjectPtr<UStaticMeshComponent> Brake;
	/** Only for the crosshair */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Cart") TObjectPtr<UBoxComponent> BrakeAim;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Cart") TObjectPtr<UBoxComponent> StepAim;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Cart") TArray<TObjectPtr<USceneComponent>> Seats;

	UPROPERTY(Replicated) FCaveCartMotion Motion;
	/** G-73: who pushes right now */
	UPROPERTY(Replicated) TArray<TObjectPtr<ACH_Prisoner>> Pushing;

	/** A bump at the end of the track, a fall, a cart put back on its wheels */
	UFUNCTION(NetMulticast, Unreliable) void Multicast_Crash(FVector_NetQuantize Loc, float Strength);

private:
	void ServerMove(float DeltaSeconds);
	void ServerHits();
	/** Speed the people behind the cart can give it; the sign is the way they push */
	float ServerPush();
	/** He walks against one end of the cart: -1 = from behind (downhill), 1 = from the front, 0 = he does not */
	int32 PushSide(const ACH_Prisoner* Who) const;
	void TickPushers();
	void Tip(int32 Side);
	void ThrowOff(ACH_Prisoner* Rider, const FVector& Speed);
	void Send(bool bNow);
	void Place(float DeltaSeconds);
	void Effects(float DeltaSeconds);
	ACH_Prisoner* InSeat(int32 Seat) const;
	/** 1 / radius of the track's bend; the sign says to which side */
	float BendAt(float Along) const;
	/** The fastest that is still safe on the way that comes next */
	float SafeSpeedAhead() const;
	bool FindAim(const AController* Who, FHitResult& OutHit) const;
	float Now() const;

	/** Where this machine shows the cart */
	float Shown = 0.f;
	bool bShownOnce = false;
	float ShownTip = 0.f;
	float BrakeLean = 0.f;
	float NextRattle = 0.f;
	float NextSpark = 0.f;
	/** This machine's own prisoner has leaned on it until then */
	double OwnPushUntil = 0.0;

	// server only
	float NextSend = 0.f;
	float StoodSince = 0.f;
	float LastPush = 0.f;
	bool bKeyDown = false;
	TMap<TWeakObjectPtr<ACH_Prisoner>, float> HitAt;
	TSet<TWeakObjectPtr<ACH_Prisoner>> Pushers;
	TMap<TWeakObjectPtr<ACH_Prisoner>, double> PushedAt;
	TMap<TWeakObjectPtr<AController>, double> LastUse;
};

UENUM()
enum class EHopperPlace : uint8 { OnCart, Carried, OnFloor, OnCageFloor, OnChute };

USTRUCT()
struct FCaveHopperPlace
{
	GENERATED_BODY()

	UPROPERTY() EHopperPlace Kind = EHopperPlace::OnCart;
	/** Floor: in the cave's (or the cage's) own coordinates */
	UPROPERTY() FVector At = FVector::ZeroVector;
	UPROPERTY() float Yaw = 0.f;
	UPROPERTY() TObjectPtr<ACH_Prisoner> Carrier;
};

/** The tub on the cart: holds the stone and the finds, can be taken off and carried by one prisoner */
UCLASS()
class ROCKETYARD_API ACaveHopper : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ACaveHopper();

	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override;
	virtual ERYUse GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const override;

	/** Server: [F] of the one who carries it: onto the cart, onto the scale, or down on the floor */
	void UseWhileCarried(ACH_Prisoner* Carrier);
	/** G-103, server: [Q] of the one who carries it: always down on the floor */
	void DropFrom(ACH_Prisoner* Carrier);
	FText CarryPrompt() const;
	/** A full one is heavy */
	float CarryPace() const;

	/** Server: puts stone and one find (row of DT_CaveLuck, 255 = none; G-156: with so many cracks) into it and leaves the stone without room; false = full */
	bool Fill(int32& InOutStone, uint8 Find, int32 Wear = 0);
	/** G-75, server: he puts the piece in his hands into it; leaves the stone without room; false = full */
	bool TakePiece(ACH_Prisoner* Who, int32& InOutStone, uint8 Find, int32 Wear = 0);
	/** Server: part of the load falls out onto the floor */
	void Spill(float Part, const FVector& Around);
	/** G-80, server: the scale has counted every find and this much of the stone; the rest stays in it for tomorrow's quota */
	void TakeCounted(int32 CountedStone);
	/** G-80, server: the load of a saved game; G-156: InWear goes with InFinds, a save from before has none */
	void PutBack(int32 InStone, const TArray<uint8>& InFinds, const TArray<uint8>& InWear = TArray<uint8>());
	/** G-156: cracks of the find at this place of Finds */
	int32 GetFindWear(int32 Index) const { return FindWear.IsValidIndex(Index) ? FindWear[Index] : 0; }
	/** G-156: what the finds in it are worth, each with its own cracks */
	int32 FindsWorth() const;
	/** G-156: something can be put into it now: nobody carries it, the cart stands on its wheels, the chute does not tip */
	bool IsOpen() const;
	/** G-156: a thrown piece on its way from From to To goes through its opening; Slack = how much wider that is (cm) */
	bool IsHitBy(const FVector& From, const FVector& To, double Slack) const;
	int32 LoadNow() const { return Stone + Finds.Num() * 2; }
	int32 Room() const;
	float FillPart() const;
	EHopperPlace Where() const { return Spot.Kind; }
	void PutOnCart();
	/** Pictures */
	void Debug_Put(EHopperPlace Kind, const FVector& At, int32 InStone, int32 InFinds, int32 NumKinds);

	UPROPERTY(Replicated) TObjectPtr<ABrakeCart> Cart;
	UPROPERTY(Replicated) int32 Stone = 0;
	/** Rows of DT_CaveLuck */
	UPROPERTY(Replicated) TArray<uint8> Finds;
	/** G-156: the cracks of each of them, in the same order */
	UPROPERTY(Replicated) TArray<uint8> FindWear;

	static constexpr int32 MaxNuggets = 12;

protected:
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Cart") TObjectPtr<UStaticMeshComponent> Tub;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Cart") TObjectPtr<UStaticMeshComponent> Heap;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Cart") TArray<TObjectPtr<UStaticMeshComponent>> Nuggets;
	UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInstanceDynamic>> NuggetLooks;

	UPROPERTY(Replicated) FCaveHopperPlace Spot;

	UFUNCTION(NetMulticast, Unreliable) void Multicast_Rattle(FVector_NetQuantize Loc, float Strength);

private:
	enum class EUse : uint8 { Nothing, Lift, FillIn, Steal, Ride };
	EUse UseFor(const ACH_Prisoner* Who, const FVector& HitWorld) const;
	EHopperPlace NextPlace() const;
	/** false = no room here and he may keep it (bMust: it has to go somewhere) */
	bool PutOnFloor(bool bMust);
	void Release();
	void ApplyPlace();
	void ShowLoad(float DeltaSeconds);
	ADailyCave* GetCave() const;
	void PourIn(ACH_Prisoner* Who);
	void StealFrom(ACH_Prisoner* Who);
	/** G-156: Finds and FindWear change together */
	void AddFind(uint8 Find, int32 Wear);
	void RemoveFind(int32 Index);

	float ShownFill = 0.f;
	int32 ShownFinds = -1;
	float NextOffer = 0.f;
};
