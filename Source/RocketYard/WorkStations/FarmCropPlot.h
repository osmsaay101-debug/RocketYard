#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "FarmCropPlot.generated.h"

class USceneComponent;
class UStaticMeshComponent;
class USphereComponent;
class UBoxComponent;
class USoundBase;
class ACH_Prisoner;

UENUM(BlueprintType)
enum class EFarmPlotState : uint8
{
	ReadyToHarvest,
	NeedsTilling,
	Growing
};

/** Physical golden hay/crop bundle dropped when harvesting or whacking a mole — auto-collects on touch OR [E]! */
UCLASS(Blueprintable)
class ROCKETYARD_API AHarvestBundlePickup : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	AHarvestBundlePickup();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UStaticMeshComponent> BundleMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<USphereComponent> PickupSphere;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Farming")
	int32 HayAmount = 1;

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaTime) override;
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

	void LaunchPopVelocity(const FVector& InVel);

private:
	UFUNCTION()
	void OnPickupOverlap(UPrimitiveComponent* OverlappedComp, AActor* OtherActor, UPrimitiveComponent* OtherComp, int32 OtherBodyIndex, bool bFromSweep, const FHitResult& SweepResult);

	void CollectByPrisoner(ACH_Prisoner* Prisoner);
	bool bCollected = false;
	FVector PopVel = FVector::ZeroVector;
	float GroundZ = 0.f;
	bool bIsPopping = false;
};

/** Cheeky scurrying farm mole (Secenek B): whack with [2] Hoe before it burrows away for +3 Bonus Saman! */
UCLASS(Blueprintable)
class ROCKETYARD_API AFarmMole : public AActor
{
	GENERATED_BODY()

public:
	AFarmMole();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaTime) override;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<USceneComponent> MoleRoot;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<USphereComponent> HitSphere;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UStaticMeshComponent> DirtMoundMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UStaticMeshComponent> MoleHeadMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UStaticMeshComponent> MoleNoseMesh;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Audio")
	TObjectPtr<USoundBase> PopSound;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Audio")
	TObjectPtr<USoundBase> WhackSound;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Farming")
	void ApplyHoeWhack(ACH_Prisoner* Whacker);

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_PlayMoleSFX(bool bInWhacked, const FVector& Location);

private:
	bool bWhacked = false;
	float LifeTimer = 0.f;
	float MaxLifeSeconds = 9.5f;
	float TurnTimer = 0.f;
	FVector MoveDir = FVector(1.f, 0.f, 0.f);
	float BaseZ = 0.f;
};

/** Interactive farm crop plot (Secenek A): Harvest with [2] Hoe (3 hits -> 2 Saman), then till bare soil with [2] Hoe to regrow! */
UCLASS(Blueprintable)
class ROCKETYARD_API AFarmCropPlot : public AActor
{
	GENERATED_BODY()

public:
	AFarmCropPlot();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaTime) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<USceneComponent> PlotRoot;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UBoxComponent> HitBox;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UStaticMeshComponent> SoilMoundMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UStaticMeshComponent> CropMesh;

	UPROPERTY(ReplicatedUsing = OnRep_PlotState, BlueprintReadOnly, Category = "RocketYard|Farming")
	EFarmPlotState PlotState = EFarmPlotState::ReadyToHarvest;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Farming")
	int32 HitsToHarvest = 3;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Farming")
	int32 RemainingHits = 3;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Farming")
	float GrowthDurationSeconds = 48.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Audio")
	TObjectPtr<USoundBase> HoeSound;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Farming")
	void ApplyHoeHit(ACH_Prisoner* Farmer, const FVector& ImpactPoint);

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_OnHoeHit(const FVector& ImpactPoint);

private:
	UFUNCTION()
	void OnRep_PlotState();

	void RefreshVisualState();
	void SpawnHarvestBundles(int32 Count);
	void TrySpawnFarmMole();

	float GrowthElapsed = 0.f;
	float WobbleTimer = 0.f;
	FVector SavedCropScale = FVector::OneVector;
};
