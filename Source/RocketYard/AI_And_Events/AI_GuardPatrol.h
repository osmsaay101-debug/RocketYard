#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "Core/InteractableInterface.h"
#include "Core/RocketYardTypes.h"
#include "AI_And_Events/GuardTurn.h"
#include "AI_And_Events/WatchRules.h"
#include "AI_GuardPatrol.generated.h"

class ACH_Prisoner;
class ADormBridgeGate;
class AXRaySearch;
class ASportsScoreboard;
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
	Inspect,
	/** G-179: as a referee */
	Whistle,
	YellowCard,
	RedCard,
	/** G-206: at the X-ray: the hand detector, "go on", takes something away */
	Scan,
	Pass,
	Take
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
 * Day: patrol, and pat down whoever is heard hiding something. Evening: man the checkpoints and send everyone to the dorm.
 * Night: curfew patrol with a lamp. Runners and attackers are chased and tased; whoever is caught red-handed goes to solitary.
 * G-127: the dorm's guard keeps watch in the yard only on a night after a missed quota; on the others he spends it across the bridge.
 * G-171: he comes to a work place, looks around for a while and leaves for a break far away (FGuardTurn, AI_GuardPatrol_Turns.cpp).
 * G-224: the one at the X-ray is always there: he walks up and down the bridge and stands at the arch as soon as somebody comes near it.
 * Whatever a pat-down finds, the prisoner gets the game of AXRaySearch for it. All the numbers are in DT_GuardRules.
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

	/** A bribe ends a pat-down; otherwise the guard just talks */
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
	float ChaseMoveSpeed = 410.f; // in haste; after somebody he runs as fast as DT_GuardHunt says

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float WaypointPauseSeconds = 1.5f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float TaseRange = 195.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float TaseMaxHeightDiff = 150.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float TaseStunDuration = 3.5f;

	/** This long in his light at night and he has seen him; near him it goes faster */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float NightSpotSeconds = 3.3f;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Guard")
	bool CanSeePrisoner(const ACH_Prisoner* TargetPrisoner) const;

	/** G-175, server: one of the guards is running after him right now */
	static bool IsAnyoneAfter(const ACH_Prisoner* Prisoner);

	/** F2-09: 3D distance, <= TaseMaxHeightDiff, and ECC_Visibility line-of-sight check before tasing. */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Guard")
	bool CanTasePrisoner(const ACH_Prisoner* TargetPrisoner) const;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Guard")
	void ProvokeByPrisoner(ACH_Prisoner* Offender);

	/** Server: send the guard to a place (the X-ray, a brawl) and keep them busy there for HoldSeconds */
	void DirectToLocation(const FVector& TargetLoc, float HoldSeconds, const FVector& LookAt, EGuardAct ArrivalAct = EGuardAct::Inspect);

	/** G-52, server: up to Most guards within Range who have nothing better to do walk over to a noise and look. Returns how many go */
	static int32 CallToNoise(UWorld* World, const FVector& Where, float Range, int32 Most);

	/** G-366, server: the light of a watchtower is on him; the nearest guard within Reach with nothing better to do hurries there. Before is who came
	 *  the last time: he is told where the prisoner is now. Null when nobody can come, or somebody is after him already */
	static AAI_GuardPatrol* CallToLight(ACH_Prisoner* Prisoner, float Reach, AAI_GuardPatrol* Before);

	/** G-106, server: assigns this guard to patrol inside the mine (exempt from evening bridge duty & Z < -100 respawn). */
	void ConfigureAsMineGuard(const TArray<FVector>& InWaypoints);

	/** G-106, server: guard heard something suspicious (e.g., contraband pocketed nearby without LoS); walks over and frisks if still close. */
	void InvestigateSuspiciousPrisoner(ACH_Prisoner* Target);

	/** G-143, server: the X-ray went off and nobody is there; the nearest guard with nothing better to do runs there for this long and a little more */
	static void CallToGate(UWorld* World, const FVector& Gate, float Seconds);

	/** G-143, server: this prisoner slipped through the X-ray. True when a guard at the gate has his hands free and stops him */
	static bool SearchAtGate(UWorld* World, const FVector& Gate, ACH_Prisoner* Prisoner);

	/** G-205, server: who can search this prisoner at the live X-ray: near enough, by day, and with his hands free. Null: nobody */
	static AAI_GuardPatrol* FindXRaySearcher(UWorld* World, const FVector& Gate, const ACH_Prisoner* Prisoner);
	/** ... he goes over to him; the search tells him when it is over. Taken: so many pockets he found something in, 2 and he stuns him */
	void BeginXRaySearch(AXRaySearch* Search);
	void EndXRaySearch(ACH_Prisoner* Prisoner, int32 Taken);
	float GetStunSeconds() const { return TaseStunDuration; }
	/** G-224, server: contraband flew through the X-ray; a guard who is near walks to it and takes it away, if it is still there. False: nobody is */
	static bool CallToPiece(UWorld* World, const FVector& Gate, class AItemPickupActor* Piece);
	/** ... and nothing keeps him from it now */
	bool IsAtXRaySearch(const AXRaySearch* Search) const;
	AXRaySearch* GetXRaySearch() const { return XRaySearch.Get(); }
	/** Every machine: the search whose detector he has in his hand (set by the search itself) */
	TWeakObjectPtr<AXRaySearch> ShownSearch;

	/** G-143: what this prisoner would have to pay him now */
	int32 GetBribePrice(const ACH_Prisoner* Prisoner) const;

	/** G-106: true if the director may send this guard to watch a work zone. */
	bool CanAcceptDirectorWatch() const;

	EGuardPost GetPost() const { return Post; }

	/** G-337, server: the part of the main island he looks after, a row of DT_GuardPosts */
	void TakeBeat(FName NewBeat);
	UFUNCTION(BlueprintPure, Category = "RocketYard|Guard")
	FName GetBeat() const { return Beat; }

	/** G-346, server: who comes for this prisoner: the nearest one not among Taken. bAny: also one who is busy or has a post he never leaves */
	static AAI_GuardPatrol* FindSeizer(const ACH_Prisoner* Prisoner, const TArray<AAI_GuardPatrol*>& Taken, bool bAny);
	/** ... he runs to him, points and sends him home; nobody is stunned */
	void DriveHome(ACH_Prisoner* Prisoner);
	/** ... he gets him, wherever that is, and takes him to his cell */
	void Seize(ACH_Prisoner* Prisoner);
	/** ... taken to his cell without a guard beside him */
	static void TakeAway(ACH_Prisoner* Prisoner);

	/** G-337: nothing solid between his eyes and this prisoner. Smoke, corn and where he looks do not count */
	bool HasClearLine(const ACH_Prisoner* Prisoner) const;
	/** G-337, every machine: how far his head is turned from where his body stands (degrees, + to his right) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Guard")
	float GetHeadYaw() const { return ShownHead; }
	/** ... where he looks */
	FVector GetLookDirection() const;
	/** G-337, server: he has lost the one he was after and looks for him */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Guard")
	bool IsSearching() const { return bIsAlerted && bSearchesRound; }

	/** G-171, server: like ConfigureAsMineGuard. Way: from the hall into the tunnel, a place every few metres; Spot: where he has his break */
	void GiveMineTour(const TArray<FVector>& Way, const FVector& Spot, const FVector& LookAt);
	/** G-359, server: the way round the elevator, from its far side to the mouth of the tunnel; without it he does not find out from behind the cage */
	void GiveHallWay(const TArray<FVector>& Way) { HallWay = Way; }
	/** G-171, server: he goes to look round there, then he leaves again */
	void StartVisit(const FVector& Where, double Radius);
	/** G-171, server: something draws his eyes away for a while. False: he has no ear for it now, or knows the trick by now */
	bool FallForTrick(EGuardTrick Kind, ACH_Prisoner* Who, const FVector& Where);
	/** G-171, server: ... every guard near enough to hear it. Returns how many */
	static int32 CallToTrick(UWorld* World, EGuardTrick Kind, ACH_Prisoner* Who, const FVector& Where);
	/** G-171, server: a guard has been here and is away now: until his break is over nobody comes by himself */
	static bool IsWindowOpen(const UWorld* World, const FVector& Where);
	/** G-171, server: how near (cm) a pocket has to be filled for him to notice without seeing it */
	float GetHearing() const;

	/** G-233: the steps of this prisoner that he hears right now. The ear on the prisoner's screen asks the same (server) */
	ERYSteps HearStepsOf(const ACH_Prisoner* Prisoner) const;
	/** ... he has stopped to look where he heard somebody walk (server) */
	bool IsListening() const { return StepLookTimer > 0.f; }
	const FGuardTurn& GetTurn() const { return Turn; }
	/** G-171, server: 0 own round, 1 going there, 2 looking round, 3 leaving, 4 on his break */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Guard")
	int32 GetTurnStep() const { return static_cast<int32>(Turn.Step); }
	/** G-171, server: seconds something still keeps him busy */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Guard")
	float GetTrickSeconds() const { return TrickTimer; }

	/** G-179, server: he is the referee of this board's match until it is over (AI_GuardPatrol_Referee.cpp) */
	void CallToReferee(ASportsScoreboard* Board);
	/** ... and nothing else keeps him from it now */
	bool IsRefereeing(const ASportsScoreboard* Board) const;
	/** ... he stops for this sign; a card comes after the whistle */
	void Signal(EGuardAct Sign, float Seconds);

	/** G-165, server: giant underpants in the face: he gropes about, falls over them, and is rid of them after 5 s. False = he has a pair on already */
	bool BlindWithUndies();
	/** G-342, server: bees have stung him: he lets go of whatever he does and runs away from them for so long */
	void RunFromBees(const FVector& From, float Seconds, float Speed);
	UFUNCTION(BlueprintPure, Category = "RocketYard|Guard")
	bool IsRunningFromBees() const { return BeeTimer > 0.f; }
	/** G-165, server: thrown off his feet (soap, a mine); whatever he was at is forgotten */
	void Fling(const FVector& Velocity);

	UFUNCTION(NetMulticast, Reliable)
	void Multicast_PlayTaserZap();

	/** G-337: he has seen somebody and calls the others */
	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_Whistle();

	UFUNCTION(NetMulticast, Reliable)
	void Multicast_PlayTripAndFall();

	UFUNCTION(NetMulticast, Reliable)
	void Multicast_PlayStandUp();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Guard|Equipment")
	TObjectPtr<UStaticMeshComponent> TaserMesh;

	/** G-50: row Guard_<Look+1> of DT_CharacterLooks, so that not every guard is the same man; nothing else depends on it */
	UPROPERTY(ReplicatedUsing = OnRep_Look, BlueprintReadOnly, Category = "RocketYard|Guard")
	int32 Look = 0;

	/** Kept in memory for FGuardRulesRow::Get */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|DataTables")
	TObjectPtr<class UDataTable> RulesTable;
	/** ... FGuardHuntRow and FGuardBeatRow */
	UPROPERTY()
	TObjectPtr<class UDataTable> HuntTables[2];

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

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Guard|Audio")
	TObjectPtr<USoundBase> CallSound;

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

	/** G-165 */
	UPROPERTY(ReplicatedUsing = OnRep_Blind)
	bool bBlind = false;
	UFUNCTION()
	void OnRep_Blind();
	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> BlindMesh;
	float BlindTimer = 0.f;
	bool bFellBlind = false;
	/** Server, every frame while he sees nothing */
	void TickBlind(float DeltaSeconds);
	FVector BeesAt = FVector::ZeroVector;
	float BeeTimer = 0.f;
	float BeeSpeed = 0.f;

	// ---- G-337: his beat, his eyes and his head, in AI_GuardPatrol_Hunt.cpp ----
	FName Beat;
	EDayPhase BeatPhase = EDayPhase::Day;
	bool bBeatFresh = true;
	/** The points of his round for the time of day it is now */
	void TickBeat();
	static bool IsAnotherOnBreak(const AAI_GuardPatrol* But);

	/** After somebody: where he has seen him last, how long ago, and which way he ran */
	FVector LastSeen = FVector::ZeroVector;
	FVector LastRan = FVector::ZeroVector;
	float LostTimer = 0.f;
	float ShoutTimer = 0.f;
	/** Out of sight: he looks round where that was */
	bool bSearchesRound = false;
	float SearchTimer = 0.f;
	float SearchStand = 0.f;
	TArray<FVector> SearchSpots;
	void BeginSearch();
	void TickSearch(ACH_Prisoner* Target, float DeltaSeconds);
	void GiveUp(ACH_Prisoner* Target);
	bool KeepsInSight(const ACH_Prisoner* Target) const;
	/** Comes along with the one who has seen him */
	void JoinHunt(ACH_Prisoner* Target, const FVector& Where);
	/** Straight there when nothing is in between, else over the ways he knows */
	bool RunTo(const FVector& Goal, float Speed, float AcceptRadius, float DeltaSeconds);

	// G-346: the one he has to take away now
	TWeakObjectPtr<ACH_Prisoner> SeizeTarget;
	float SeizeTimer = 0.f;
	FVector SeizeFrom = FVector::ZeroVector;
	bool bSeizeAway = false;
	void TickSeize(float DeltaSeconds);
	bool AppearBeside(const ACH_Prisoner* Prisoner);

	/** Which way to walk so that nothing is in his way: Dir, or as little beside it as possible */
	FVector FindFreeWay(const FVector& Dir, float Speed, double Distance, float DeltaSeconds);
	bool IsWayFree(const FVector& Dir, double Far, double Distance) const;
	/** Step by step over the ground: could he walk there in a straight line? */
	bool CanWalkStraight(const FVector& From, const FVector& To) const;
	/** Points of his round he did not get to, one after the other */
	int32 Missed = 0;
	/** Where the one he goes to was when he chose his stand */
	FVector TurnForAt = FVector::ZeroVector;
	/** Where he has stood last while he looks round (G-348) */
	TArray<FVector> Stood;
	float ProbeTimer = 0.f;
	float ProbeAngle = 0.f;
	float ProbeSide = 0.f;
	float ProbeStraight = 0.f;

	/** The head turns first, the body follows, never faster than DT_GuardHunt says */
	void TurnBody(const FVector& Dir, float DeltaSeconds, float Ease = 1.f);
	void TickHead(float DeltaSeconds);
	bool bHeadBusy = false; // he looks at something this frame
	double HeadGoal = 0.0;  // ... which is there (world yaw)
	float HeadYaw = 0.f;
	float HeadClock = 0.f;
	UPROPERTY(Replicated)
	int8 HeadTurn = 0; // steps of 3 degrees
	float ShownHead = 0.f;

	/** Every machine: the lamp goes with the head and ends at walls */
	void TickLamp(float DeltaSeconds);
	float LampReach = 1500.f;
	float LampTimer = 0.f;

	/** Stands still and looks there for a moment */
	void Notice(const FVector& Where, float Seconds);

	EGuardPost Post = EGuardPost::Road;
	FVector HomeLocation = FVector::ZeroVector;

	FVector DirectedTargetLocation = FVector::ZeroVector;
	FVector DirectedLookAt = FVector::ZeroVector;
	EGuardAct DirectedAct = EGuardAct::Inspect;
	float DirectedTimer = 0.f;
	float DirectedTravelTimer = 0.f;
	/** G-52: on the way to a noise: the next noise may send him on */
	bool bDirectedByNoise = false;
	/** G-143: he runs there */
	bool bDirectedInHaste = false;
	/** G-106: brief pause to turn chest lamp toward a noise before walking over */
	float NoiseListenTimer = 0.f;

	/** G-233: steps close by. He stops, turns his face and his lamp to them, and after a moment goes on */
	FVector StepLookAt = FVector::ZeroVector;
	float StepLookTimer = 0.f;
	float StepLookRest = 0.f;
	float StepCheckRest = 0.f;
	void ListenTo(const FVector& Where);
	bool GoAndCheck(const FVector& Where);
	void ReactToSteps(ERYSteps Steps, ACH_Prisoner* Prisoner);
	/** G-106: prisoner this guard heard pocketing contraband and is walking over to frisk */
	UPROPERTY(Transient)
	TWeakObjectPtr<ACH_Prisoner> SuspiciousTarget;

	// Pat-down. Known everywhere: the price of the bribe hangs on it
	UPROPERTY(Transient, Replicated)
	TWeakObjectPtr<ACH_Prisoner> FriskTarget;
	bool bSearching = false;
	/** G-205, server: the search at the live X-ray, and what he does for a moment after it */
	TWeakObjectPtr<AXRaySearch> XRaySearch;
	TWeakObjectPtr<ACH_Prisoner> XRayDone;
	float XRayTimer = 0.f;
	int32 XRayTaken = 0;
	void TickXRaySearch(float DeltaSeconds);
	/** G-224: the piece he goes to fetch */
	TWeakObjectPtr<class AItemPickupActor> PieceTarget;
	/** G-224: how far he has made somebody out at night, 0 .. 1 */
	TMap<TWeakObjectPtr<ACH_Prisoner>, float> Spotted;
	/** ... on for this long (seconds) with him in sight. True: now he has seen him */
	bool Spot(ACH_Prisoner* Prisoner, float Seconds);
	float FriskTimer = 0.f;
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

	// ---- G-171: his turns, in AI_GuardPatrol_Turns.cpp ----
	FGuardTurn Turn;
	FVector TurnPlace = FVector::ZeroVector; // the work place he looks after, and how far it reaches
	double TurnRadius = 0.0;
	UPROPERTY(Transient)
	TWeakObjectPtr<ACH_Prisoner> TurnFor; // the loudest one there
	FVector TurnStand = FVector::ZeroVector;
	float NextStandAt = 0.f;
	FVector BreakSpot = FVector::ZeroVector;
	FVector BreakLook = FVector::ZeroVector;
	TArray<FVector> Route;
	/** G-359: the mine's guard: round the elevator */
	TArray<FVector> HallWay;
	/** The place of Line he can walk to from Here, the nearest one; the nearest of all if there is none */
	int32 NearestWithWay(TConstArrayView<FVector> Line, const FVector& Here) const;
	int32 RouteAt = 0;
	FVector RouteGoal = FVector::ZeroVector;

	FGuardTricks Tricks;
	EGuardTrick TrickKind = EGuardTrick::Talk;
	float TrickTimer = 0.f;
	float TrickAge = 0.f;
	float TrickPause = 0.f;
	FVector TrickSpot = FVector::ZeroVector;
	FVector TrickStand = FVector::ZeroVector;
	UPROPERTY(Transient)
	TWeakObjectPtr<ACH_Prisoner> TrickWho;

	// ---- G-179: referee, in AI_GuardPatrol_Referee.cpp ----
	TWeakObjectPtr<ASportsScoreboard> RefereeOf;
	bool bRefereeWalks = false;
	EGuardAct Sign = EGuardAct::None, NextSign = EGuardAct::None;
	float SignTimer = 0.f;
	float NextSignTimer = 0.f;
	/** True while there is a match to look after */
	bool TickReferee(float DeltaSeconds);
	/** Every machine: the whistle at his lips, the card over his head */
	void ShowSign();
	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> SignMesh;
	UPROPERTY()
	TObjectPtr<class UStaticMesh> WhistleMesh;
	UPROPERTY()
	TObjectPtr<class UStaticMesh> CardMeshes[2];
	EGuardAct SignShown = EGuardAct::None;

	/** The mine's guard: his torch is always on and his boots are heard from far */
	UPROPERTY(ReplicatedUsing = OnRep_ShowsEarly)
	bool bShowsEarly = false;
	UFUNCTION()
	void OnRep_ShowsEarly();
	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> TorchMesh;
	void HoldTorch();

	bool HasTurns() const;
	/** His clock: runs on whatever he does */
	void PassTurn(float DeltaSeconds);
	void OnTurnStep();
	/** What he does in this step. False: his own round */
	bool TickTurn(float DeltaSeconds);
	bool TickTrick(float DeltaSeconds);
	void VisitNoise(const FVector& Where);
	void LookRound();
	/** bStrolls: not where he stands already */
	void PickNextStand(bool bStrolls);
	ACH_Prisoner* PickWorst() const;
	bool IsInTurnPlace(const FVector& Where) const;
	float PatienceTo(const FVector& Where) const;
	/** On to the next point of his own round that is not in a work place */
	void SkipWorkPlaces();
	/** Away or busy: he searches nobody */
	bool IsOffGuard() const { return Turn.IsAway() || TrickTimer > 0.f; }
	/** Like WalkTo, over the ways he knows: the yard's, the tunnel's or the island's */
	bool WalkFar(const FVector& Goal, float Speed, float AcceptRadius, float DeltaSeconds);

	EDayPhase GetPhase() const;
	void TickChase(float DeltaSeconds);
	void TickFrisk(float DeltaSeconds);
	void TickDirected(float DeltaSeconds);
	void TickDuty(float DeltaSeconds);
	void LookForPrisoners(float DeltaSeconds);
	/** Neither in the cell, nor tased, nor an invisible admin, nor in a place where he is left alone */
	bool IsFairGame(const ACH_Prisoner* Prisoner) const;
	bool HasLineTo(const ACH_Prisoner* Prisoner) const;
	void BeginFrisk(ACH_Prisoner* Prisoner);
	void EndFrisk();
	void StopChase();

	/** Walks straight at the goal, stepping around whatever is in the way. Returns true on arrival. */
	bool WalkTo(const FVector& Goal, float Speed, float AcceptRadius, float DeltaSeconds);
	void FaceTowards(const FVector& Location, float DeltaSeconds);
	/** G-224: the one at the X-ray: somebody comes near it, so he stands there and looks at him */
	bool TickArch(float DeltaSeconds);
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
	float TripPhaseTimer = 0.f;
	float StandUpPhaseTimer = 0.f;

	/** F7-08: the sight scan (cone + line trace per prisoner) runs on this interval, not every frame. */
	UPROPERTY(EditAnywhere, Category = "Guard|Performance", meta = (ClampMin = "0.0"))
	float SightScanInterval = 0.2f;
	float SightScanTimer = 0.f;
};
