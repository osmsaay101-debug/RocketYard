// Rocket Yard - G-164: a shark on the fishing line. It leaps ashore, thrashes about for a while and strikes with its tail; whoever is behind
// it lies on the ground then. Punched often enough ([F], the shove) it is out cold and is opened with the scalpel (AFishSurgery), else it
// flops back into the sea. The server decides; everybody draws it from the state and the server's clock. The numbers are in DT_SeaShark.
#pragma once

#include "CoreMinimal.h"
#include "Core/InteractableInterface.h"
#include "Core/RocketYardTypes.h"
#include "Engine/DataTable.h"
#include "Engine/NetSerialization.h"
#include "GameFramework/Actor.h"
#include "Tactile/RYTactileFX.h"
#include "SeaShark.generated.h"

class ACH_Prisoner;
class AFishSurgery;
class UCapsuleComponent;
class UMaterialInstanceDynamic;
class UProceduralMeshComponent;
class UStaticMeshComponent;

/** The one row ("Default") of DT_SeaShark. Lengths are those of a shark of average weight, a heavier one is longer */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FSeaSharkRow : public FTableRowBase
{
	GENERATED_BODY()

	/** Out of the water: seconds in the air, how high (cm), and how far from the angler it comes down */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Leap") float LeapSeconds = 0.8f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Leap") float LeapHeight = 300.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Leap") float LandNear = 275.f;
	/** The crash for the guards' ears: 1 = as loud as a line that tears */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Leap") float Noise = 1.f;

	/** So long it stays on the shore */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tail") float ThrashSeconds = 12.f;
	/** From one wind-up to the next */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tail") float SwingEveryMin = 2.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tail") float SwingEveryMax = 2.6f;
	/** The tail is drawn back this long, then it comes round */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tail") float WindUpSeconds = 0.55f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tail") float SweepSeconds = 0.22f;
	/** From the middle of the tail half, behind the middle of the body only (cm) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tail") float TailReach = 220.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tail") float TailThrow = 620.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tail") float TailLift = 300.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tail") float KnockSeconds = 2.5f;
	/** The mouth: how far before the nose (cm), how often (seconds), how hard it shoves */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tail") float SnapReach = 85.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tail") float SnapEvery = 1.3f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tail") float SnapThrow = 330.f;

	/** Punches for one prisoner, for each further one within MateRange (cm) when it lands, and never more than this */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Punch") int32 Punches = 5;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Punch") int32 PunchesPerMate = 2;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Punch") int32 MostPunches = 11;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Punch") float MateRange = 1200.f;

	/** The way back: at least so long, on a long way no faster than FleeSpeed (cm/s); the last DiveSeconds it is in the air */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Leave") float FleeSeconds = 2.5f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Leave") float FleeSpeed = 380.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Leave") float DiveSeconds = 0.55f;
	/** Out cold it lies so long, an opened one so long; then it slides into the sea */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Leave") float OutSeconds = 90.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Leave") float OpenedSeconds = 25.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Leave") float SlideSeconds = 4.f;

	/** The body (cm): half its length, half its thickness, how high the middle of the mesh is over the ground on the belly and on the back */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Body") float HalfLength = 125.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Body") float BodyRadius = 32.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Body") float BellyHeight = 34.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Body") float BackHeight = 34.f;
	/** The material's Swing at a full blow of the tail (cm) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Body") float SwingCm = 90.f;

	/** Never fails: without the table it is these numbers */
	static const FSeaSharkRow& Get();
};

UENUM()
enum class ESeaSharkPhase : uint8
{
	Leaping,
	Thrashing,
	/** On its way back into the sea, it can still be knocked out */
	Fleeing,
	/** On its back, stars over its head */
	Out,
	/** Somebody has the scalpel in it: AFishSurgery shows the mesh */
	Surgery,
	Opened,
	/** On its back into the sea */
	Sliding
};

/** All that is needed to draw it at any moment */
USTRUCT()
struct FSeaSharkState
{
	GENERATED_BODY()

	UPROPERTY() ESeaSharkPhase Phase = ESeaSharkPhase::Leaping;
	/** Server's clock when the phase began, and how long it takes */
	UPROPERTY() double Since = 0.0;
	UPROPERTY() float Seconds = 0.8f;
	/** Where it left the water */
	UPROPERTY() FVector From = FVector::ZeroVector;
	/** The ground it lies on, or starts from */
	UPROPERTY() FVector Spot = FVector::ZeroVector;
	/** The last dry ground on its way back, and where it is under water */
	UPROPERTY() FVector Edge = FVector::ZeroVector;
	UPROPERTY() FVector Dive = FVector::ZeroVector;
	UPROPERTY() float Yaw = 0.f;
	UPROPERTY() float Pitch = 0.f;
	UPROPERTY() float ToYaw = 0.f;
	UPROPERTY() uint8 Hits = 0;
	UPROPERTY() uint8 Needed = 5;
	UPROPERTY() bool bOpened = false;
};

/** One blow of the tail: everybody draws it at the same moment */
USTRUCT()
struct FSeaSharkSwing
{
	GENERATED_BODY()

	UPROPERTY() uint8 Serial = 0;
	/** The side the tail is drawn back to: 1 its right, -1 its left */
	UPROPERTY() int8 Side = 1;
	/** Server's clock when the wind-up began */
	UPROPERTY() double At = -100.0;
};

UCLASS(NotPlaceable)
class ROCKETYARD_API ASeaShark : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ASeaShark();

	/** Server: the line brings one in. From = where it leaves the water, Ashore = the dry spot before the angler, Sea = a point in the sea in
	 *  front of him */
	static ASeaShark* Land(ACH_Prisoner& Angler, const FVector& From, const FVector& Ashore, const FVector& Sea, float WaterZ, float Kg);

	/** Server: a shove hit it (UCOMP_PrisonerInteraction::Server_MeleeShove) */
	void Punch(ACH_Prisoner* Who, const FVector& At);

	ESeaSharkPhase GetPhase() const { return State.Phase; }

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::None; }

protected:
	/** On the ground under the middle of the body, turned the way it lies; the mesh hops and rolls above it */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<USceneComponent> Base;
	/** Blocks people and looks */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UCapsuleComponent> Core;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> Body;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UProceduralMeshComponent> Stars;

	UPROPERTY(ReplicatedUsing = OnRep_State) FSeaSharkState State;
	UPROPERTY(Replicated) FSeaSharkSwing TailSwing;
	UPROPERTY(Replicated) float WeightKg = 0.f;
	UFUNCTION() void OnRep_State();

	UFUNCTION(NetMulticast, Unreliable) void Multicast_Punched(ACH_Prisoner* Who, FVector_NetQuantize At);
	/** Who: the one who flew, null for a guard */
	UFUNCTION(NetMulticast, Unreliable) void Multicast_Whacked(ACH_Prisoner* Who, FVector_NetQuantize At);
	UFUNCTION(NetMulticast, Unreliable) void Multicast_Snapped();

private:
	double ServerNow() const;
	/** How much longer than an average one */
	float BodySize() const;
	bool IsLying() const { return State.Phase == ESeaSharkPhase::Out || State.Phase == ESeaSharkPhase::Surgery || State.Phase == ESeaSharkPhase::Opened; }
	/** 1 fresh .. 0.35 as good as out */
	float GetStrength() const;
	/** The mesh's place while it lies on its back */
	FTransform OnItsBack() const;

	// ---- the ground ----
	/** The ground at At, people do not count; true: there is some and it is dry */
	bool DryGround(const FVector& At, FVector& OutGround) const;
	/** How a stiff body lies there: height and slope. Near.Z = about the height of the ground */
	void LieOn(const FVector& Near, float Yaw, float& OutZ, float& OutPitch) const;
	bool FitsAt(const FVector& Middle, float Yaw) const;

	// ---- server ----
	void SetPhase(ESeaSharkPhase Phase, float Seconds, bool bKeepClock = false);
	void FindSpot(const ACH_Prisoner& Angler, const FVector& Ashore);
	/** The way from Spot into the sea; returns its length on the ground */
	double FindWay();
	void TickRules(double Now);
	void Crash();
	void TailHits();
	void Snap();
	/** Whoever is inside the body is moved out of it. bCrash: it has just come down on him */
	void PushOut(bool bCrash);
	void KnockOut(ACH_Prisoner* Who);
	void SurgeryOver(bool bOpened);
	void TellNear(const FString& Line, ENotifySeverity Severity) const;

	FVector SeaSpot = FVector::ZeroVector;
	float SurfaceZ = 0.f;
	double NextSwingAt = 0.0;
	double NextSnapAt = 0.0;
	double NextPushAt = 0.0;
	double LiesUntil = 0.0;
	bool bBlowDue = false;
	bool bGone = false;
	TWeakObjectPtr<ACH_Prisoner> Catcher;
	TWeakObjectPtr<AFishSurgery> Operation;

	// ---- every machine ----
	void ApplyPhase();
	void ShowMesh();
	void SetSolid(bool bSolid);
	/** Puts the actor where it is at this moment */
	void Place(double Now);
	void Draw(double Now, float DeltaSeconds);
	void BuildStars(int32 Num);
	void SplashAt(const FVector& At, float Big) const;

	/** The phase and the looks applied on this machine; -1: none yet */
	int32 ShownPhase = -1;
	/** Until then it is drawn anew each frame though it lies still */
	double AwakeUntil = 0.0;
	/** GetStrength, smoothed */
	float Strength = 1.f;
	int32 LastBeat = 0;
	int32 StarsShown = 0;
	uint8 HeardSwing = 0;
	bool bWhooshDue = false;
	bool bSplashed = false;
	/** No mesh in the table: an engine shape */
	bool bStandIn = false;
	FRYSpring Squash;
	FRYSpring JerkYaw;
	FRYSpring JerkPitch;
	UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInstanceDynamic>> Skins;
};
