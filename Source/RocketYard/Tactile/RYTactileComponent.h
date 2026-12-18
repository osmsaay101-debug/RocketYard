// Rocket Yard - G-15: the prisoner's side of a tactile session (see RYTactileStation.h).
// Server: who works where (ActiveStation, replicated to everyone), the range / rate / tased checks and the held
// buttons. Owning client: routes the mouse buttons to the station instead of the tools, switches walking off,
// shows a held prop in front of the camera with procedural sway, and ticks the station's local cosmetics.
#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Tactile/RYTactileStation.h"
#include "RYTactileComponent.generated.h"

class ACH_Prisoner;
class APC_PrisonerController;
class UStaticMesh;
class UStaticMeshComponent;
class UMaterialInterface;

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

	// ------------------------------------------------------------------ owning client

	/** Owning client: the tools' buttons ask this first; true = the station took the input */
	bool LocalHandleInput(ERYTactileAction Action);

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

	// ------------------------------------------------------------------ RPCs

	UFUNCTION(Server, Reliable)
	void Server_TactileInput(AActor* Station, ERYTactileAction Action);

	UFUNCTION(Server, Reliable)
	void Server_TactileEnd(AActor* Station);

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

	UFUNCTION()
	void OnRep_ActiveStation();

private:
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
