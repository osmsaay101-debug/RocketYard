// Rocket Yard - G-173: the last seconds before the rocket goes: its lamps come on one after another, white steam and dark smoke well up at its
// foot, the valves on the tanks let off in turn. Every machine has its own; nothing is replicated and nothing flickers.
// Switch it with ARocketSiteBase::SwitchPrelaunch (the site does it itself while the countdown runs).
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "RocketPrelaunchFX.generated.h"

class UPointLightComponent;
class UStaticMeshComponent;

UCLASS(NotPlaceable, NotBlueprintable)
class ROCKETYARD_API ARocketPrelaunchFX : public AActor
{
	GENERATED_BODY()

public:
	ARocketPrelaunchFX();
	virtual void Tick(float DeltaSeconds) override;

	/** Off: no new steam. The lamps go out too, unless the rocket leaves (bLeaves): then it takes them along */
	void Switch(bool bOn, bool bLeaves);
	bool IsOn() const { return bIsOn; }

	/** Tools/UE5/view_rocket_g53.py: lets it run in the editor, seen from Eye. Does nothing in a game */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Debug")
	void Debug_Advance(float Seconds, FVector Eye);

private:
	void Steam(float DeltaSeconds);
	void Vent(float DeltaSeconds);

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|FX")
	TArray<TObjectPtr<UStaticMeshComponent>> Lamps;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|FX")
	TArray<TObjectPtr<UPointLightComponent>> Lights;

	bool bIsOn = false;
	bool bKeepsLamps = false;
	float Age = 0.f;      // s since it was switched on
	float Bright = 0.f;   // 0..1, the lights
	int32 LampsOn = 0;
	float SteamDue = 0.f; // puffs that are due, a fraction is kept
	float SmokeDue = 0.f;
	float JetDue = 0.f;
	int32 Jet = -1;       // the valve that lets off
};
