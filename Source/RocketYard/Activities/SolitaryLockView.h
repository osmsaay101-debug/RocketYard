// Rocket Yard - G-120: the cell lock seen close up while it is picked: a cylinder cut open along its side, so the five pins,
// the pick and the tension wrench can be seen. Only on the machine of whoever picks it, never replicated. It draws the rules
// (Activities/LockPickRules.h) and holds where the hand is; it decides nothing.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Tactile/RYTactileFX.h"
#include "SolitaryLockView.generated.h"

class ACH_Prisoner;
class UPointLightComponent;
class UStaticMeshComponent;
struct FRYTaskEvent;
namespace RYLockPick { class FLogic; }

/** Its origin is the middle of the keyway's face, X runs into the door, the open side is +Y */
UCLASS(NotBlueprintable, NotPlaceable)
class ROCKETYARD_API ASolitaryLockView : public AActor
{
	GENERATED_BODY()

public:
	ASolitaryLockView();

	/** The mouse moved (look units, X right) */
	void MoveHand(float Right);

	/** The pin the pick can lift now (-1 none) and how far the pick is from its middle, x100 (RYLockPick::InPress) */
	void FindPin(const RYLockPick::FLogic& Lock, int32& OutPin, int32& OutOffset) const;

	/** Every frame. EndSeconds: since the lock opened or the pick broke */
	void Show(const RYLockPick::FLogic& Lock, float EndSeconds, float DeltaSeconds);

	/** Sounds and the knock in the view; Picker is the local player. G-137: nothing here may flash, the eye is 37 cm away */
	void React(ACH_Prisoner* Picker, const FRYTaskEvent& Event, const RYLockPick::FLogic& Lock);

	/** Where the view stands (world) */
	void GetView(FVector& OutLocation, FRotator& OutRotation, float& OutFov) const;

	/** cm per step of the rules, and where the first pin and the shear line are */
	static constexpr float UnitCm = 0.027f;
	static constexpr float FirstPinX = 2.6f;
	static constexpr float ShearZ = 2.9f;

	/** Seconds the ending takes: the cylinder turns, or the pick falls */
	static constexpr float OpenSeconds = 1.7f;
	static constexpr float BrokenSeconds = 1.2f;

private:
	UStaticMeshComponent* Part(const TCHAR* Name, USceneComponent* Parent, const TCHAR* Asset);
	FVector World(double Step, double Height) const;
	void Sound(ERYProcSfx Sfx, float Volume, float Pitch) const;

	UPROPERTY() TObjectPtr<UStaticMeshComponent> Housing;
	/** The plug with the key pins and the wrench in it: this is what turns */
	UPROPERTY() TObjectPtr<USceneComponent> PlugRoot;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Plug;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Wrench;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> KeyPins;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> DriverPins;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Springs;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Pick;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> PickTip;

	/** The sun comes from behind the door: without it the lock is black. It lights nothing but the lock and goes with this actor */
	UPROPERTY() TObjectPtr<UPointLightComponent> WorkLight;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Lock") float WorkLumens = 10.f;

	// the hand and what the picture adds to the rules (steps of the rules)
	double HandAt = 396;
	double PickAt = 396, PickSpeed = 0;
	double Lift = 0;
	double PinLift[5] = {};
	double PinSpeed[5] = {};
	int32 UnderPin = -1;
	FRYSpring Bend;
	/** G-137: a pin that has just been set hops once in its hole (steps of the rules), and the plug gives a little */
	FRYSpring SetHop[5];
	FRYSpring PlugTurn;
	float Tension = 0.f;
	float Clock = 0.f;
	float TrembleTimer = 0.f;
	bool bTurned = false;
	FVector TipSpeed = FVector::ZeroVector;
	FVector TipAt = FVector::ZeroVector;
};
