// Rocket Yard - G-205, G-206, G-223: whoever goes through the live X-ray with contraband is searched instead of robbed. The alarm sounds, the way
// through is shut, the guard at the gate comes over and goes over him with a hand detector; the prisoner covers what he carries with his
// hand while it passes. He sees himself from outside meanwhile. The rules (XRaySearchRules.h) run on his machine and on the server, the server's copy decides.
// The actor is the search: as long as it is there and not over the passage is shut, and it goes by itself whatever happens to the two.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Tactile/RYTactileStation.h"
#include "XRaySearchMinigame.generated.h"

class AAI_GuardPatrol;
class ABridgeDetectorGate;
class ACH_Prisoner;
class UBoxComponent;
class UCameraComponent;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;

UENUM(BlueprintType)
enum class EXRaySearch : uint8
{
	Coming,   // the guard is on his way, the prisoner stands with his hands up
	Scanning,
	Clean,
	Caught
};

UCLASS(NotPlaceable)
class ROCKETYARD_API AXRaySearch : public AActor, public IRYTactileStation
{
	GENERATED_BODY()

public:
	AXRaySearch();

	/** Server: stops him if somebody can search him here and now. Null: nobody can (then the gate takes everything at once, as ever) */
	static AXRaySearch* Begin(ABridgeDetectorGate* Gate, ACH_Prisoner* Prisoner);
	/** The search he is in right now; null: none */
	static AXRaySearch* Of(const ACH_Prisoner* Prisoner);

	/** Server, once: the way is open again; bClean false: he loses what he carries. Every way out of a search leads through here */
	void Finish(bool bClean);
	/** Server: the guard stands before him */
	void GuardArrived();

	bool IsOver() const { return State >= EXRaySearch::Clean; }
	UFUNCTION(BlueprintPure, Category = "RocketYard|Gate")
	EXRaySearch GetState() const { return State; }
	UFUNCTION(BlueprintPure, Category = "RocketYard|Gate")
	ACH_Prisoner* GetPrisoner() const { return Prisoner; }
	/** How far the detector is on this machine: below 0 it waits, then one pocket from each whole number to the next */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Gate")
	float GetAlong() const;
	UFUNCTION(BlueprintPure, Category = "RocketYard|Gate")
	AAI_GuardPatrol* GetGuard() const { return Guard; }
	/** Any machine: where the guard's detector has to be right now (world); false: it hangs at his side */
	bool GetDetectorPlace(FTransform& Out) const;
	/** Any machine: the hand he covers a pocket with (world): where the palm lies, where palm and fingers look; false: it is up */
	bool GetCoverHand(FVector& OutAt, FVector& OutPalm, FVector& OutFingers) const;
	/** How the detector lies in the guard's right hand (that bone's space) */
	static const FTransform& DetectorInHand();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	// ---- IRYTactileStation ----
	virtual FVector TactileAnchor() const override { return Spot; }
	virtual float TactileRange() const override { return 90.f; }
	virtual bool TactilePutsToolAway() const override { return true; }
	virtual bool TactileUseKeyWorks() const override { return true; }
	virtual TSharedPtr<FRYTaskLogic> MakeHandGame() const override;
	virtual void TaskParams(APC_PrisonerController* PC, TArray<float>& Out) const override;
	virtual void TaskServerFinished(APC_PrisonerController* PC, int32 Outcome, int32 Grade, const FRYTaskLogic& Logic, FString& OutReward) override;
	virtual void TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason) override;
	virtual void HandGameEvent(ACH_Prisoner* InPrisoner, const FRYTaskEvent& Event, const FRYTaskLogic& Logic) override;
	virtual float HandGameEnding(int32 Outcome) const override { return Outcome == 1 ? 1.1f : 1.0f; }
	virtual void TactileLocalBegin(ACH_Prisoner* InPrisoner) override;
	virtual void TactileLocalInput(ACH_Prisoner* InPrisoner, ERYTactileAction Action, const FRYTactileAim& Aim) override;
	virtual bool TactileLocalLook(ACH_Prisoner* InPrisoner, const FVector2D& Move) override { return true; }
	virtual void TactileLocalTick(ACH_Prisoner* InPrisoner, float DeltaSeconds, const FRYTactileAim& Aim) override;
	virtual void TactileLocalEnd(ACH_Prisoner* InPrisoner) override;
	virtual bool TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const override;

protected:
	/** Shuts the arch; the guard walks through it */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UBoxComponent> Barrier;
	/** What one sees of it: red beams across the arch */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TArray<TObjectPtr<UStaticMeshComponent>> Beams;

	/** What he sees himself through while he is searched */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UCameraComponent> View;

	UPROPERTY(ReplicatedUsing = OnRep_Who) TObjectPtr<ACH_Prisoner> Prisoner;
	UPROPERTY(ReplicatedUsing = OnRep_Who) TObjectPtr<AAI_GuardPatrol> Guard;
	UPROPERTY(ReplicatedUsing = OnRep_State) EXRaySearch State = EXRaySearch::Coming;
	/** Where he was stopped */
	UPROPERTY(Replicated) FVector_NetQuantize10 Spot = FVector::ZeroVector;
	/** For those who only watch: how far the detector is (RYSearch::FLogic::Along x 50) */
	UPROPERTY(Replicated) int16 ShownAlong = -28;
	/** ... and the pocket his hand lies on; -1 none */
	UPROPERTY(Replicated) int8 ShownCover = -1;

	UFUNCTION() void OnRep_Who();
	UFUNCTION() void OnRep_State();

private:
	const class URYTactileComponent* Session() const;
	/** The rules this machine goes by: the player's own copy, the server's; null: only ShownAlong */
	const FRYTaskLogic* Rules() const;
	/** The middle of pocket Zone on the body that is seen here (0 chest, 1 waist, 2 leg), and the way out of the cloth */
	FVector PocketAt(double Zone, FVector& OutOf) const;
	void LetGo();
	void ShowBarrier();
	void ShowDetector(float DeltaSeconds);
	void Beep(float DeltaSeconds);

	// ---- server ----
	TWeakObjectPtr<ABridgeDetectorGate> Gate;
	float Age = 0.f;
	float Alone = 0.f;
	int32 Pieces = 1;
	bool bLearns = false;

	// ---- every machine ----
	/** The guard this machine has told about the search */
	TWeakObjectPtr<AAI_GuardPatrol> Told;
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Detector;
	UPROPERTY() TObjectPtr<UStaticMesh> DetectorMesh;
	UPROPERTY() TObjectPtr<USoundBase> BeepSound;
	UPROPERTY() TObjectPtr<USoundBase> CaughtSound;
	UPROPERTY() TObjectPtr<USoundBase> ClothSound;
	float SmoothAlong = -0.55f;
	float BeepIn = 0.f;
	float LampAge = 1.f;

	// ---- his own machine ----
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> Goods;
	TArray<float> GoodsSize;
	float Slide = 0.f; // 0 the piece lies open .. 1 it is covered
	int32 HandZone = 0;
	int32 Keys = 0;    // the button and [E] both count
	int32 Why = 0;     // he was caught because (RYSearch::EvCaught)
	FVector PieceAt = FVector::ZeroVector; // the next one the detector comes to
	bool bMine = false;
	void TakeView(class APlayerController* PC);
	void GiveViewBack(class APlayerController* PC);
	void ShowGoods(const FRYTaskLogic* Logic, float DeltaSeconds);
};
