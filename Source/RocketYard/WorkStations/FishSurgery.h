// Rocket Yard - G-163: a fish is opened with the scalpel and the gems are picked out from between its organs. First the belly is cut along
// its middle line, then organ after organ is pulled aside; the green one bursts when somebody takes hold of it. The view stands still over
// the belly, the mouse moves the hand. The rules (FishSurgeryRules.h) run on the player's machine and on the server, the server's copy decides.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/RocketYardTypes.h"
#include "Tactile/RYTactileStation.h"
#include "FishSurgery.generated.h"

class ACH_Prisoner;
class AFishBellyView;
class UStaticMeshComponent;

/** Server. bOpened: it was cut, there is nothing more to get out of it; else it is as it was */
DECLARE_MULTICAST_DELEGATE_OneParam(FRYSurgeryOver, bool /*bOpened*/);

UCLASS(NotPlaceable)
class ROCKETYARD_API AFishSurgery : public AActor, public IRYTactileStation
{
	GENERATED_BODY()

public:
	AFishSurgery();

	/** Server: he stands on his feet and works nowhere else */
	static bool CanBegin(const ACH_Prisoner* Who);
	/** G-177: what he is told when he cannot */
	static FString WhyNot();
	/** Server: he lays the fish of his hands on its back before his feet. The fish is this actor's from now on: it comes back out whole or opened */
	static AFishSurgery* BeginWithFish(ACH_Prisoner* Who, const FInventoryItemData& Fish);
	/** Server: a shark that lies on its back on the shore. OnItsBack = where the mesh of DT_SeaCatch's row Shark lies (whoever calls hides his own until OnOver) */
	static AFishSurgery* BeginWithShark(ACH_Prisoner* Who, const FTransform& OnItsBack, float Kg);

	/** G-175, for the save: what Finish() would leave of the fish now; false: a shark, or it is over */
	bool GetLeftFish(FInventoryItemData& Out) const;

	FRYSurgeryOver OnOver;

	virtual void Tick(float DeltaSeconds) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	// ---- IRYTactileStation ----
	virtual float TactileRange() const override { return 320.f; }
	virtual bool TactilePutsToolAway() const override { return true; }
	virtual TSharedPtr<FRYTaskLogic> MakeHandGame() const override;
	virtual void TaskParams(APC_PrisonerController* PC, TArray<float>& Out) const override;
	virtual void TaskServerEvent(APC_PrisonerController* PC, const FRYTaskEvent& Event, const FRYTaskLogic& Logic) override;
	virtual void TaskServerFinished(APC_PrisonerController* PC, int32 Outcome, int32 Grade, const FRYTaskLogic& Logic, FString& OutReward) override;
	virtual void TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason) override;
	virtual void HandGameEvent(ACH_Prisoner* Prisoner, const FRYTaskEvent& Event, const FRYTaskLogic& Logic) override;
	virtual float HandGameEnding(int32 Outcome) const override { return 1.6f; }
	virtual void TactileLocalBegin(ACH_Prisoner* Prisoner) override;
	virtual void TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim) override;
	virtual bool TactileLocalLook(ACH_Prisoner* Prisoner, const FVector2D& Move) override;
	virtual bool TactilePointer(FVector& OutAt) const override;
	virtual void TactileLocalTick(ACH_Prisoner* Prisoner, float DeltaSeconds, const FRYTactileAim& Aim) override;
	virtual void TactileLocalEnd(ACH_Prisoner* Prisoner) override;
	virtual bool TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const override;

	/** Tests, his own machine: the hand goes there (in the rules' measure); Press 1 = button down, 0 = up, -1 = as it is */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test") void Debug_Hand(ACH_Prisoner* Prisoner, FVector2D To, int32 Press = -1);
	/** Tests, his own machine: X, Y of every organ (Z = kind + 100 x layer, W = 1: out), or of every gem (Z = 1: nothing hides it, W = 1: taken) */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test") TArray<FVector4> Debug_Inside(const ACH_Prisoner* Prisoner, bool bGems) const;

protected:
	/** The fish as everybody sees it: closed, then open */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> FishMesh;

	UPROPERTY(ReplicatedUsing = OnRep_Fish) FInventoryItemData Fish;
	UPROPERTY(ReplicatedUsing = OnRep_Fish) bool bOpen = false;
	UFUNCTION() void OnRep_Fish();

private:
	static AFishSurgery* Begin(ACH_Prisoner* Who, const FInventoryItemData& Fish, const FTransform& Where);
	const struct FSeaCatchRow* Row() const;
	bool IsShark() const;
	/** The plane he works in: X along the fish, Y across, Z out of the belly towards the eye; cm of the world */
	FTransform Work() const;
	/** So many cm of the world is one cm of the rules */
	float Scale() const;
	void ShowFish();
	/** G-177, his own machine: the session was here before the fish it is about was: now it has both */
	void BeginLate();
	/** Server: the fish goes back to him, whole or as a carcass; this actor goes */
	void Finish();

	// ---- server ----
	TArray<FInventoryItemData> Gems;
	/** One bit for each he has been given */
	uint32 GemsOut = 0;
	bool bCutBegun = false;
	bool bOver = false;
	float Alone = 0.f;
	TWeakObjectPtr<ACH_Prisoner> Surgeon;

	// ---- his own machine ----
	UPROPERTY(Transient) TObjectPtr<AFishBellyView> View;
	/** G-177: he works here, but which fish it is has not reached this machine yet */
	TWeakObjectPtr<ACH_Prisoner> PendingPrisoner;
	FVector2D Hand = FVector2D::ZeroVector;
	bool bPressing = false;
	/** His own copy of the rules has opened it: he does not wait for the server to see it */
	bool bOpenHere = false;
};
