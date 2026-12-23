#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "COMP_SoilVacuum.generated.h"

class ACH_Prisoner;
class ADailyCave;
class UAudioComponent;
class UPointLightComponent;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;

/**
 * G-83: the soil vacuum of the mine, tool slot 5.
 *
 * The owner only says "the button is down / up". While it runs the server looks along the prisoner's eyes itself, in its own
 * rhythm (DT_DailyCave, Vacuum*), and takes the soil out of the wall it finds there (ADailyCave::ServerSuck).
 * Everything one sees and hears (fan, needle, the soil in the jar and in the air, the motor) each machine works out for itself.
 * The machine's body is ACH_Prisoner::EquippedToolMesh like every other tool; UCOMP_PrisonerTools puts it into the hands.
 */
UCLASS(ClassGroup = (RocketYard), meta = (BlueprintSpawnableComponent))
class ROCKETYARD_API UCOMP_SoilVacuum : public UActorComponent
{
	GENERATED_BODY()

public:
	UCOMP_SoilVacuum();

	static constexpr int32 ToolSlot = 5;

	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UStaticMesh* GetBodyMesh() const { return BodyMesh; }

	/** Owning client: the left button */
	void SetHeld(bool bHeld);
	/** Its motor runs, as this machine knows it (the owner's own machine does not wait for the server) */
	bool IsOn() const;
	/** The tool in the hand has changed */
	void OnEquipChanged();
	/** The own view, camera space: it comes up when it is taken out, trembles while it runs and is tugged at the wall */
	void GetViewMotion(FVector& OutMove, FRotator& OutTurn) const;

	/** Pictures in the editor (never in a game): held, running or not, for so many seconds. Says what it does. */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	FString Debug_Picture(bool bOn, float Seconds, float Pitch);

protected:
	UPROPERTY(EditDefaultsOnly, Category = "Vacuum|Look") TObjectPtr<UStaticMesh> BodyMesh;
	UPROPERTY(EditDefaultsOnly, Category = "Vacuum|Look") TObjectPtr<UStaticMesh> FanMesh;
	UPROPERTY(EditDefaultsOnly, Category = "Vacuum|Look") TObjectPtr<UStaticMesh> NeedleMesh;
	UPROPERTY(EditDefaultsOnly, Category = "Vacuum|Look") TObjectPtr<UStaticMesh> SoilMesh;
	UPROPERTY(EditDefaultsOnly, Category = "Vacuum|Look") TObjectPtr<UStaticMesh> AirMesh;
	UPROPERTY(EditDefaultsOnly, Category = "Vacuum|Look") TObjectPtr<UStaticMesh> ClodMesh;
	UPROPERTY(EditDefaultsOnly, Category = "Vacuum|Sound") TObjectPtr<USoundBase> MotorLoop;
	UPROPERTY(EditDefaultsOnly, Category = "Vacuum|Sound") TObjectPtr<USoundBase> SoilLoop;
	UPROPERTY(EditDefaultsOnly, Category = "Vacuum|Sound") TObjectPtr<USoundBase> StartSound;
	UPROPERTY(EditDefaultsOnly, Category = "Vacuum|Sound") TObjectPtr<USoundBase> StopSound;
	UPROPERTY(EditDefaultsOnly, Category = "Vacuum|Sound") TObjectPtr<class USoundAttenuation> Hearing;

private:
	/** One lump of soil on its way from the wall into the mouth */
	struct FClod
	{
		FVector From = FVector::ZeroVector; // where it left the wall, world
		FVector2D In = FVector2D::ZeroVector; // where it goes in, the machine's space across the mouth
		float Way = 1.f;                    // 0 = at the wall, 1 = inside
		float Pace = 1.f;
		float Size = 1.f;
		float Turn = 0.f;
		bool bOn = false;
	};

	UFUNCTION(Server, Reliable) void Server_SetRunning(bool bRun);

	/** The server's word; everybody but the owner goes by it */
	UPROPERTY(Replicated) bool bRunning = false;

	ACH_Prisoner* Prisoner() const;
	/** He has it, holds it and his hands are free for it */
	bool MayRun() const;
	/** What is in front of the mouth: the server for the digging, the others for the looks */
	bool Look(FHitResult& OutHit) const;
	void Work(double Now);
	void Tell(const TCHAR* What, double Now);

	void MakeParts();
	void ShowParts(bool bShow);
	/** Own view: the headlamp shines past the machine at the wall, so its dial and jar would be black. A small light without
	 *  shadows reaches only the machine and the hands (lighting channel 1); the mine stays as dark as it is. */
	void LightMachine(bool bOn);
	void UpdateFeel(float DeltaSeconds);
	void UpdateClods(float DeltaSeconds, const FTransform& Machine);
	void UpdateSound(float DeltaSeconds);

	// ---- server
	double NextBite = 0.0;
	double NextTell = 0.0;
	float SwitchBudget = 6.f;
	double LastSwitch = 0.0;

	// ---- the owner's machine
	bool bHeldDown = false;

	// ---- looks
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Fan;
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Needle;
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Soil;
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Air;
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> Clods;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> AirLook;
	UPROPERTY(Transient) TObjectPtr<UPointLightComponent> MachineLight;
	UPROPERTY(Transient) TObjectPtr<UAudioComponent> Motor;
	UPROPERTY(Transient) TObjectPtr<UAudioComponent> Rattle;

	TArray<FClod> Flying;
	TArray<FTransform> ClodPlaces;
	bool bShown = false;
	bool bWasOn = false;
	bool bClodsShown = false;
	/** 0 = stands still .. 1 = full speed */
	float Spin = 0.f;
	/** 0 = only air .. 1 = soil comes in */
	float Load = 0.f;
	bool bSoilAhead = false;
	double NextLook = 0.0;
	FVector AimedAt = FVector::ZeroVector;
	FVector AimedFrom = FVector::ZeroVector;
	/** How near a hidden place is: the motor runs free there and sings higher */
	float Free = 0.f;
	/** Soil in the jar; full, the press goes down on it */
	float Fill = 0.28f;
	float Press = 0.f;
	float FanTurn = 0.f;
	float SoilTurn = 0.f;
	/** 1 at each bite, dies away */
	float Tug = 0.f;
	double NextTug = 0.0;
	/** 0 = just taken out .. 1 = up */
	float Raised = 0.f;
	bool bTakenOut = false;
	bool bPuffNow = false;
	float Clock = 0.f;
};
