// Rocket Yard - G-361: a felled trunk. [E] takes wood from it (it falls into the same loose pieces as ever), [F] gets up on it: whoever walks on it
// rolls it, with all its wood, to the quota stand. The server moves it and decides who falls; the others follow its numbers.
// Walking on it: W faster, S slower and back, A and D lean. The lean is the balance and the steering at once. No bars: it is seen on the log that turns,
// on the arms and on the view that tilts.
#pragma once

#include "CoreMinimal.h"
#include "CollisionQueryParams.h"
#include "Engine/DataTable.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "RollingLog.generated.h"

class ACH_Prisoner;
class UCapsuleComponent;
class UStaticMeshComponent;
struct FRYSavedGoods;
struct FRYSeatGrips;

/** DT_RollingLog, row Default. Lengths in cm, speeds in cm/s */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FRYLogRules : public FTableRowBase
{
	GENERATED_BODY()

	// ---- walking on it
	/** How fast it gets for one, and for two who walk alike */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Walk") float TopSpeed = 330.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Walk") float PairTopSpeed = 540.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Walk") float BackSpeed = 90.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Walk") float Faster = 170.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Walk") float Brake = 260.f;
	/** Lost each second when nobody walks: with somebody on it, and rolling alone */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Walk") float Drag = 60.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Walk") float DragAlone = 55.f;
	/** Pull of a slope straight down; uphill only this share of it works against somebody who walks */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Walk") float SlopePull = 700.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Walk") float UphillShare = 0.35f;
	/** A slope that pulls less than this he holds with his feet until he walks */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Walk") float HoldPull = 230.f;
	/** Faster than this the feet do not keep up: it runs away from under him, sooner the faster it is */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Walk") float FeetSpeed = 440.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Walk") float PairFeetSpeed = 640.f;
	/** So many cm it may run ahead before he is off */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Walk") float FeetReach = 130.f;

	// ---- balance: 0 upright, 1 he falls
	/** How hard a lean grows by itself, standing and at TopSpeed */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Balance") float ToppleSlow = 1.2f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Balance") float ToppleFast = 3.2f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Balance") float Steadiness = 2.2f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Balance") float LeanPush = 4.2f;
	/** The log's own wobble at TopSpeed */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Balance") float Wobble = 1.3f;
	/** The ankles hold this much lean without a key */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Balance") float AnkleLean = 0.12f;
	/** Degrees a second it turns at a full lean */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Balance") float SteerDegrees = 105.f;
	/** What the body and the view tilt at a full lean */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Balance") float BodyDegrees = 24.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Balance") float ViewDegrees = 11.f;

	// ---- stones and walls
	/** A stone throws it up from this speed on; how high (cm/s) and how hard that shakes him at TopSpeed */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Bumps") float HopFrom = 110.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Bumps") float HopUp = 190.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Bumps") float HopKnock = 1.1f;
	/** Against a wall faster than this he flies off */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Bumps") float WallThrow = 300.f;

	// ---- two on it
	/** Seconds out of step until both fall, and back in step until that is forgotten */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Two") float OutOfStepSeconds = 1.7f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Two") float InStepSeconds = 1.f;

	// ---- people in its way
	/** Whoever faces it stops it with his foot up to this speed */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "People") float StopSpeed = 260.f;
	/** From this speed on it knocks people over */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "People") float HitSpeed = 140.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "People") float DownSeconds = 1.8f;
	/** So many trunks lie on the island; the oldest falls into its pieces */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "People") int32 MostLogs = 10;

	static const FRYLogRules& Get();
};

/** One man's balance on it; only arithmetic (RollingLogTest.cpp plays it without a game) */
struct ROCKETYARD_API FRYLogBalance
{
	/** -1 falls to the left .. 1 falls to the right */
	float Lean = 0.f;
	float LeanSpeed = 0.f;
	/** 0 the feet keep up .. 1 it has run away from under him */
	float Behind = 0.f;

	/** Side = his keys, Wobble = -1..1. True = he falls now */
	bool Step(const FRYLogRules& Rules, float Speed, float FeetSpeed, float Side, float Wobble, float Dt);
	void Knock(float By) { LeanSpeed += By; }

	/** The log's speed after Dt. Walk = his keys (of two: their mean), Slope = how much it goes up ahead (sine) */
	static float NextSpeed(const FRYLogRules& Rules, float Speed, int32 Riders, float Walk, bool bInStep, float Slope, float Dt);
	static float WobbleAt(double Time, float Seed);
};

/** Where it is, for the others */
USTRUCT()
struct FRYLogMotion
{
	GENERATED_BODY()

	/** The middle of the log */
	UPROPERTY() FVector_NetQuantize10 At = FVector::ZeroVector;
	UPROPERTY() float Yaw = 0.f;
	/** Its right end is higher (degrees) */
	UPROPERTY() float Tilt = 0.f;
	UPROPERTY() float Speed = 0.f;
	UPROPERTY() float Turn = 0.f;
	UPROPERTY() float LeanLeft = 0.f;
	UPROPERTY() float LeanRight = 0.f;
	/** Server time of the numbers above */
	UPROPERTY() float Time = 0.f;
};

UENUM()
enum class ERYLogFx : uint8 { Bump, Hop, Stop, Break, Splash };

UCLASS()
class ROCKETYARD_API ARollingLog : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ARollingLog();

	static constexpr double Radius = 27.0;
	static constexpr double HalfLength = 105.0;
	static constexpr int32 NumSeats = 2;

	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYUse GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const override;
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override;

	/** Server: a trunk with so much wood lies there, its long side along Where's X. Null when there is no room for one: then the wood has to lie loose */
	static ARollingLog* Lay(UWorld* World, const FTransform& Where, int32 Wood);
	/** Server: those that lie here with nobody on them fall into their pieces */
	static void BreakNear(const UWorld* World, const FVector& Where, double Reach);
	/** Their wood, as loose pieces */
	static void AddToSave(const UWorld* World, TArray<FRYSavedGoods>& Out);

	static ARollingLog* RiddenBy(const ACH_Prisoner* Who);
	/** The log he looks at and could get up on now; the server and his own machine ask the same */
	static ARollingLog* ToMount(const ACH_Prisoner* Who);
	/** Server: he gets up on it. Who and how far: ToMount. How often: the clock of both keys */
	void Mount(ACH_Prisoner* Who);
	/** Server: he jumps off */
	void LeaveKey(ACH_Prisoner* Who);
	/** Server: what he presses. Who: only somebody who is on it. How often: 40 a second, the rest is dropped */
	void ServerWish(ACH_Prisoner* From, float Walk, float Side);
	/** His own machine: his keys in this frame */
	void AddLocalWish(FVector2D InWish) { LocalWish = InWish; }

	/** What the screen says while he is on it and it hardly moves */
	static FText HandsPrompt(const ACH_Prisoner* Who);
	/** Where his eyes are, from the soles */
	static FVector GetSeatEye() { return FVector(-82.0, 0.0, 168.0); }
	/** Degrees the view of somebody on it is tilted by */
	static float ViewTilt(const AActor* Who);
	/** How fast his feet go, forwards: he walks backwards on a log that rolls ahead, or he would go over it */
	float GetFeetSpeed() const { return -Shown.Speed; }
	/** Everybody's view of his arms: the way of both upper arms and both forearms, in the world */
	void GetArms(const ACH_Prisoner* Who, FVector OutUpper[2], FVector OutFore[2]) const;
	/** His own view of them */
	void FillGrips(const ACH_Prisoner* Who, FRYSeatGrips& Out) const;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Log") int32 GetWood() const { return Wood; }
	UFUNCTION(BlueprintPure, Category = "RocketYard|Log") float GetSpeed() const { return HasAuthority() ? Now_.Speed : Shown.Speed; }
	UFUNCTION(BlueprintPure, Category = "RocketYard|Log") int32 CountRiders() const;
	/** 0 = the one on its left end, 1 = right */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Log") float GetLean(int32 Seat) const { return Seat == 0 ? Shown.LeanLeft : Shown.LeanRight; }

	// ---- tests
	/** Server: lays a trunk there, its long side along Yaw */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test", meta = (WorldContext = "WorldContext"))
	static ARollingLog* Debug_Lay(const UObject* WorldContext, FVector Where, float Yaw, int32 InWood);
	/** Server: the key of somebody without a hand on the keyboard */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test") void Debug_Mount(ACH_Prisoner* Who);
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test") void Debug_Leave(ACH_Prisoner* Who) { LeaveKey(Who); }
	/** Server: somebody steady walks there by himself (0 = off); he steers towards Goal */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test") void Debug_Walker(bool bOn, FVector Goal) { bDebugWalker = bOn; DebugGoal = Goal; }
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test") void Debug_Roll(float Speed);
	/** Any machine: these keys are held here until it is called again */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test") void Debug_Hold(float Walk, float Side) { DebugHeld = FVector2D(Side, Walk); }

protected:
	UPROPERTY(VisibleAnywhere, Category = "Log") TObjectPtr<USceneComponent> RootScene;
	UPROPERTY(VisibleAnywhere, Category = "Log") TObjectPtr<UCapsuleComponent> Solid;
	/** Turns; the model hangs on it */
	UPROPERTY(VisibleAnywhere, Category = "Log") TObjectPtr<USceneComponent> Spinner;
	UPROPERTY(VisibleAnywhere, Category = "Log") TObjectPtr<UStaticMeshComponent> Trunk;
	/** The soles of whoever is on it */
	UPROPERTY(VisibleAnywhere, Category = "Log") TArray<TObjectPtr<USceneComponent>> Seats;

	UPROPERTY(Replicated) int32 Wood = 3;
	UPROPERTY(ReplicatedUsing = OnRep_Motion) FRYLogMotion Motion;
	/** In the sea: it goes down */
	UPROPERTY(Replicated) bool bSunk = false;

	UFUNCTION() void OnRep_Motion();
	UFUNCTION(NetMulticast, Unreliable) void Multicast_Fx(ERYLogFx What, FVector_NetQuantize Where, float Strength);

private:
	/** The server's own */
	FRYLogMotion Now_;
	/** What this machine draws */
	FRYLogMotion Shown;
	bool bPlaced = false;

	struct FRider
	{
		FRYLogBalance Balance;
		float Walk = 0.f, Side = 0.f;
		double WishAt = -100.0, BudgetAt = 0.0, UpAt = -100.0;
		float Budget = 0.f, Seed = 0.f;
	};
	FRider Riders[NumSeats];
	TWeakObjectPtr<ACH_Prisoner> Follows[NumSeats];
	TMap<TWeakObjectPtr<AController>, double> LastUse;
	TMap<TWeakObjectPtr<AActor>, double> HitAt;
	FVector2D LocalWish = FVector2D::ZeroVector;
	double NextWish = 0.0, NextThud = 0.0, NextHop = 0.0, NextSea = 0.0, BornAt = 0.0;
	float FallSpeed = 0.f, Slope = 0.f, OutOfStep = 0.f, StillFor = 0.f;
	bool bResting = true;
	/** Where it last had room */
	FVector FreeAt = FVector::ZeroVector;
	float FreeYaw = 0.f, FreeTilt = 0.f;
	/** Drawing */
	float Spin = 0.f, LastYaw = 0.f, TurnedSince = 0.f, SeatAt[NumSeats] = { -50.f, 50.f };
	bool bDebugWalker = false;
	FVector2D DebugHeld = FVector2D::ZeroVector;
	FVector DebugGoal = FVector::ZeroVector;

	ACH_Prisoner* InSeat(int32 Seat) const;
	int32 SeatOf(const ACH_Prisoner* Who) const;
	bool WasUsedNow(AController* Who);
	bool LooksAt(const ACH_Prisoner* Who) const;
	float ServerTime() const;
	FVector Ahead(float Yaw) const { return FRotator(0.f, Yaw, 0.f).Vector(); }

	FCollisionQueryParams QueryParams() const;
	bool Blocked(const FVector& From, const FVector& To, float Yaw, float Tilt, const FCollisionQueryParams& Params, FHitResult& Out) const;
	/** Height of the log's middle when it lies there, and its tilt; false = no ground below */
	bool Ground(const FVector& At, float Yaw, const FCollisionQueryParams& Params, double& OutZ, float& OutTilt) const;

	void ServerTick(float Dt);
	void SubStep(float Dt, const FCollisionQueryParams& Params);
	void ServerHits();
	bool ServerSea();
	void DebugWalk(int32 Seat, float Dt);
	/** Off it, thrown */
	void Drop(int32 Seat, const FVector& Way, const TCHAR* Words);
	/** Into loose pieces round it; Taker gets the first one into his free hands */
	void BreakUp(ACH_Prisoner* Taker);
	void Send(bool bAtOnce);
	void GuestFollow(float Dt);
	void Show(float Dt);
};
