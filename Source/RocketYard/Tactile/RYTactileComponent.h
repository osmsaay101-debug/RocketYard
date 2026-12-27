// Rocket Yard - G-15: the prisoner's side of a tactile session (see RYTactileStation.h).
// Server: who works where (ActiveStation, replicated to everyone), the range / rate / tased checks and the held
// buttons. Owning client: routes the mouse buttons to the station instead of the tools, switches walking off,
// shows a held prop in front of the camera with procedural sway, and ticks the station's local cosmetics.
#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "GameFramework/Actor.h"
#include "Tactile/RYTactileStation.h"
#include "RYTactileComponent.generated.h"


class ACH_Prisoner;
class APC_PrisonerController;
class ARYCameraManager;
class UStaticMesh;
class UStaticMeshComponent;
class UMaterialInterface;

/** One hand move of a hand game on its way to the server (FRYTaskInput) */
USTRUCT()
struct FRYTaskInputNet
{
	GENERATED_BODY()

	UPROPERTY() int32 Step = 0;
	UPROPERTY() uint8 Id = 0;
	UPROPERTY() int16 A = 0;
	UPROPERTY() int16 B = 0;
};

UCLASS(ClassGroup = (RocketYard), meta = (BlueprintSpawnableComponent))
class ROCKETYARD_API URYTactileComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	URYTactileComponent();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

	// ------------------------------------------------------------------ server

	/** Server: start working at Station (ends any other session first). False if Station is no tactile station. */
	bool ServerBeginSession(AActor* Station);

	/** Server: end the current session and tell the station */
	void ServerEndSession(ERYTactileEndReason Reason);

	/** Server: is the left / right button held right now (by the server's record of the inputs) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Tactile")
	bool IsPrimaryHeld() const { return IsServerSide() ? bServerPrimaryHeld : bLocalPrimaryHeld; }
	UFUNCTION(BlueprintPure, Category = "RocketYard|Tactile")
	bool IsAltHeld() const { return IsServerSide() ? bServerAltHeld : bLocalAltHeld; }

	/** Server time the left button went down (0 if not held) */
	double GetPrimaryPressTime() const { return ServerPrimaryPressTime; }

	// ------------------------------------------------------------------ both

	UFUNCTION(BlueprintPure, Category = "RocketYard|Tactile")
	AActor* GetActiveStation() const { return ActiveStation; }
	/** G-223: his own machine: the station whose ending is still played after the session is over; null: none */
	AActor* GetEndingStation() const { return LocalWaitsForEnding() ? LocalStation.Get() : nullptr; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Tactile")
	bool IsWorkingAt(const AActor* Station) const { return Station && ActiveStation == Station; }

	/** Where the prisoner looks: the server's own view on the server, the local camera on the owning client */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Tactile")
	FRYTactileAim GetAim() const;

	/** Finds the prisoner's tactile component (null if none) */
	static URYTactileComponent* FindFor(const AActor* PawnOrController);

	/** Server: a small hint only the working player gets (e.g. how close the pick is to the pin: 0..3) and a progress
	 *  count (pins set...). Owner-only replication: the others never see it. Set it a few times a second, not per tick. */
	void ServerSetFeel(uint8 Feel, uint8 Progress);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Tactile")
	uint8 GetStationFeel() const { return StationFeel; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Tactile")
	uint8 GetStationProgress() const { return StationProgress; }

	/** G-08, server: what only the working player may know (the cards in his hand). Owner-only replication: it never reaches
	 *  another client's machine. Emptied with every new session. */
	void ServerSetPrivate(const TArray<uint8>& Private);

	const TArray<uint8>& GetStationPrivate() const { return StationPrivate; }

	// ------------------------------------------------------------------ owning client

	/** G-08, owning client: chooses one of the things only he sees; the station's TactileServerChoice judges it */
	void LocalSendChoice(AActor* InStation, int32 Choice);

	/** G-109, owning client: several things only he sees, in an order of his; the station's TactileServerLayout judges them */
	void LocalSendLayout(AActor* InStation, const TArray<uint8>& Layout);

	/** More numbers than this in one layout are no layout */
	static constexpr int32 LayoutMax = 48;

	/** Owning client: the tools' buttons ask this first; true = the station took the input */
	bool LocalHandleInput(ERYTactileAction Action);

	/** G-205, owning client: [E] went down or up; true = it works like the left button at this station */
	bool LocalUseKey(bool bDown);

	/** Owning client: step back ([E] / [Esc] while working) */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Tactile")
	void LocalRequestEnd();

	/** Owning client: show a prop in the hand in front of the camera (null mesh = a cube scaled to SizeCm) */
	void LocalShowHeldProp(UStaticMesh* Mesh, UMaterialInterface* Material, const FVector& RelLoc, const FRotator& RelRot, const FVector& SizeCm);
	void LocalHideHeldProp();
	UStaticMeshComponent* GetHeldProp() const { return HeldProp; }
	UFUNCTION(BlueprintPure, Category = "RocketYard|Tactile")
	bool IsHoldingProp() const;

	/** Owning client: how much the held prop trembles while working (0..1) and a one-off kick (recoil) */
	void LocalSetPropJiggle(float Amount) { PropJiggle = FMath::Clamp(Amount, 0.f, 1.f); }
	void LocalKickProp(float Amount) { PropKick = FMath::Min(PropKick + Amount, 1.5f); }

	/** Owning client: freezes the held prop and the tool swing for a moment (hit-stop) */
	void LocalHitStop(float Seconds);
	float GetHitStopRemaining() const { return HitStopRemaining; }

	// ------------------------------------------------------------------ G-120: hand games (rules on the real thing)

	/** Owning client: his copy of the rules of the station he works at (null: none). Also there while the ending plays */
	const FRYTaskLogic* GetLocalTask() const { return LocalTask.Get(); }

	/** Owning client: seconds since his copy ended (0 while it runs) */
	float GetLocalTaskEndSeconds() const { return LocalTaskEndSeconds; }

	/** Owning client: what the hand did, for both copies of the rules */
	void LocalTaskInput(int32 Id, int32 A = 0, int32 B = 0);

	/** Owning client: a position the rules need all the time: sent at most every MinSteps and only if it moved by MinMove */
	void LocalTaskAim(int32 Id, int32 A, int32 B, int32 MinSteps = 2, int32 MinMove = 4);

	/** Owning client: the view close up at the work; call it every frame, it goes back by itself (ARYCameraManager) */
	void LocalHoldCloseUp(const FVector& Location, const FRotator& Rotation, float Fov);

	/** Owning client: the mouse moved; true = the hand at the station took it (the view stands still) */
	bool LocalTakeLook(const FVector2D& Move);

	/** G-139, owning client: a notch of the wheel; the station decides what it chooses (nothing is sent) */
	void LocalScroll(int32 Up);

	/** G-168, owning client: a key was pressed; true = the station took it (IRYTactileStation::TactileLocalKey) */
	bool LocalKey(const FKey& Key);

	/** Tests: the rules' own bot plays the hand game; the state as "step outcome grade" (empty: none); one input */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Debug")
	void Debug_SetTaskBot(bool bOn) { bLocalTaskBot = bOn; }
	UFUNCTION(BlueprintPure, Category = "RocketYard|Debug")
	FString Debug_LocalTaskState() const;
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Debug")
	void Debug_LocalTaskInput(int32 Id, int32 A, int32 B) { LocalTaskInput(Id, A, B); }

	// ------------------------------------------------------------------ G-22, G-120: the rules on both machines

	/** Server: the rules of the hand game the player is at (null: none) */
	const FRYTaskLogic* GetServerTask() const { return ServerTask.Get(); }

	/** Owning client: what the hand did since the last call */
	void LocalSendTaskInputs(AActor* InStation, const std::vector<FRYTaskInput>& Inputs);

	UFUNCTION(Server, Reliable)
	void Server_TaskInputs(AActor* InStation, const TArray<FRYTaskInputNet>& Inputs);

	UFUNCTION(Client, Reliable)
	void Client_TaskBegin(AActor* InStation, int32 Seed, const TArray<float>& Params);

	/** The hand game with this seed could not start on the player's machine */
	UFUNCTION(Server, Reliable)
	void Server_TaskRefused(int32 Seed);

	/** Tests: the server's rules as "step outcome grade" (empty: none), and the last result it gave */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Debug")
	FString Debug_ServerTaskState() const;
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Tactile")
	int32 LastTaskOutcome = 0;
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Tactile")
	int32 LastTaskGrade = 0;

	/** Inputs may reach the server this many rule steps late (its own copy waits that long before it runs on alone) */
	UPROPERTY(EditAnywhere, Category = "RocketYard|Tactile")
	int32 TaskLateSteps = 45;

	/** A hand game without any move for this long is left for the others (the station would stay taken) */
	UPROPERTY(EditAnywhere, Category = "RocketYard|Tactile")
	float TaskIdleSeconds = 90.f;

	// ------------------------------------------------------------------ RPCs

	UFUNCTION(Server, Reliable)
	void Server_TactileInput(AActor* Station, ERYTactileAction Action);

	UFUNCTION(Server, Reliable)
	void Server_TactileEnd(AActor* Station);

	/** G-08. Who: the owner of this pawn, at the station of his session, not tased. How far: the server's own measure.
	 *  How often: the budget of the hand games' inputs (40 a second). */
	UFUNCTION(Server, Reliable)
	void Server_StationChoice(AActor* InStation, int32 Choice);

	/** G-109. Who and how far: as Server_StationChoice. How often: it takes five times as much of the same budget. */
	UFUNCTION(Server, Reliable)
	void Server_StationLayout(AActor* InStation, const TArray<uint8>& Layout);

	/** Test hook: an input as if the owning player pressed it (runs the client path). 0 Press, 1 Release,
	 *  2 AltPress, 3 AltRelease, 4 Cancel */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Debug")
	void Debug_LocalInput(int32 Action) { LocalHandleInput(static_cast<ERYTactileAction>(FMath::Clamp(Action, 0, 4))); }

	/** Inputs closer together than this are dropped by the server (a release is never dropped) */
	UPROPERTY(EditAnywhere, Category = "RocketYard|Tactile")
	float MinInputInterval = 0.03f;

	/** Extra slack over the station's range before the server ends the session */
	UPROPERTY(EditAnywhere, Category = "RocketYard|Tactile")
	float RangeSlack = 60.f;

	/** Inputs the server dropped for coming too fast (tests read it) */
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Tactile")
	int32 DroppedInputs = 0;

protected:
	UPROPERTY(ReplicatedUsing = OnRep_ActiveStation)
	TObjectPtr<AActor> ActiveStation;

	UPROPERTY(Replicated)
	uint8 StationFeel = 0;

	UPROPERTY(Replicated)
	uint8 StationProgress = 0;

	UPROPERTY(Replicated)
	TArray<uint8> StationPrivate;

	UFUNCTION()
	void OnRep_ActiveStation();

private:
	// G-22, server: the player's hand game
	void ServerBeginTask();
	void ServerRunTask();
	void ServerAdvanceTask(int32 ToStep);
	bool ServerTaskAllowed(AActor* InStation);
	TSharedPtr<FRYTaskLogic> ServerTask;
	/** Names the session in the RPCs (the station may be gone by then) */
	int32 ServerTaskSeed = 0;
	void ServerDropTask();
	// G-120, owning client: his copy of a hand game
	void LocalRunTask(float DeltaTime);
	void LocalDrainTask();
	void LocalFlushTask();
	void LocalDropTask();
	void LocalBeginTask(AActor* InStation, int32 Seed, const TArray<float>& Params, double Since);
	/** G-177: a hand game whose station is not known on this machine yet. One that is made for its session (a fish laid on the ground) comes
	 *  after the call that begins its game: the game waits until ActiveStation names it */
	struct FWaitingTask
	{
		int32 Seed = 0; // 0 = none waits
		TArray<float> Params;
		double Since = 0.0;
		TWeakObjectPtr<AActor> Before; // where he worked when the call came: not this one
	};
	FWaitingTask WaitingTask;
	void LocalBeginWaitingTask();
	/** The view stays a moment after the end of the session, for the ending */
	bool LocalWaitsForEnding() const;
	/** Pawns in front of the work are not drawn on this machine while the view is close up */
	void LocalHideBystanders(float DeltaTime);
	void LocalShowBystanders();
	ARYCameraManager* LocalCamera() const;
	TSharedPtr<FRYTaskLogic> LocalTask;
	TWeakObjectPtr<AActor> LocalTaskStation;
	std::vector<FRYTaskInput> LocalOutbox;
	FRYTaskInput LastTaskAim;
	double LocalTaskClock = 0.0;
	double LocalTaskAcc = 0.0;
	float LocalTaskEndSeconds = 0.f;
	float LocalSendTimer = 0.f;
	float LocalHideTimer = 0.f;
	bool bLocalTaskBot = false;
	TArray<TWeakObjectPtr<AActor>> LocalHidden;
	TWeakObjectPtr<APlayerController> LocalHiddenFor;
	double ServerTaskStart = 0.0;
	double TaskInputBudget = 0.0;
	double TaskBudgetTime = 0.0;
	double TaskLastInputTime = 0.0;
	ACH_Prisoner* Prisoner() const;
	APC_PrisonerController* ServerController() const;
	IRYTactileStation* Station() const;
	void LocalBeginOrEnd();
	void UpdateHeldProp(float DeltaTime);
	bool ServerAcceptInput(AActor* InStation, ERYTactileAction Action);

	// server
	bool bServerPrimaryHeld = false;
	bool bServerAltHeld = false;
	double ServerPrimaryPressTime = 0.0;
	double LastServerInputTime = -1.0;
	double LastServerAltInputTime = -1.0;
	/** Who started the session (the pawn may lose its controller before the session ends) */
	TWeakObjectPtr<APC_PrisonerController> SessionController;
	/** G-153: one line in the log for every session that ended: what is needed to look into "it just closed" */
	void LogSession(const APC_PrisonerController* Who, const FString& Reason) const;
	FName SessionStation;           // its class: the station may be gone by then
	double SessionStart = 0.0;
	int32 SessionDroppedBefore = 0; // DroppedInputs when it began
	int32 SessionOutcome = 0;       // of the hand game: 0 not decided, 1 done, 2 failed
	bool IsServerSide() const { return GetOwner() && GetOwner()->HasAuthority(); }
	// owning client: its own button state (a remote client has no server record)
	bool bLocalPrimaryHeld = false;
	bool bLocalAltHeld = false;
	bool bEndingPlay = false;
	float RangeCheckTimer = 0.f;

	// owning client
	TWeakObjectPtr<AActor> LocalStation;
	bool bLockedMovement = false;
	TWeakObjectPtr<APlayerController> LockedMovePC;
	bool bLocalSessionOpen = false;
	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> HeldProp;
	FVector HeldPropBaseLoc = FVector::ZeroVector;
	FRotator HeldPropBaseRot = FRotator::ZeroRotator;
	FRotator LastViewRot = FRotator::ZeroRotator;
	FVector2D PropSway = FVector2D::ZeroVector;
	float PropJiggle = 0.f;
	float PropKick = 0.f;
	float HitStopRemaining = 0.f;
	float LocalTime = 0.f;
};
