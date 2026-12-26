#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "COMP_Stamina.generated.h"

class ACH_Prisoner;

/**
 * Server-authoritative stamina component for ACH_Prisoner.
 * Replicates CurrentStamina and bStaminaExhausted strictly with COND_OwnerOnly.
 * The owning client predicts drain/regen locally for smooth feel while the server
 * remains authoritative over sprinting, jumping, and tool swings.
 */
UCLASS(ClassGroup = (RocketYard), meta = (BlueprintSpawnableComponent))
class ROCKETYARD_API UCOMP_Stamina : public UActorComponent
{
	GENERATED_BODY()

public:
	UCOMP_Stamina();

	virtual void BeginPlay() override;
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Stamina")
	float GetCurrentStamina() const { return CurrentStamina; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Stamina")
	float GetMaxStamina() const { return MaxStamina; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Stamina")
	float GetStaminaPercent() const { return MaxStamina > 0.f ? FMath::Clamp(CurrentStamina / MaxStamina, 0.f, 1.f) : 1.f; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Stamina")
	bool IsExhausted() const { return bStaminaExhausted; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Stamina")
	bool WantsToSprint() const { return bWantsToSprint; }

	void SetWantsToSprint(bool bNewWantsToSprint);

	bool CanStartSprint() const;
	/** G-174: also while he is out of breath, as soon as there is enough for one jump again */
	bool CanJump() const;
	bool CanSwing() const;
	/** G-95 */
	bool CanKick() const { return CanSwing(); }

	bool TryConsumeJump();
	bool TryConsumeSwing();
	/** G-95: server; a kick at the ball. False = too tired */
	bool TryConsumeKick();

	/** G-124: for anything else that takes strength; on the server, and foreseen on his own machine. False = too tired, nothing is taken */
	bool TryExert(float Cost);

	void RefillFull();

	/** G-100: server; a drink gives some energy back */
	void AddStamina(float Amount);

	/** G-115: server; for so long the energy comes back faster and he moves faster (an energy drink) */
	void StartBoost(float Seconds);

	/** On the server and on his own machine */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Stamina")
	bool IsBoosted() const;

	/** G-174: what a thing with this price really takes: the one place where all energy is made cheaper or dearer (DT_Economy, EnergyUse) */
	static float Costs(float Price);

	/** F5-06: a work penalty (a rushed axe swing); server side. Returns how much was taken. */
	float DrainStamina(float Amount);

	/** F6-02: server; the maximum energy as a share of the normal one (missed-quota penalty) */
	void SetMaxStaminaScale(float Scale);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Stamina")
	float GetMaxStaminaScale() const { return BaseMaxStamina > 0.f ? MaxStamina / BaseMaxStamina : 1.f; }

	/** Replicated to the owner so the HUD bar scales with a lowered maximum (F6-02) */
	UPROPERTY(Replicated, EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Stamina")
	float MaxStamina = 100.f;

	/** MaxStamina before any penalty */
	float BaseMaxStamina = 0.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Stamina")
	float SprintDrainRate = 24.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Stamina")
	float RegenRate = 18.f;

	/** G-47: the energy comes back this much faster lying in bed / sitting on the toilet */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Stamina")
	float BedRegenScale = 2.5f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Stamina")
	float ToiletRegenScale = 1.5f;

	/** G-115: while boosted */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Stamina")
	float BoostRegenScale = 3.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Stamina")
	float BoostSpeedScale = 1.15f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Stamina")
	float SprintRegenDelay = 0.75f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Stamina")
	float ActionRegenDelay = 0.65f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Stamina")
	float ExhaustionRecoveryFraction = 0.20f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Stamina")
	float JumpCost = 10.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Stamina")
	float SwingCost = 7.f;

	/** G-95: a hard kick at the football */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Stamina")
	float KickCost = 8.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Stamina")
	float MinSprintStartStamina = 2.f;

	/** F4-07: stamina per second while swimming (moving) and while treading water (still) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Stamina")
	float SwimDrainRate = 7.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Stamina")
	float TreadWaterDrainRate = 2.5f;

protected:
	UPROPERTY(ReplicatedUsing = OnRep_StaminaState, BlueprintReadOnly, Category = "RocketYard|Stamina")
	float CurrentStamina = 100.f;

	UPROPERTY(ReplicatedUsing = OnRep_StaminaState, BlueprintReadOnly, Category = "RocketYard|Stamina")
	bool bStaminaExhausted = false;

	/** G-115: server world time at which the boost ends */
	UPROPERTY(Replicated)
	double BoostUntil = 0.0;

	UFUNCTION()
	void OnRep_StaminaState();

private:
	ACH_Prisoner* GetPrisonerOwner() const;
	bool HasInfiniteStamina() const;
	void SyncOwnerMirror() const;

	bool bWantsToSprint = false;
	/** The movement speed was set with the boost */
	bool bBoostApplied = false;
	float RegenDelayTimer = 0.f;
};
