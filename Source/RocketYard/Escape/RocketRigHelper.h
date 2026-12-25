// Rocket Yard - G-160: the lever at the side of the assembly rig. A second player takes it with [E] and keeps the load steady: that makes
// the work at the rig easier and quieter (RYRocket::InHelp). Every few seconds the load shifts and he pulls it back the other way with the
// mouse; if he lets it slip the help is off until he has it again.
#pragma once

#include "CoreMinimal.h"
#include "Core/InteractableInterface.h"
#include "GameFramework/Actor.h"
#include "Tactile/RYTactileFX.h"
#include "Tactile/RYTactileStation.h"
#include "RocketRigHelper.generated.h"

class ACH_Prisoner;
class ARocketSiteBase;
class UAnimMontage;
class UBoxComponent;
class UStaticMeshComponent;
struct FRocketCrewRow;

/** The rules of the lever, on the server. Right and left are his own, looking at the rig */
struct ROCKETYARD_API FRYLeverLogic
{
	bool bHeld = false;
	/** The load pulls to the right (+1) or to the left (-1); 0: steady */
	int8 Lean = 0;
	/** It got away from him: no help until he pulls it back */
	bool bSlipped = false;
	/** Which shift of the load this is: an answer to an old one does not count for the next */
	uint8 Serial = 0;
	double Since = 0.0;

	bool Helps() const { return bHeld && !bSlipped; }
	void Take(double Now, float Random, const FRocketCrewRow& Set);
	void Let();
	/** Once a tick. bLoaded: somebody works at the rig (and nobody has to be still). True: something changed */
	bool Step(double Now, bool bLoaded, float Random, const FRocketCrewRow& Set);
	/** He pulled to the right (+1) or to the left (-1). True: something changed */
	bool Pull(double Now, uint8 InSerial, int32 Way, float Random, const FRocketCrewRow& Set);

	/** What he sends (URYTactileComponent::LocalSendChoice) */
	static int32 Pack(uint8 InSerial, int32 Way) { return InSerial * 2 + (Way > 0 ? 1 : 0); }
	static bool Unpack(int32 Choice, uint8& OutSerial, int32& OutWay);

private:
	void Steady(double Now, float Random, const FRocketCrewRow& Set);
	double NextShift = 0.0;
};

/** The lever as every machine knows it; Since is the server's clock */
USTRUCT()
struct FRocketLeverState
{
	GENERATED_BODY()

	UPROPERTY() TObjectPtr<ACH_Prisoner> Holder;
	UPROPERTY() int8 Lean = 0;
	UPROPERTY() bool bSlipped = false;
	UPROPERTY() uint8 Serial = 0;
	UPROPERTY() double Since = 0.0;
};

/** The site (its owner) spawns one on the server. It is a tactile station without a hand game of its own */
UCLASS(NotPlaceable)
class ROCKETYARD_API ARocketRigHelper : public AActor, public IInteractableInterface, public IRYTactileStation
{
	GENERATED_BODY()

public:
	ARocketRigHelper();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

	/** Its place in rig space (cm): beside the right post, on the ground */
	static const FVector PlaceAtRig;

	/** Every machine: somebody holds the lever and has the load */
	bool IsHelping() const { return Lever.Holder != nullptr && !Lever.bSlipped; }
	/** Every machine: nobody has the lever and there is still something to build */
	bool IsFree() const;
	/** Server: he helps, or did less than Seconds ago (the worker's machine learns of it later) */
	bool HelpedWithin(double Seconds) const;

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::Pull; }

	virtual void TactileServerChoice(APC_PrisonerController* PC, int32 Choice) override;
	virtual void TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason) override;
	virtual void TactileLocalBegin(ACH_Prisoner* Prisoner) override;
	virtual bool TactileLocalLook(ACH_Prisoner* Prisoner, const FVector2D& Move) override;
	virtual void TactileLocalTick(ACH_Prisoner* Prisoner, float DeltaSeconds, const FRYTactileAim& Aim) override;
	virtual void TactileLocalEnd(ACH_Prisoner* Prisoner) override;
	virtual bool TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const override;
	virtual bool TactilePutsToolAway() const override { return true; }
	virtual float TactileRange() const override { return 190.f; }
	virtual FVector TactileAnchor() const override;

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> LeverStand;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> LeverArm;
	/** Hangs beside the arm and swings to the side the load pulls to */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> LeverWeight;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components") TObjectPtr<UBoxComponent> LeverBox;

	UPROPERTY(ReplicatedUsing = OnRep_Lever)
	FRocketLeverState Lever;
	UFUNCTION()
	void OnRep_Lever(const FRocketLeverState& Old);

	ARocketSiteBase* Site() const;
	double ServerNow() const;

	// server
	void Publish(ACH_Prisoner* Holder);
	FRYLeverLogic Logic;
	double LastHelped = -1000.0;

	// every machine
	void UpdateLever(float DeltaSeconds);
	/** The body of the one who holds it leans into the lever, for the others */
	void PoseHolder();
	void DropPose();
	FRYSpring Tilt;
	FRYSpring Swing;
	TWeakObjectPtr<ACH_Prisoner> Posed;
	TWeakObjectPtr<UAnimMontage> Pose;
	double NextPose = 0.0;

	// only on the holder's own machine
	bool bMine = false;
	/** How far his hand has pulled, in look units */
	float Hand = 0.f;
	double SentAt = -10.0;
};
