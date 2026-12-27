// Rocket Yard - G-218 / G-219: the place on the rocket where one part goes. The part is brought here by hand (ARocketCargo), hung in its place and
// then fitted in a game of its own (RocketFitRules.h). There are twelve, the server spawns them with the site; several can be worked at at once.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "Tactile/RYTactileFX.h"
#include "Tactile/RYTactileStation.h"
#include "RocketFitSpot.generated.h"

class ACH_Prisoner;
class APC_PrisonerController;
class ARocketFitView;
class ARocketSiteBase;
class UBoxComponent;
struct FRYSavedFit;
namespace RYFit { class FGame; }

/** The latest bit of work, for the others near it: what it was (RYFit::EKnock) and a count that goes up with each one */
USTRUCT()
struct FRocketFitPulse
{
	GENERATED_BODY()

	UPROPERTY() uint8 Kind = 0;
	UPROPERTY() uint8 Count = 0;
};

/** How far the part here is */
USTRUCT()
struct FRocketFitState
{
	GENERATED_BODY()

	/** It was brought and hangs here */
	UPROPERTY() bool bHung = false;
	/** RYFit::FGame::Keep: whoever comes next goes on where the last one stopped. Empty: not begun */
	UPROPERTY() TArray<uint8> Work;
};

UCLASS(NotPlaceable)
class ROCKETYARD_API ARocketFitSpot : public AActor, public IInteractableInterface, public IRYTactileStation
{
	GENERATED_BODY()

public:
	ARocketFitSpot();

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** The board of a part in the rocket's own coordinates, +X out to the player */
	static FTransform PlaceOnRocket(int32 Number);
	/** Where to bring it: "iskelenin 2. katında" */
	static const TCHAR* WhereWords(int32 Number);

	/** Server, before BeginPlay */
	void ServerSetup(ARocketSiteBase* InSite, int32 InNumber);

	int32 GetNumber() const { return Number; }
	bool IsHung() const { return Fit.bHung; }
	ACH_Prisoner* GetWorker() const { return Worker; }
	/** He stands near enough to hang a part here */
	bool IsNear(const ACH_Prisoner* Who) const;

	/** Server: the part is brought and hangs here from now on */
	void ServerHang();
	/** Server: begins his work, or tells him why not */
	void ServerBeginWork(APC_PrisonerController* Player);
	/** Server: his own noise was heard: what he did last comes loose and he is thrown out of it */
	void ServerSetback();
	/** Server: he makes a noise this moment, by the clock of his own steps (FPlatformTime) */
	bool IsLoudSince(double Since) const;
	void Save(FRYSavedFit& Out) const;
	void ApplyLoaded(const FRYSavedFit& In);
	/** Every machine: the parts on the rocket have changed */
	void Refresh();
	/** Every machine: how loud it is in the silo 0..1 */
	void ShowNoise(float Loud, bool bJump);

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override; // RYKeyPlaces.cpp
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::None; }

	virtual TSharedPtr<FRYTaskLogic> MakeHandGame() const override;
	virtual void HandGameEvent(ACH_Prisoner* Prisoner, const FRYTaskEvent& Event, const FRYTaskLogic& Logic) override;
	virtual float HandGameEnding(int32 Outcome) const override { return 0.7f; }
	virtual bool TactilePutsToolAway() const override { return true; }
	virtual void TactileLocalBegin(ACH_Prisoner* Prisoner) override;
	virtual void TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim) override;
	virtual bool TactileLocalLook(ACH_Prisoner* Prisoner, const FVector2D& Move) override;
	virtual void TactileLocalTick(ACH_Prisoner* Prisoner, float DeltaSeconds, const FRYTactileAim& Aim) override;
	virtual void TactileLocalEnd(ACH_Prisoner* Prisoner) override;
	virtual bool TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const override;
	virtual void TaskParams(APC_PrisonerController* PC, TArray<float>& Out) const override;
	virtual void TaskServerEvent(APC_PrisonerController* PC, const FRYTaskEvent& Event, const FRYTaskLogic& Logic) override;
	virtual void TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason) override;
	virtual float TactileRange() const override { return 270.f; }

	/** Pictures without a game (Tools/UE5): the board as its worker sees it after a good hand has played so many seconds, laid out as Look.
	 *  Returns where the view stands on a screen of this shape (width / height) */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Debug")
	static FTransform Debug_PoseGame(UObject* WorldContext, int32 GameNumber, int32 Look, float Seconds, float ScreenAspect, const FTransform& Where);

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Fit") TObjectPtr<UBoxComponent> Touch;

	UPROPERTY(Replicated) TObjectPtr<ARocketSiteBase> Site;
	UPROPERTY(ReplicatedUsing = OnRep_Fit) uint8 Number = 0;
	UPROPERTY(ReplicatedUsing = OnRep_Fit) FRocketFitState Fit;
	UPROPERTY(ReplicatedUsing = OnRep_Fit) TObjectPtr<ACH_Prisoner> Worker;
	UPROPERTY(ReplicatedUsing = OnRep_Pulse) FRocketFitPulse Pulse;

	UFUNCTION() void OnRep_Fit() { Refresh(); }
	UFUNCTION() void OnRep_Pulse();

private:
	bool IsOpen() const;
	void KeepWork(bool bLast);
	void Params(TArray<float>& Out) const;
	bool ShowsHere() const;
	static double ViewDistance(const FVector2D& Seen);

	/** Each machine has its own, only while there is something to see */
	UPROPERTY(Transient) TObjectPtr<ARocketFitView> View;
	bool bWorksHere = false;
	FVector2D Hand = FVector2D::ZeroVector;
	FString Note;
	ERYTactileHudTone NoteTone = ERYTactileHudTone::Neutral;
	float NoteSeconds = 0.f;

	// server
	TWeakObjectPtr<APC_PrisonerController> Player;
	/** The server's own copy, taken when the session makes it */
	mutable TSharedPtr<RYFit::FGame> ServerGame;
	mutable bool bTakeNextGame = false;
	double WorkStart = 0.0;
	double LastKept = -100.0;
	double LastPulse = -100.0;
};
