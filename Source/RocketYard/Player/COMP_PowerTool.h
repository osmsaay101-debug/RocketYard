#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "COMP_PowerTool.generated.h"

class ACH_Prisoner;
class UAudioComponent;
class UPointLightComponent;
class UPrimitiveComponent;
class USoundAttenuation;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;

/**
 * What the tools have in common that work while the button is held (the soil vacuum of G-83, the chainsaw of G-84, the sickle of G-85).
 *
 * The owner only says "the button is down / up". While it runs the server works in its own rhythm and looks along the
 * prisoner's eyes itself (Work). Everything one sees and hears each machine works out for itself from that one switch.
 * The body of the tool is ACH_Prisoner::EquippedToolMesh like every other tool's; UCOMP_PrisonerTools puts it into the hands.
 */
UCLASS(Abstract)
class ROCKETYARD_API UCOMP_PowerTool : public UActorComponent
{
	GENERATED_BODY()

public:
	UCOMP_PowerTool();

	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	virtual UStaticMesh* GetBodyMesh() const { return BodyMesh; }

	/** The slot of UCOMP_PrisonerTools it is taken out with */
	virtual int32 GetSlot() const { return INDEX_NONE; }
	/** This prisoner has bought it (every machine) */
	virtual bool IsOwned() const { return false; }

	/** Owning client: the left button */
	virtual void SetHeld(bool bHeld);
	/** Its motor runs, as this machine knows it (the owner's own machine does not wait for the server) */
	bool IsOn() const;
	/** The tool in the hand has changed */
	void OnEquipChanged();
	/** The owner's eyes move by this much (cm, world) while he bends over his work; what he aims at does not change by it */
	virtual FVector GetEyeLean() const { return FVector::ZeroVector; }
	/** Where the own view has it (camera space), from where it rests there: it comes up when it is taken out and trembles while it runs */
	virtual FTransform GetViewPose(const FVector& Loc, const FRotator& Rot, float Scale) const;

	/** Pictures and measurements in the editor (never in a game): held, running or not, for so many seconds.
	 *  bWork: the server's part runs too, on this call's own clock. Says what it does. */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	FString Debug_Picture(bool bOn, float Seconds, float Pitch, bool bWork = false);

protected:
	UPROPERTY(EditDefaultsOnly, Category = "PowerTool|Look") TObjectPtr<UStaticMesh> BodyMesh;
	UPROPERTY(EditDefaultsOnly, Category = "PowerTool|Sound") TObjectPtr<USoundBase> MotorLoop;
	/** Lies over the motor while there is something to do */
	UPROPERTY(EditDefaultsOnly, Category = "PowerTool|Sound") TObjectPtr<USoundBase> LoadLoop;
	UPROPERTY(EditDefaultsOnly, Category = "PowerTool|Sound") TObjectPtr<USoundBase> StartSound;
	UPROPERTY(EditDefaultsOnly, Category = "PowerTool|Sound") TObjectPtr<USoundBase> StopSound;
	UPROPERTY(EditDefaultsOnly, Category = "PowerTool|Sound") TObjectPtr<USoundAttenuation> Hearing;

	/** Seconds until it works, and until it stands still again */
	float WarmUp = 0.35f;
	float RunDown = 0.9f;

	ACH_Prisoner* Prisoner() const;
	/** He has it, holds it and his hands are free for it */
	bool MayRun() const;
	/** What he carries does not keep his hands from it */
	virtual bool MayCarry(const AActor& Thing) const { return false; }
	/** What he looks at: the server for the work, the others for the looks */
	bool Look(FHitResult& OutHit) const;
	void Tell(const TCHAR* What, double Now);

	/** Server: the owner's button went down or up (G-87: the net flies when it is let go) */
	virtual void ServerSwitched(bool bRun, double Now) {}
	/** Taken into the hand or put away */
	virtual void OnTakenOut(bool bInHand) {}
	/** Server, while it runs and its next step (NextStep) is due */
	virtual void Work(double Now) {}
	/** Its moving parts and sounds, made when somebody first sees or hears it */
	virtual void MakeParts();
	virtual void ShowParts(bool bShow);
	/** Every frame while it is in the hand or runs down: numbers first, then what hangs on the tool */
	virtual void UpdateFeel(float DeltaSeconds);
	/** Every frame while it is seen */
	virtual void UpdateSeen(float DeltaSeconds, const FTransform& Machine) {}
	virtual void TuneSound() {}
	/** Adds its own shaking to the own view */
	virtual void AddViewMotion(FVector& Move, FRotator& Turn) const;
	virtual void Debug_Own() {}
	virtual FString Debug_Say() const { return FString(); }

	/** A part on the tool. bFollows: shown with it and lit by the small light; else it is the maker's own to show */
	UStaticMeshComponent* AddPart(UStaticMesh* Mesh, const FTransform& At, bool bFollows = true);
	void AddPart(UPrimitiveComponent* Part) { Parts.Add(Part); }

	/** The server's word; everybody but the owner goes by it */
	UPROPERTY(Replicated) bool bRunning = false;

	/** Server: when the next step of the work is due */
	double NextStep = 0.0;
	UPROPERTY(Transient) TObjectPtr<UAudioComponent> Motor;
	UPROPERTY(Transient) TObjectPtr<UAudioComponent> LoadSound;
	bool bShown = false;
	/** 0 = stands still .. 1 = full speed */
	float Spin = 0.f;
	/** 0 = runs free .. 1 = has something to do */
	float Load = 0.f;
	/** 1 at a jerk, dies away */
	float Tug = 0.f;
	/** 0 = just taken out .. 1 = up */
	float Raised = 0.f;
	float Clock = 0.f;

private:
	UFUNCTION(Server, Reliable) void Server_SetRunning(bool bRun);

	void ServerStep(double Now, bool bInHand);
	void UpdateSound(float DeltaSeconds);
	/** Own view: the headlamp shines past the machine at the wall, so the machine would be black. A small light without
	 *  shadows reaches only the machine and the hands (lighting channel 1); the world stays as dark as it is. */
	void LightMachine(bool bOn);

	UPROPERTY(Transient) TArray<TObjectPtr<UPrimitiveComponent>> Parts;
	UPROPERTY(Transient) TObjectPtr<UPointLightComponent> MachineLight;
	double NextTell = 0.0;
	float SwitchBudget = 6.f;
	double LastSwitch = 0.0;
	bool bPartsMade = false;
	bool bHeldDown = false;
	bool bTakenOut = false;
	bool bWasOn = false;
};
