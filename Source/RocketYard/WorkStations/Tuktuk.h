// Rocket Yard - G-79: the island's tuktuk. G-102: one prisoner drives, one sits beside him, two behind them, the goods go on the
// bed (TuktukBed.cpp) and from there straight into the quota box when it is parked beside it.
// The server drives it from the driver's wish (gas, steering), without physics simulation: three ground traces and one box
// sweep. The driver's own machine works the same steps out ahead, so that a guest does not feel the delay, and is pulled
// towards the server's answer. What lies on the bed are the pieces of G-89 themselves, attached to it.
// G-90: turned sharply at speed it falls onto its side and throws off riders and load; [F] sets it up again.
#pragma once

#include "CoreMinimal.h"
#include "Core/InteractableInterface.h"
#include "Core/RocketYardTypes.h"
#include "Engine/DataTable.h"
#include "GameFramework/Actor.h"
#include "Tuktuk.generated.h"

class ACharacter;
class ACaveOddity;
class ACH_Prisoner;
class UAudioComponent;
class UBoxComponent;
class USoundAttenuation;
class USoundBase;
class USpotLightComponent;
class UStaticMesh;
class UStaticMeshComponent;

/** DT_Tuktuk, row "Default" */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FTuktukRow : public FTableRowBase
{
	GENERATED_BODY()

	/** cm/s */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Drive") float MaxSpeed = 900.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Drive") float ReverseSpeed = 280.f;
	/** cm/s per second */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Drive") float Acceleration = 380.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Drive") float Braking = 1000.f;
	/** Rolls out this quickly without gas */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Drive") float Drag = 240.f;
	/** Degrees at the front wheel: at walking pace, at full speed */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Drive") float SteerSlow = 44.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Drive") float SteerFast = 14.f;
	/** G-174: at full speed with a full bed; the weight on the tyres lets it turn in more tightly */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Drive") float SteerFastFull = 14.f;
	/** Part of the top speed that is left with a full bed */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Drive") float FullLoadPace = 0.75f;
	/** G-174: so much of the sideways pull of a bend (cm/s2) the tyres hold, empty and with a full bed; what is above it makes it slide outwards */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Grip") float GripEmpty = 100000.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Grip") float GripFull = 100000.f;
	/** cm/s sideways for every cm/s2 too much, the most of it, and how quickly it breaks away and is caught again (per second) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Grip") float SlideGain = 0.4f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Grip") float SlideMax = 130.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Grip") float SlideCatch = 5.f;
	/** G-90: sideways pull of a bend (cm/s2) that lifts the inner wheel: empty, with a full bed. G-146: the load holds it down */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Tip") float TipLimit = 625.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Tip") float TipLimitFull = 1100.f;
	/** How quickly it goes over then (degrees/s2 for every cm/s2 above the limit) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Tip") float TipQuick = 0.17f;
	/** Pieces the bed holds */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Load") int32 Capacity = 40;
	/** The quota box reaches this far for a parked tuktuk (cm) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Load") float DeliverRange = 900.f;
	/** Where it stands at first, and after it was fished out of the sea */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Place") FVector Park = FVector::ZeroVector;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Place") float ParkYaw = 0.f;
};

/** G-90 */
UENUM()
enum class ETuktukStand : uint8
{
	/** On its wheels, also while one of them is in the air */
	Wheels,
	/** Falls onto its side, or lies there */
	Down,
	/** Somebody sets it up again */
	Raising
};

/** Where it is and how it moves */
struct FTuktukSim
{
	FVector At = FVector::ZeroVector;
	FQuat Rot = FQuat::Identity;
	float Speed = 0.f;
	/** Front wheel in degrees, + = to the right */
	float Steer = 0.f;
	/** G-174: cm/s sideways in a bend, + = to its right */
	float Slip = 0.f;
	float FallSpeed = 0.f;
	bool bGrounded = true;
	/** G-90: degrees, + = towards its left side */
	float Tip = 0.f;
	float TipSpeed = 0.f;
	ETuktukStand Stand = ETuktukStand::Wheels;
};

USTRUCT()
struct FTuktukMotion
{
	GENERATED_BODY()

	UPROPERTY() FVector_NetQuantize10 At = FVector::ZeroVector;
	UPROPERTY() FRotator Rot = FRotator::ZeroRotator;
	UPROPERTY() float Speed = 0.f;
	UPROPERTY() float Steer = 0.f;
	UPROPERTY() float Slip = 0.f;
	/** Server time of the numbers above */
	UPROPERTY() float Time = 0.f;
	/** The last wish of the driver that is in them, and how long before Time it came */
	UPROPERTY() uint8 WishId = 0;
	UPROPERTY() float SinceWish = 0.f;
	UPROPERTY() float Tip = 0.f;
	UPROPERTY() ETuktukStand Stand = ETuktukStand::Wheels;
};

UCLASS()
class ROCKETYARD_API ATuktuk : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ATuktuk();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** [F] on the cab: get in, on the seat he looks at. [F] on the tailgate: open or shut it. [F] anywhere while it lies on its side: set it up. Pieces go on and off the bed by themselves (ACaveOddity::UseGoods) */
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override; // RYKeyPlaces.cpp
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override;
	virtual ERYUse GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const override;

	/** The tuktuk this prisoner sits in */
	static ATuktuk* RiddenBy(const ACH_Prisoner* Prisoner);
	/** HUD: what the keys do for somebody who sits in it; empty for everybody else */
	static FText HandsPrompt(const ACH_Prisoner* Prisoner);
	/** Server, once a game */
	static void SpawnParked(UWorld* World);

	bool IsDriver(const ACH_Prisoner* Prisoner) const;
	ACH_Prisoner* InSeat(int32 Seat) const;
	/** INDEX_NONE for somebody who does not sit in it */
	int32 SeatOf(const ACH_Prisoner* Prisoner) const;
	/** The steering wheel as it stands now: +Z = the side that faces the driver, +X = 12 o'clock, +Y = right (TuktukShape::HelmR) */
	const USceneComponent* GetHelm() const;

	/** The tuktuk whose tailgate he looks at and could open or shut; goods in his hands are no hindrance */
	static ATuktuk* GateInFront(const ACH_Prisoner* Who);
	/** "   [F] KAPAGI AC", behind the prompt of somebody who aims at the tailgate with goods in his hands; else empty */
	static FString GateHint(const ACH_Prisoner* Who);
	/** Server: opens or shuts the tailgate he looks at */
	void UseGate(ACH_Prisoner* Who);
	UFUNCTION(BlueprintPure, Category = "RocketYard|Tuktuk")
	bool IsGateOpen() const { return bGateOpen; }
	/** The eyes of whoever sits in it, from his feet */
	static FVector GetSeatEye() { return FVector(-16.0, 0.0, 110.0); }

	/** Driver's machine: this frame's keys (X = right, Y = gas) */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Tuktuk")
	void AddLocalWish(FVector2D Wish);

	/** Server: the driver's wish. Whatever he sends, the server moves the tuktuk with its own clock and speeds */
	void ServerWish(ACH_Prisoner* From, uint8 Id, float Gas, float Turn);
	/** Server: [E] of somebody who sits in it: the driver honks */
	void SeatKey(ACH_Prisoner* Rider);
	/** Server: [F] of somebody who sits in it */
	void LeaveKey(ACH_Prisoner* Rider);
	/** Server: gets off beside it, on the side with room; wherever it stands, he is never kept in it */
	void GetOff(ACH_Prisoner* Rider);

	/** Server: adds what lies on the bed, when it is parked beside the quota box */
	void BringTo(const AActor* Box, TArray<ACaveOddity*>& Out);
	UFUNCTION(BlueprintPure, Category = "RocketYard|Tuktuk")
	int32 CountLoad() const;
	UStaticMeshComponent* GetBed() const { return Bed; }
	/** It stands on its wheels and this point of it belongs to the bed */
	bool IsBedAt(const FVector& Point) const;
	/** The capacity is not used up */
	bool HasRoom() const;
	/** This point is between the boards, not on them */
	bool IsInside(const FVector& Point) const;
	/** G-102: the tidy place this piece would get on the bed (from the bed): as low and as far in front as there is one, or as near to Aim (world) */
	bool FindRoom(const ACaveOddity* Piece, const FVector* Aim, FTransform& OutOnBed) const;
	/** Server: puts it there; false = no room for it, or it does not stand on its wheels */
	bool Stow(ACaveOddity* Piece, const FVector* Aim = nullptr);
	/** Server: something left the bed; with the next frame what lay on it comes down */
	void RestackSoon();
	void Restack();
	/** Server: pieces of a save with their places on the bed; what does not fit there any more is stowed anew */
	void StowSaved(const TArray<TPair<ACaveOddity*, FTransform>>& Pieces);
	/** Server: onto the ground beside it */
	void PutBeside(ACaveOddity* Piece) const;
	/** The ground beside the bed, for what does not lie still on it. false = this point is not over a tuktuk, or there is no ground */
	static bool FindGroundBeside(const UWorld* World, const FVector& Over, const AActor* Ignored, FVector& OutGround);
	UFUNCTION(BlueprintPure, Category = "RocketYard|Tuktuk")
	float GetTip() const { return Now_.Tip; }
	UFUNCTION(BlueprintPure, Category = "RocketYard|Tuktuk")
	bool IsOnItsSide() const { return Now_.Stand == ETuktukStand::Down; }
	/** Then it keeps its load in order */
	bool IsOnWheels() const { return Now_.Stand == ETuktukStand::Wheels; }
	/** Server: from a save older than G-89 */
	void SetLoad(const TArray<FInventoryItemData>& InLoad);

	const FTuktukRow& Settings() const;
	UFUNCTION(BlueprintPure, Category = "RocketYard|Tuktuk")
	float GetSpeed() const { return Now_.Speed; }
	/** G-174: cm/s sideways, + = to its right */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Tuktuk")
	float GetSlip() const { return Now_.Slip; }

	/** Tests and pictures, server: puts it somewhere at once */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Tuktuk")
	void DebugPut(FVector Where, float Yaw);
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Tuktuk")
	void DebugLoad(FName ItemId, int32 Count);

	static constexpr int32 NumSeats = 4; // 0 = driver, 1 = beside him, 2 and 3 = behind them

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Tuktuk") TObjectPtr<USceneComponent> RootScene;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Tuktuk") TObjectPtr<UStaticMeshComponent> Cab;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Tuktuk") TObjectPtr<UStaticMeshComponent> Bed;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Tuktuk") TObjectPtr<UStaticMeshComponent> Gate;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Tuktuk") TObjectPtr<UStaticMeshComponent> Chain;
	/** The fork with the front mudguard */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Tuktuk") TObjectPtr<UStaticMeshComponent> Bar;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Tuktuk") TObjectPtr<UStaticMeshComponent> Helm;
	/** Front, left, right */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Tuktuk") TArray<TObjectPtr<UStaticMeshComponent>> Wheels;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Tuktuk") TArray<TObjectPtr<USceneComponent>> Seats;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Tuktuk") TObjectPtr<USpotLightComponent> HeadLight;
	/** What the detector at the bridge notices: the riders' own bodies have no collision while they sit */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Tuktuk") TObjectPtr<UBoxComponent> Sensor;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Tuktuk") TObjectPtr<UAudioComponent> Engine;

	UPROPERTY() TObjectPtr<UDataTable> Table;
	UPROPERTY() TObjectPtr<USoundBase> HornSound;
	UPROPERTY() TObjectPtr<USoundAttenuation> FarSound;

	UPROPERTY(ReplicatedUsing = OnRep_Motion) FTuktukMotion Motion;
	/** It stays as they leave it, on the way too */
	UPROPERTY(Replicated) bool bGateOpen = false;

	UFUNCTION() void OnRep_Motion();
	UFUNCTION(NetMulticast, Unreliable) void Multicast_Horn();
	UFUNCTION(NetMulticast, Unreliable) void Multicast_Bump(FVector_NetQuantize Loc, float Strength);

private:
	/** RocketYard.TuktukGuest: measures a guest at the wheel */
	friend struct FRYTuktukGuestProbe;

	/** One step; the same on the server and on the driver's machine. Returns how hard it ran into something (cm/s) */
	float Step(FTuktukSim& S, float Gas, float Turn, bool bHandBrake, float Dt) const;
	float SubStep(FTuktukSim& S, float Gas, float Turn, bool bHandBrake, float Dt) const;
	void Settle(FTuktukSim& S, float Dt, bool bAtOnce) const;
	bool Blocked(const FVector& From, const FVector& To, const FQuat& Rot, FHitResult& Out) const;
	struct FCollisionQueryParams QueryParams() const;
	/** G-174: a small plant that has a body (TuktukRules::GivesWay) */
	static bool IsPlant(const UPrimitiveComponent* What);
	friend class ARollingLog; // G-361: the same bushes give way to it
	/** G-174: it ran into one it did not know yet: from now on it drives through this one too */
	bool MeetsPlant(const FHitResult& Hit) const;
	/** G-174: what the tyres throw up while it slides, and the leaves of a bush it goes through */
	void ShowRoad(const FTransform& At);

	void ServerTick(float Dt);
	void ServerHits();
	void ServerSea();
	void GuestDrive(float Dt);
	void GuestFollow(float Dt);
	void Show(float Dt);
	/** G-90: one step of leaning over, falling or being set up */
	void Lean(FTuktukSim& S, float Dt) const;
	/** Its place with the lean: it turns about the wheel it still stands on */
	static FTransform PlaceOf(const FTuktukSim& S);
	/** Server: throws off load and riders on the way down */
	void ServerTip();
	void ThrowLoad();
	float LoadShare() const;
	void Send(bool bNow);
	bool WasUsedNow(AController* Who);
	bool LooksAt(const ACH_Prisoner* Who, FHitResult& Out) const;
	/** Belongs this point of it to the bed, not to the cab? Also while it lies on its side */
	bool IsBehindCab(const FVector& Point) const;
	/** The free seat nearest to this point, INDEX_NONE when all are taken */
	int32 FreeSeatNear(const FVector& Point) const;
	void ToggleGate(ACH_Prisoner* Who);
	void ShowGate(float Dt);
	float ServerTime() const;

	/** This machine's place of the tuktuk */
	FTuktukSim Now_;
	bool bPlaced = false;
	/** Part of the capacity that is on it, once a frame */
	float Full = 0.f;
	float LastYaw = 0.f;
	float Rolled = 0.f;
	/** The tailgate on this machine: degrees, 0 = shut, 90 = it hangs level in its chains */
	float GateAngle = 0.f;
	float GateSpeed = 0.f;
	int32 GateKnocks = 0;
	bool bGateShown = false;
	bool bGateWasOpen = false;
	/** People pass through it: while it swings, and until nobody stands in it any more */
	bool bGateSoft = false;
	float NextSmoke = 0.f;
	double NextSkid = 0.0;
	double NextRustle = 0.0;
	/** G-135, G-174: it drives through these. The bushes of the map, and whatever small plant it meets */
	mutable TArray<TWeakObjectPtr<UPrimitiveComponent>> Plants;

	// driver's machine
	FVector2D LocalWish = FVector2D::ZeroVector;
	struct FPast { double Time; FVector At; float Yaw; float Speed; };
	TArray<FPast> Past;
	double SentAt[256] = {};
	/** G-110: the time he has driven here, in the steps of the simulation: the server counts a wish in the same way */
	double Clock = 0.0;
	/** G-110: what is still missing to the server's place. It is made good a little in every frame: in jumps, thirty times a second, the
	 *  whole view would shake */
	FVector OwedAt = FVector::ZeroVector;
	float OwedYaw = 0.f;
	float OwedSpeed = 0.f;
	void ShiftBy(const FVector& Off, float YawOff, float SpeedOff);
	uint8 WishId = 0;
	double NextWish = 0.0;
	bool bWasDriving = false;

	// server
	FVector2D Wish = FVector2D::ZeroVector;
	uint8 LastWishId = 0;
	double WishAt = -100.0;
	/** G-110: for how long it has driven with this wish */
	float WishHeld = 0.f;
	bool bNewWish = false;
	double WishBudgetAt = 0.0;
	float WishBudget = 0.f;
	float StillFor = 0.f;
	double NextGate = 0.0;
	bool bRestack = false;
	bool bThrown = false;
	bool bLanded = false;
	float NextSeaCheck = 0.f;
	/** Places on dry land, a second apart, the oldest first: where it comes back to from the sea */
	TArray<FTransform> Dry;
	float NextDry = 0.f;
	float SeaZ = -BIG_NUMBER;
	TMap<TWeakObjectPtr<ACharacter>, float> HitAt;
	TMap<TWeakObjectPtr<AController>, double> LastUse;
	/** G-112: when the seat was taken */
	double TakenAt[NumSeats] = { -100.0, -100.0, -100.0, -100.0 };

	/** Who moves after the tuktuk now, on every machine */
	TWeakObjectPtr<ACH_Prisoner> Follows[NumSeats];

	/** RocketYard.TuktukSeat: lays it on its side */
	friend struct FRYTuktukSeatProbe;
	/** RocketYard.TuktukGrip: drives it with an empty and with a full bed */
	friend struct FRYTuktukGripProbe;
};
