// Rocket Yard - G-79: the island's tuktuk. One prisoner drives, one sits beside him, the goods of the bags go on the bed
// and from there straight into the quota box when it is parked beside it.
// The server drives it from the driver's wish (gas, steering), without physics simulation: three ground traces and one box
// sweep. The driver's own machine works the same steps out ahead, so that a guest does not feel the delay, and is pulled
// towards the server's answer. What lies on the bed is a list; the logs and crates one sees are only shown.
#pragma once

#include "CoreMinimal.h"
#include "Core/InteractableInterface.h"
#include "Core/RocketYardTypes.h"
#include "Engine/DataTable.h"
#include "GameFramework/Actor.h"
#include "Tuktuk.generated.h"

class ACharacter;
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
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Drive") float SteerSlow = 36.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Drive") float SteerFast = 10.f;
	/** Part of the top speed that is left with a full bed */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Drive") float FullLoadPace = 0.75f;
	/** Pieces the bed holds */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Load") int32 Capacity = 120;
	/** Pieces one use of [E] takes back into the bag */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Load") int32 TakeBack = 5;
	/** The quota box reaches this far for a parked tuktuk (cm) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Load") float DeliverRange = 900.f;
	/** Where it stands at first, and after it was fished out of the sea */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Place") FVector Park = FVector::ZeroVector;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Place") float ParkYaw = 0.f;
};

UENUM(BlueprintType)
enum class ETuktukGoods : uint8 { Log, Corn, Fish, Stone, Crate };

/** DT_TuktukGoods: how a kind of goods looks on the bed. Row = item id, "Other" for all the rest */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FTuktukGoodsRow : public FTableRowBase
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Load") ETuktukGoods Look = ETuktukGoods::Crate;
	/** Pieces that one log, basket or crate stands for */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Load") int32 PerPiece = 10;
};

/** Where it is and how it moves */
struct FTuktukSim
{
	FVector At = FVector::ZeroVector;
	FQuat Rot = FQuat::Identity;
	float Speed = 0.f;
	/** Front wheel in degrees, + = to the right */
	float Steer = 0.f;
	float FallSpeed = 0.f;
	bool bGrounded = true;
};

USTRUCT()
struct FTuktukMotion
{
	GENERATED_BODY()

	UPROPERTY() FVector_NetQuantize10 At = FVector::ZeroVector;
	UPROPERTY() FRotator Rot = FRotator::ZeroRotator;
	UPROPERTY() float Speed = 0.f;
	UPROPERTY() float Steer = 0.f;
	/** Server time of the numbers above */
	UPROPERTY() float Time = 0.f;
	/** The last wish of the driver that is in them, and how long before Time it came */
	UPROPERTY() uint8 WishId = 0;
	UPROPERTY() float SinceWish = 0.f;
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

	/** [E] on the cab: get in. [E] on the bed: put the goods of the bag on it, or take some back */
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override;

	/** The tuktuk this prisoner sits in */
	static ATuktuk* RiddenBy(const ACH_Prisoner* Prisoner);
	/** HUD: what the keys do for somebody who sits in it; empty for everybody else */
	static FText HandsPrompt(const ACH_Prisoner* Prisoner);
	/** Server, once a game */
	static void SpawnParked(UWorld* World);

	bool IsDriver(const ACH_Prisoner* Prisoner) const;
	ACH_Prisoner* InSeat(int32 Seat) const;
	/** The eyes of whoever sits in it, from his feet */
	static FVector GetSeatEye() { return FVector(4.0, 0.0, 108.0); }

	/** Driver's machine: this frame's keys (X = right, Y = gas) */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Tuktuk")
	void AddLocalWish(FVector2D Wish);

	/** Server: the driver's wish. Whatever he sends, the server moves the tuktuk with its own clock and speeds */
	void ServerWish(ACH_Prisoner* From, uint8 Id, float Gas, float Turn);
	/** Server: [E] of somebody who sits in it: the driver honks, the other one gets off */
	void SeatKey(ACH_Prisoner* Rider);
	/** Server: gets off beside it, on the side with room */
	void GetOff(ACH_Prisoner* Rider);

	/** Server: brings what the quota still wants from the bed; returns the quota points */
	int32 DeliverTo(const AActor* Box);
	UFUNCTION(BlueprintPure, Category = "RocketYard|Tuktuk")
	int32 CountLoad() const;
	const TArray<FInventoryItemData>& GetLoad() const { return Load; }
	/** Server: from a save */
	void SetLoad(const TArray<FInventoryItemData>& InLoad);

	const FTuktukRow& Settings() const;
	UFUNCTION(BlueprintPure, Category = "RocketYard|Tuktuk")
	float GetSpeed() const { return Now_.Speed; }

	/** Tests and pictures, server: puts it somewhere at once */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Tuktuk")
	void DebugPut(FVector Where, float Yaw);
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Tuktuk")
	void DebugLoad(FName ItemId, int32 Count);

	static constexpr int32 NumSeats = 2; // 0 = driver
	static constexpr int32 MaxPieces = 12;

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Tuktuk") TObjectPtr<USceneComponent> RootScene;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Tuktuk") TObjectPtr<UStaticMeshComponent> Cab;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Tuktuk") TObjectPtr<UStaticMeshComponent> Bed;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Tuktuk") TObjectPtr<UStaticMeshComponent> Gate;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Tuktuk") TObjectPtr<UStaticMeshComponent> Bar;
	/** Front, left, right */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Tuktuk") TArray<TObjectPtr<UStaticMeshComponent>> Wheels;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Tuktuk") TArray<TObjectPtr<USceneComponent>> Seats;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Tuktuk") TArray<TObjectPtr<UStaticMeshComponent>> Pieces;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Tuktuk") TObjectPtr<USpotLightComponent> HeadLight;
	/** What the detector at the bridge notices: the riders' own bodies have no collision while they sit */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Tuktuk") TObjectPtr<UBoxComponent> Sensor;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Tuktuk") TObjectPtr<UAudioComponent> Engine;

	UPROPERTY() TArray<TObjectPtr<UStaticMesh>> GoodsMeshes;
	UPROPERTY() TObjectPtr<UDataTable> Table;
	UPROPERTY() TObjectPtr<UDataTable> GoodsTable;
	UPROPERTY() TObjectPtr<USoundBase> HornSound;
	UPROPERTY() TObjectPtr<USoundAttenuation> FarSound;

	UPROPERTY(ReplicatedUsing = OnRep_Motion) FTuktukMotion Motion;
	UPROPERTY(ReplicatedUsing = OnRep_Load) TArray<FInventoryItemData> Load;

	UFUNCTION() void OnRep_Motion();
	UFUNCTION() void OnRep_Load();
	UFUNCTION(NetMulticast, Unreliable) void Multicast_Horn();
	UFUNCTION(NetMulticast, Unreliable) void Multicast_Bump(FVector_NetQuantize Loc, float Strength);

private:
	/** One step; the same on the server and on the driver's machine. Returns how hard it ran into something (cm/s) */
	float Step(FTuktukSim& S, float Gas, float Turn, bool bHandBrake, float Dt) const;
	float SubStep(FTuktukSim& S, float Gas, float Turn, bool bHandBrake, float Dt) const;
	void Settle(FTuktukSim& S, float Dt, bool bAtOnce) const;
	bool Blocked(const FVector& From, const FVector& To, const FQuat& Rot, FHitResult& Out) const;
	struct FCollisionQueryParams QueryParams() const;

	void ServerTick(float Dt);
	void ServerHits();
	void ServerSea();
	void GuestDrive(float Dt);
	void GuestFollow(float Dt);
	void Show(float Dt);
	void ShowLoad();
	void Send(bool bNow);
	bool PutOn(ACH_Prisoner* Who);
	bool TakeOff(ACH_Prisoner* Who);
	bool WasUsedNow(AController* Who);
	/** Would [E] put something of this bag on the bed */
	static bool IsGoods(const FInventoryItemData& Item);
	bool HasGoods(const ACH_Prisoner* Who) const;
	/** true = he looks at the bed, false = at the cab */
	bool LooksAtBed(const ACH_Prisoner* Who, bool& bOutBed) const;
	float ServerTime() const;

	/** This machine's place of the tuktuk */
	FTuktukSim Now_;
	bool bPlaced = false;
	float LastYaw = 0.f;
	float Rolled = 0.f;
	float GateOpen = 0.f;
	float NextSmoke = 0.f;

	// driver's machine
	FVector2D LocalWish = FVector2D::ZeroVector;
	struct FPast { double Time; FVector At; float Yaw; float Speed; };
	TArray<FPast> Past;
	double SentAt[256] = {};
	uint8 WishId = 0;
	double NextWish = 0.0;
	bool bWasDriving = false;

	// server
	FVector2D Wish = FVector2D::ZeroVector;
	uint8 LastWishId = 0;
	double WishAt = -100.0;
	double WishBudgetAt = 0.0;
	float WishBudget = 0.f;
	float StillFor = 0.f;
	float NextSeaCheck = 0.f;
	/** Places on dry land, a second apart, the oldest first: where it comes back to from the sea */
	TArray<FTransform> Dry;
	float NextDry = 0.f;
	float SeaZ = -BIG_NUMBER;
	TMap<TWeakObjectPtr<ACharacter>, float> HitAt;
	TMap<TWeakObjectPtr<AController>, double> LastUse;
};
