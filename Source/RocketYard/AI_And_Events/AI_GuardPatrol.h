#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "Core/InteractableInterface.h"
#include "Core/RocketYardTypes.h"
#include "AI_GuardPatrol.generated.h"

class ACH_Prisoner;
class ADormBridgeGate;
class UAnimSequence;
class UStaticMeshComponent;
class UPointLightComponent;
class USpotLightComponent;
class USoundBase;
class UMaterialInterface;

/** What a standing guard is busy with; picks the clip on every machine */
UENUM()
enum class EGuardAct : uint8
{
	None,
	Watch,
	Point,
	Search,
	Inspect
};

/** Which part of the island a guard looks after, decided by where the map placed them */
enum class EGuardPost : uint8
{
	Bridge,
	Dorm,
	Road,
	Mine
};

/**
 * Day: patrol, and pat down prisoners with high suspicion. Evening: man the checkpoints and send everyone to the dorm.
 * Night: curfew patrol with a lamp. Runners and attackers are chased and tased; whoever is caught red-handed goes to solitary.
 * G-127: the dorm's guard keeps watch in the yard only on a night after a missed quota; on the others he spends it across the bridge.
 */
UCLASS(Blueprintable)
class ROCKETYARD_API AAI_GuardPatrol : public ACharacter, public IInteractableInterface
{
	GENERATED_BODY()

public:
	AAI_GuardPatrol();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** A bribe ends a pat-down or lowers suspicion; with a clean record the guard just talks */
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::Give; }

	static AAI_GuardPatrol* FindNearest(const UWorld* World, const FVector& Location, float MaxDistance);

	/** G-127: the guard of the dorm and its yard (one, whatever the map holds) */
	static AAI_GuardPatrol* FindDormGuard(const UWorld* World);

	UPROPERTY(ReplicatedUsing = OnRep_IsAlerted, BlueprintReadOnly, Category = "RocketYard|Guard")
	bool bIsAlerted = false;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float SightConeHalfAngleDegrees = 55.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float SightDistance = 1400.f;

	/** G-130: wider peripheral vision angle used at close range so prisoners can't slip right beside the guard. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float PeripheralConeHalfAngleDegrees = 75.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float PeripheralSightDistance = 550.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	TArray<FVector> PatrolWaypoints;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float PatrolMoveSpeed = 240.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float ChaseMoveSpeed = 410.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float WaypointPauseSeconds = 1.5f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float TaseRange = 195.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float TaseMaxHeightDiff = 150.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float TaseStunDuration = 3.5f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float NightSpotSuspicionPerSecond = 15.f;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Guard")
	bool CanSeePrisoner(const ACH_Prisoner* TargetPrisoner) const;

	/** F2-09: 3D distance, <= TaseMaxHeightDiff, and ECC_Visibility line-of-sight check before tasing. */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Guard")
	bool CanTasePrisoner(const ACH_Prisoner* TargetPrisoner) const;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Guard")
	bool PerformInspectionOnPrisoner(ACH_Prisoner* TargetPrisoner);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Guard")
	void ProvokeByPrisoner(ACH_Prisoner* Offender);

	/** Server: send the guard to a place (sabotaged fuse box, evening gate, a brawl) and keep them busy there for HoldSeconds */
	void DirectToLocation(const FVector& TargetLoc, float HoldSeconds, const FVector& LookAt, EGuardAct ArrivalAct = EGuardAct::Inspect);

	/** G-52, server: up to Most guards within Range who have nothing better to do walk over to a noise and look; no suspicion by itself. Returns how many go */
	static int32 CallToNoise(UWorld* World, const FVector& Where, float Range, int32 Most);

	/** G-106, server: assigns this guard to patrol inside the mine (exempt from evening bridge duty & Z < -100 respawn). */
	void ConfigureAsMineGuard(const TArray<FVector>& InWaypoints);

	/** G-106, server: guard heard something suspicious (e.g., contraband pocketed nearby without LoS); walks over and frisks if still close. */
	void InvestigateSuspiciousPrisoner(ACH_Prisoner* Target);

	/** G-106: true if the director may send this guard to watch a work zone or inspect a fuse box. */
	bool CanAcceptDirectorWatch() const;

	EGuardPost GetPost() const { return Post; }

	UFUNCTION(NetMulticast, Reliable)
	void Multicast_PlayTaserZap();

	UFUNCTION(NetMulticast, Reliable)
	void Multicast_PlayTripAndFall();

	UFUNCTION(NetMulticast, Reliable)
	void Multicast_PlayStandUp();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Guard|Equipment")
	TObjectPtr<UStaticMeshComponent> TaserMesh;

	/** G-50: row Guard_<Look+1> of DT_CharacterLooks, so that not every guard is the same man; nothing else depends on it */
	UPROPERTY(ReplicatedUsing = OnRep_Look, BlueprintReadOnly, Category = "RocketYard|Guard")
	int32 Look = 0;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|DataTables")
	TObjectPtr<class UDataTable> LooksTable;

	UFUNCTION()
	void OnRep_Look();

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInterface> TaserBaseMaterial;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Guard|Equipment")
	TObjectPtr<UPointLightComponent> TaserSparkLight;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Guard|Audio")
	TObjectPtr<USoundBase> TaserSound;

	// Locomotion, trip, stand-up and the standing acts are played by the UABP_Guard animation graph (F3-02).
	// The taser shot is a one-shot on its upper-body slot.
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Guard|Animation")
	TObjectPtr<UAnimSequence> TaseAnim;

	/** For the animation graph: 0 standing, 1 tripping, 2 getting up */
	uint8 GetDownPhase() const { return TripPhaseTimer > 0.f ? 1 : (StandUpPhaseTimer > 0.f ? 2 : 0); }

	/** For the animation graph: what a standing guard is busy with */
	EGuardAct GetAct() const { return Act; }

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Guard|Equipment")
	TObjectPtr<USpotLightComponent> ChestLamp;

	/** F3-10: guards' footsteps (players can hear a patrol coming) */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Guard")
	TObjectPtr<class UCOMP_Footsteps> FootstepsComponent;

private:
	UFUNCTION()
	void OnRep_IsAlerted();

	UPROPERTY(Replicated)
	EGuardAct Act = EGuardAct::None;

	EGuardPost Post = EGuardPost::Road;
	FVector HomeLocation = FVector::ZeroVector;

	FVector DirectedTargetLocation = FVector::ZeroVector;
	FVector DirectedLookAt = FVector::ZeroVector;
	EGuardAct DirectedAct = EGuardAct::Inspect;
	float DirectedTimer = 0.f;
	float DirectedTravelTimer = 0.f;
	/** G-52: on the way to a noise: the next noise may send him on */
	bool bDirectedByNoise = false;
	/** G-106: brief pause to turn chest lamp toward a noise before walking over */
	float NoiseListenTimer = 0.f;
	/** G-106: prisoner this guard heard pocketing contraband and is walking over to frisk */
	UPROPERTY(Transient)
	TWeakObjectPtr<ACH_Prisoner> SuspiciousTarget;

	// Pat-down
	UPROPERTY(Transient)
	TWeakObjectPtr<ACH_Prisoner> FriskTarget;
	bool bSearching = false;
	float FriskTimer = 0.f;
	float FriskCooldown = 0.f;
	float ShoutCooldown = 0.f;
	FVector FriskSpot = FVector::ZeroVector;

	// Walking
	FVector MoveGoal = FVector::ZeroVector;
	float BestGoalDistance = 0.f;
	float NoProgressTimer = 0.f;
	FVector WayGoal = FVector::ZeroVector;
	FVector WayNext = FVector::ZeroVector;
	float WayTimer = 0.f;

	// G-127: through the bridge gate at night
	bool bInGate = false;
	float GateTimer = 0.f;

	EDayPhase GetPhase() const;
	void TickChase(float DeltaSeconds);
	void TickFrisk(float DeltaSeconds);
	void TickDirected(float DeltaSeconds);
	void TickDuty(float DeltaSeconds);
	void LookForPrisoners(float DeltaSeconds);
	void BeginFrisk(ACH_Prisoner* Prisoner);
	void EndFrisk(float Cooldown);
	void StopChase();

	/** Walks straight at the goal, stepping around whatever is in the way. Returns true on arrival. */
	bool WalkTo(const FVector& Goal, float Speed, float AcceptRadius, float DeltaSeconds);
	void FaceTowards(const FVector& Location, float DeltaSeconds);
	void HoldPost(const FVector& Spot, const FVector& LookAt, float DeltaSeconds);

	/** G-127: at night nobody is troubled here: the cells, the pier, and the whole yard when it is free */
	bool IsLeftAlone(const FVector& Where) const;
	/** G-127: the locked bridge gate stands between him and this place */
	bool IsShutOff(const FVector& Where) const;
	/** G-127: the dorm's guard on the wrong side of the bridge gate walks there and lets himself through. True while he is at it */
	bool TickGate(float DeltaSeconds);
	/** G-127: like WalkTo, around the dorm building and whatever stands in its yard */
	bool WalkAround(const FVector& Goal, float Speed, float AcceptRadius, float DeltaSeconds);
	FVector FindNextOnWay(const FVector& From, const FVector& Goal) const;
	bool IsWatched(const FVector& Where) const;
	void Reappear(const FVector& Where);
	static void Tell(const ACH_Prisoner* Prisoner, const TCHAR* Message, ENotifySeverity Severity = ENotifySeverity::Info);

	void RefreshTaserVisuals();
	void SnapToGroundSafe();

	UPROPERTY(Transient)
	TWeakObjectPtr<ACH_Prisoner> ChaseTarget;

	int32 CurrentWaypointIndex = 0;
	float WaypointPauseTimer = 0.f;
	/** G-130: yaw anchor and elapsed time for gentle look-around sweep during patrol pauses. */
	float PauseLookBaseYaw = 0.f;
	float PauseLookElapsed = 0.f;
	float ChaseGiveUpTimer = 0.f;
	float TaseCooldownTimer = 0.f;
	float TaserFlashTimer = 0.f;
	float NextTripCheckTimer = 4.2f;
	float TripPhaseTimer = 0.f;
	float StandUpPhaseTimer = 0.f;
	bool bHasTrippedThisChase = false;

	/** F7-08: the sight scan (cone + line trace per prisoner) runs on this interval, not every frame. */
	UPROPERTY(EditAnywhere, Category = "Guard|Performance", meta = (ClampMin = "0.0"))
	float SightScanInterval = 0.2f;
	float SightScanTimer = 0.f;
};
