// Rocket Yard - G-45: the braked mine cart of the daily cave and its hopper.
// Down it rolls by itself, faster and faster: whoever stands at the brake holds [E]. A bend taken too fast tips it over.
// Up it is pushed from behind. The hopper comes off the chassis, is carried away and emptied at the upper station.
// The server moves the cart along the track; the others follow its place and speed. Nobody sends more than "this key".
// G-174: whoever leans on it takes it along at his pace, up and down; without hands and riders the brake catches by itself.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "BrakeCart.generated.h"

class ATuktuk;
class ACaveHopper;
class ACH_Prisoner;
class ADailyCave;
class UBoxComponent;
class UMaterialInstanceDynamic;
class USoundBase;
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
	/** G-174: nobody set it, it caught by itself: whoever pushes the cart frees it. false = set by hand, it holds against pushing too */
	UPROPERTY() bool bLoose = true;
	/** Somebody pulls the brake right now */
	UPROPERTY() bool bBraking = false;
	/** Lies on its side: -1 or 1; 0 = stands on the rails */
	UPROPERTY() int8 Tipped = 0;
	/** How often somebody has already heaved at the fallen cart */
	UPROPERTY() uint8 Heaves = 0;
	/** G-230: somebody strains against it alone and it is too full for him: 1 = he wants it downhill, -1 = uphill, 0 = nobody does */
	UPROPERTY() int8 Stuck = 0;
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
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override; // RYKeyPlaces.cpp
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override;
	virtual ERYUse GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const override;

	/** Line for somebody who rides the cart, leans on it or carries the hopper; empty for everybody else */
	static FText HandsPrompt(const ACH_Prisoner* Prisoner);
	/** The cart this prisoner sits in or stands on the step of */
	static ABrakeCart* RiddenBy(const ACH_Prisoner* Prisoner);

	/** G-73: true while he pushes a cart. Good for every machine: his own knows it at once, the others hear it from the server */
	static bool GetPushHold(const ACH_Prisoner* Who, FRYPushHold& Out);
	/** G-174: the cart he leans on right now, as far as this machine knows */
	static ABrakeCart* PushedBy(const ACH_Prisoner* Who);
	/** G-174: the cart whose brake is his [E] while he leans on it, from either end; null when somebody stands at the brake or [E] does
	 *  something to what he looks at */
	static ABrakeCart* BrakeInHands(const ACH_Prisoner* Who);
	/** G-230, his own machine and the server with the same moves: whoever pushes goes at the cart's pace and stays at his place of its edge. Else the iron he presses against leads him
	 *  off to the side, the sooner the slower the cart is. He steers away with his own steps */
	static void Steady(const ACH_Prisoner* Who, const FVector& Wish, FVector& InOutVelocity);
	/** G-174, server: [E] of somebody who leans on a cart */
	static void PushKey(ACH_Prisoner* Who);

	/** Server: the [E] key of somebody who rides (the brakeman holds it; G-174: with nobody on the step whoever sits in the tub) */
	void SeatKey(ACH_Prisoner* Rider, bool bDown);
	/** Server: gets off beside the track */
	void GetOff(ACH_Prisoner* Rider);
	/** Server: a free place in the hopper */
	bool Ride(ACH_Prisoner* Prisoner);
	bool HasFreeSeat() const;
	/** G-241: the golden toilet stands in the tub: nobody else finds a place there, and the tub stays on */
	class ACaveOddity* GetToilet() const;
	/** G-241: the tub is on the cart, the cart stands, and nobody and nothing big is in it */
	bool HasRoomForToilet() const;
	/** ... where the middle of a toilet so high goes, seen from the chassis; the stone in the tub lifts it a little */
	FTransform PlaceForToilet(double HalfHeight) const;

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

	/** G-174, tests: where it is on the track (cm, 0 = in the elevator), how fast it goes (> 0 = downhill), whether the brake is set */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Test") float GetAlong() const { return Motion.Along; }
	UFUNCTION(BlueprintPure, Category = "RocketYard|Test") float GetRollSpeed() const { return Motion.Speed; }
	UFUNCTION(BlueprintPure, Category = "RocketYard|Test") bool IsBrakeSet() const { return Motion.bLocked; }
	/** G-174, tests: set by hand: it holds against pushing too */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Test") bool IsBrakeSetByHand() const { return Motion.bLocked && !Motion.bLoose; }
	/** G-230, tests: 1 or -1 while somebody strains against it alone and it does not move */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Test") int32 GetStuck() const { return Motion.Stuck; }
	/** G-174, tests: how much the track falls there (cm/s per second along it) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Test") float GetPullAt(float Along) const;
	/** G-174, tests: the middle of a prisoner who stands Gap cm before one end of the cart, ready to push it */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Test") FVector GetPushPlace(bool bUphill, float Gap) const;
	/** G-174, tests, server: puts the cart onto the track, brake set by itself or by hand */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Test") void Debug_PlaceCart(float Along, bool bByHand);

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
	/** G-174: what a body meets at the two ends */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Cart") TArray<TObjectPtr<UBoxComponent>> EndPlates;
	/** Only for the crosshair */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Cart") TObjectPtr<UBoxComponent> BrakeAim;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Cart") TObjectPtr<UBoxComponent> StepAim;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Cart") TArray<TObjectPtr<USceneComponent>> Seats;

	/** G-230: iron that gives under the load, a dry wheel, and whoever strains against it */
	UPROPERTY() TArray<TObjectPtr<USoundBase>> LoadCreaks;
	UPROPERTY() TObjectPtr<USoundBase> WheelSqueak;
	UPROPERTY() TArray<TObjectPtr<USoundBase>> StrainVoices;

	UPROPERTY(Replicated) FCaveCartMotion Motion;
	/** G-73: who pushes right now */
	UPROPERTY(Replicated) TArray<TObjectPtr<ACH_Prisoner>> Pushing;

	/** A bump at the end of the track, a fall, a cart put back on its wheels */
	UFUNCTION(NetMulticast, Unreliable) void Multicast_Crash(FVector_NetQuantize Loc, float Strength);

private:
	/** RocketYard.BrakeCart */
	friend struct FRYBrakeCartProbe;

	void ServerMove(float DeltaSeconds);
	void ServerHits();
	/** Speed the people behind the cart can give it; the sign is the way they push. false = nobody leans on it */
	bool ServerPush(float& OutSpeed);
	/** He walks against one end of the cart: -1 = from behind (downhill), 1 = from the front, 0 = he does not. bAlready: he did just now */
	int32 PushSide(const ACH_Prisoner* Who, bool bAlready) const;
	/** G-230: he leans on the back of somebody who pushes at that end (what PushSide says of that one) */
	bool PushesBehind(const ACH_Prisoner* Who, const ACH_Prisoner* First, int32 Side) const;
	/** G-230: prisoners somebody plays right now */
	int32 NumPlayers() const;
	/** G-230: how full the tub on it is; 0 while it is away */
	float LoadOnWheels() const;
	/** G-230: what a heavy load sounds like, on every machine */
	void HearLoad();
	void TickPushers();
	/** G-174, server: the brake is on, by itself or by somebody's hand */
	void Catch(bool bByItself);
	/** G-174, server: the brake is off */
	void LetGo();
	/** G-174: [E] of this rider is the brake: he stands on the step, or sits in the tub while nobody stands there */
	bool HasBrake(const ACH_Prisoner* Rider) const;
	bool IsRidden() const;
	/** G-174: he stands or crouches on the cart */
	bool StandsOnIt(const ACH_Prisoner* Who) const;
	/** G-174, server: out of the way of the cart: to the side with room, nearer one first, or ahead of it. Side = how far he is from its middle */
	FVector OutOfWay(const ACH_Prisoner* Who, double Side, const FVector& Way, const FVector& Across, float Fast) const;
	/** G-174: one hears the shoe go on and off, on every machine */
	void HearBrake();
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
	float NextSqueak = 0.f;
	float NextGroan = 0.f;
	/** G-230: 0..1, how much of the strain is seen on the cart */
	float ShownStrain = 0.f;
	/** This machine's own prisoner has leaned on it until then */
	double OwnPushUntil = 0.0;
	/** 1 = set, 0 = off, -1 = not looked at yet */
	int8 HeardBrake = -1;

	/** G-230: where along the edge he leans, and when that was last asked */
	struct FLean { double Y = 0.0; double Time = -100.0; };
	TMap<TWeakObjectPtr<const ACH_Prisoner>, FLean> Leans;

	// server only
	float NextSend = 0.f;
	bool bKeyDown = false;
	/** G-174: whose key that is */
	TWeakObjectPtr<ACH_Prisoner> KeyOf;
	/** G-174: the last moment somebody leaned on it, the pace he wanted, and for how long he has been at it */
	double HandsAt = -100.0;
	float HandsSpeed = 0.f;
	float HandsFor = 0.f;
	/** G-230: the way of the one it is too heavy for; the last moment two pushed the same way, and which */
	int8 HeavyWay = 0;
	double TogetherAt = -100.0;
	int8 TogetherWay = 0;
	/** G-174: for how long it has stood with the brake off */
	float StoodFor = 0.f;
	/** G-174: the brake caught then */
	double CaughtAt = -100.0;
	/** G-174: somebody let it run without having it in his hands (the lever, the tremor); from the elevator only as far as the hall */
	bool bLetRun = false;
	bool bSprung = false;
	bool bHadBrakeman = false;
	TMap<TWeakObjectPtr<ACH_Prisoner>, double> HitAt;
	TSet<TWeakObjectPtr<ACH_Prisoner>> Pushers;
	TMap<TWeakObjectPtr<ACH_Prisoner>, double> PushedAt;
	TMap<TWeakObjectPtr<AController>, double> LastUse;
};

UENUM()
enum class EHopperPlace : uint8 { OnCart, Carried, OnFloor, OnCageFloor, OnTuktuk };

USTRUCT()
struct FCaveHopperPlace
{
	GENERATED_BODY()

	UPROPERTY() EHopperPlace Kind = EHopperPlace::OnCart;
	/** Floor: in the cave's (or the cage's) own coordinates */
	UPROPERTY() FVector At = FVector::ZeroVector;
	UPROPERTY() float Yaw = 0.f;
	UPROPERTY() TObjectPtr<ACH_Prisoner> Carrier;
	/** G-265: on whose bed it stands */
	UPROPERTY() TObjectPtr<ATuktuk> Tuktuk;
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
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override; // RYKeyPlaces.cpp
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override;
	virtual ERYUse GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const override;

	/** Server: [F] of the one who carries it: onto the cart, onto the bed of a tuktuk, down on the floor; at the quota stand it is emptied */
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
	/** G-80, server: the quota stand has counted every find and this much of the stone; the rest stays in it for tomorrow's quota */
	void TakeCounted(int32 CountedStone);
	/** G-80, server: the load of a saved game; G-156: InWear goes with InFinds, a save from before has none */
	void PutBack(int32 InStone, const TArray<uint8>& InFinds, const TArray<uint8>& InWear = TArray<uint8>());
	/** G-156: cracks of the find at this place of Finds */
	int32 GetFindWear(int32 Index) const { return FindWear.IsValidIndex(Index) ? FindWear[Index] : 0; }
	/** G-156: what the finds in it are worth, each with its own cracks */
	int32 FindsWorth() const;
	/** G-156: something can be put into it now: nobody carries it, the cart stands on its wheels */
	bool IsOpen() const;
	/** G-156: a thrown piece on its way from From to To goes through its opening; Slack = how much wider that is (cm) */
	bool IsHitBy(const FVector& From, const FVector& To, double Slack) const;
	int32 LoadNow() const { return Stone + Finds.Num() * 2; }
	int32 Room() const;
	float FillPart() const;
	EHopperPlace Where() const { return Spot.Kind; }
	ATuktuk* GetTuktuk() const { return Spot.Kind == EHopperPlace::OnTuktuk ? Spot.Tuktuk.Get() : nullptr; }
	/** 0 cart, 1 carried, 2 floor, 3 floor of the cage, 4 tuktuk */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Test") int32 GetPlaceNumber() const { return static_cast<int32>(Spot.Kind); }
	/** G-265: it stands on this tuktuk; nothing else has room beside it then */
	static ACaveHopper* OnBedOf(const ATuktuk* Tuktuk);
	/** G-265, server: a tuktuk takes it onto its empty bed */
	bool PutOnTuktuk(ATuktuk* Tuktuk);
	void PutOnCart();
	/** G-174: [E] does something to the point of it he looks at: his loot goes in, or he steals */
	bool WantsUseKey(const ACH_Prisoner* Who, const FVector& HitWorld) const;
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
	EHopperPlace NextPlace(ATuktuk** OutTuktuk = nullptr) const;
	/** G-265: the tuktuk whose bed he stands at; it stands still on its wheels */
	ATuktuk* TuktukAtHand() const;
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
