// Rocket Yard - G-205, G-206, G-224: whoever goes through the live X-ray with contraband is searched instead of robbed. The alarm sounds, the way
// through is shut, the guard at the gate comes over and goes over him with a hand detector. At every pocket with something in it the prisoner
// looks into it and pulls the goods out of the detector's light with the mouse. The first pocket he loses costs what was in it, the second
// one everything, a shock and the cell. The rules (XRaySearchRules.h) run on his machine and on the server, the server's copy decides.
// A guard who finds goods while he pats somebody down elsewhere searches him the same way, there and then, without the shut arch.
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
class UPointLightComponent;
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

	/** Server: stops him if somebody can search him here and now. Null: nobody can */
	static AXRaySearch* Begin(ABridgeDetectorGate* Gate, ACH_Prisoner* Prisoner);
	/** G-224, server: this guard searches him where they stand */
	static AXRaySearch* BeginBy(AAI_GuardPatrol* By, ACH_Prisoner* Prisoner);
	/** The search he is in right now; null: none */
	static AXRaySearch* Of(const ACH_Prisoner* Prisoner);

	/** Server, once: the way is open again. Taken: 0 nothing, 1 what was in one pocket (gone already), 2 everything he carries.
	 *  bShock: and then the guard stuns him and has him taken to the cell. Every way out of a search leads through here */
	void Finish(int32 Taken, bool bShock = false);
	/** Server: he leaves in the middle of it */
	void LoseAll() { Finish(2); }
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
	virtual void TaskServerEvent(APC_PrisonerController* PC, const FRYTaskEvent& Event, const FRYTaskLogic& Logic) override;
	virtual void TaskServerFinished(APC_PrisonerController* PC, int32 Outcome, int32 Grade, const FRYTaskLogic& Logic, FString& OutReward) override;
	virtual void TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason) override;
	virtual void HandGameEvent(ACH_Prisoner* InPrisoner, const FRYTaskEvent& Event, const FRYTaskLogic& Logic) override;
	virtual float HandGameEnding(int32 Outcome) const override { return Outcome == 1 ? 1.1f : 1.0f; }
	virtual void TactileLocalBegin(ACH_Prisoner* InPrisoner) override;
	virtual void TactileLocalInput(ACH_Prisoner* InPrisoner, ERYTactileAction Action, const FRYTactileAim& Aim) override;
	virtual bool TactileLocalLook(ACH_Prisoner* InPrisoner, const FVector2D& Move) override;
	virtual bool TactilePointer(FVector& OutAt) const override;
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
	/** ... and how far to the side over the pocket (x 50) */
	UPROPERTY(Replicated) int8 ShownSway = 0;
	/** Not at the arch: nothing is shut */
	UPROPERTY(ReplicatedUsing = OnRep_State) bool bInPlace = false;

	UFUNCTION() void OnRep_Who();
	UFUNCTION() void OnRep_State();

private:
	const class URYTactileComponent* Session() const;
	/** The rules this machine goes by: the player's own copy, the server's; null: only ShownAlong */
	const FRYTaskLogic* Rules() const;
	/** The middle of pocket Zone on the body that is seen here (0 chest, 1 waist, 2 leg), and the way out of the cloth */
	FVector PocketAt(double Zone, FVector& OutOf) const;
	static AXRaySearch* Start(ABridgeDetectorGate* Gate, AAI_GuardPatrol* By, ACH_Prisoner* Prisoner, const FTransform& At);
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
	float ShockIn = -1.f;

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
	/** The inside of a pocket, far above the island: camera, cloth, lights and what he carries */
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Pocket;
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Wrap;
	UPROPERTY(Transient) TObjectPtr<UPointLightComponent> PocketLight;
	UPROPERTY(Transient) TObjectPtr<UPointLightComponent> ScanLight;
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> Goods;
	UPROPERTY() TObjectPtr<UStaticMesh> PocketMesh;
	UPROPERTY() TObjectPtr<UStaticMesh> WrapMesh;
	/** Where the mouse is in the pocket (RYSearch: X, Y) */
	FVector2D Hand = FVector2D::ZeroVector;
	FVector2D Shown = FVector2D::ZeroVector; // the goods, drawn a little softer than the rules move them
	float Red = 0.f;
	float GrabAgain = 0.f;
	bool bPressed = false;
	bool bInside = false;
	bool bMine = false;
	void TakeView(class APlayerController* PC);
	void GiveViewBack(class APlayerController* PC);
	/** A place in the pocket (RYSearch: X, Y), so far (cm) before its middle, in the world */
	FVector InPocket(double X, double Y, double Before = 0.0) const;
	void MakePocket();
	void ShowPocket(const FRYTaskLogic& Logic, float DeltaSeconds);
};
