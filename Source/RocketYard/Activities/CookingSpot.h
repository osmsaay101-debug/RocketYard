#pragma once

#include "CoreMinimal.h"
#include "Core/InteractableInterface.h"
#include "Core/RocketYardTypes.h"
#include "GameFramework/Actor.h"
#include "CookingSpot.generated.h"

class ACH_Prisoner;
class APC_PrisonerController;
class UBoxComponent;
class UMaterialInstanceDynamic;
class UNiagaraSystem;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;

UENUM(BlueprintType)
enum class ERYGrillStage : uint8
{
	Empty,
	Cooking,
	Ready   // cooked, nobody took it yet: the next [E] eats it
};

/** The meat on the grill. Changes only when a stage begins; every machine works out the browning from the start time. */
USTRUCT(BlueprintType)
struct FRYCookState
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Cooking") ERYGrillStage Stage = ERYGrillStage::Empty;
	/** Server world time when the meat went on the fire */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Cooking") double StartServerTime = 0.0;
};

/**
 * Grill fish meat over a burn barrel (G-25: one key). [E] puts one fish meat on the grill; after CookSeconds it is cooked
 * and heals the player who put it on. If that player walked off, left or was taken away, it stays on the grill and the
 * next [E] eats it. One meat at a time. After curfew the smell brings the nearest guard.
 */
UCLASS()
class ROCKETYARD_API ACookingSpot : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ACookingSpot();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

	UPROPERTY(ReplicatedUsing = OnRep_CookState, BlueprintReadOnly, Category = "RocketYard|Cooking")
	FRYCookState CookState;

	/** 0 raw .. 1 cooked, on this machine's copy of the server clock */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Cooking")
	float GetDoneness() const;

	/** Seconds on the fire until the meat is cooked */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Cooking", meta = (ClampMin = "0.1"))
	float CookSeconds = 3.f;

	/** Health one cooked meat gives */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Cooking", meta = (ClampMin = "0"))
	float HealAmount = 25.f;

	/** How near one must stand to use the grill, and to get the meat when it is done (cm) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Cooking", meta = (ClampMin = "0"))
	float UseRange = 450.f;

	/** Where the meat sits over the barrel, relative to the actor */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Cooking")
	FVector GrillOffset = FVector(0.f, 0.f, 126.f);

	/** The barrel's rim, where the grate's two legs stand */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Cooking")
	float GrillRimHeight = 98.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<UStaticMesh> MeatMesh;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<USoundBase> SizzleSound;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<UNiagaraSystem> SmokeNiagara;

	/** This machine: smoke puffs seen here (tests) */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Cooking")
	int32 LocalSmokePuffs = 0;

protected:
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UBoxComponent> InteractBox;

	UFUNCTION()
	void OnRep_CookState();

private:
	/** Server: near enough, on their feet and not locked up */
	bool CanUse(const APC_PrisonerController* Player) const;
	void SetStage(ERYGrillStage NewStage);
	/** Server timer: the meat is cooked */
	void FinishCooking();
	/** Server: the meat leaves the grill and heals Player */
	void Eat(APC_PrisonerController* Player);
	/** Server: after curfew the smell brings the nearest guard */
	void SmellAtNight(APC_PrisonerController* Player);
	void BuildGrill();
	void UpdateCookVisuals(float DeltaSeconds);

	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> Meat;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> MeatMid;

	/** Server: who put the meat on */
	TWeakObjectPtr<APC_PrisonerController> CookedBy;
	FTimerHandle CookTimer;
	/** Server: one [E] per player per 0.25 s */
	TMap<TWeakObjectPtr<AController>, double> LastUseBy;

	/** This machine: the stage drawn last */
	ERYGrillStage SeenStage = ERYGrillStage::Empty;
	float SmokeTimer = 0.f;
	float SizzleTimer = 0.f;
};
