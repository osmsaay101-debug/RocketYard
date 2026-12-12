#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "WorkStations/CaughtSeaActor.h"
#include "FishingBobber.generated.h"

class USceneComponent;
class UStaticMesh;
class UStaticMeshComponent;
class USoundBase;
class ACH_Prisoner;

UENUM(BlueprintType)
enum class EFishingBobberState : uint8
{
	Flying,
	Floating,
	Biting,
	Reeling,
	LandedOnGround
};

/**
 * Physical Hurda-Pop fishing bobber:
 * - Charge-cast arc into water
 * - Fish/boot/necklace hooks bobber -> enters Reeling tug-of-war minigame
 * - Hold/pulse [Left Click] to keep reel speed in the GREEN medium sweet spot (0.32..0.68)
 * - Too fast or too slow builds EscapeDanger until it snaps free; steady medium pulls catch to shore!
 * - Launches ACaughtSeaActor onto shore where fish flop back toward sea unless grabbed & double-slapped!
 */
UCLASS(Blueprintable)
class ROCKETYARD_API AFishingBobber : public AActor
{
	GENERATED_BODY()

public:
	AFishingBobber();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaTime) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Fishing")
	TObjectPtr<USceneComponent> BobberRoot;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Fishing")
	TObjectPtr<UStaticMeshComponent> BobberTopMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Fishing")
	TObjectPtr<UStaticMeshComponent> BobberBottomMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Fishing")
	TObjectPtr<UStaticMeshComponent> SplashRingMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Fishing")
	TObjectPtr<UStaticMeshComponent> FishingLineMesh;

	/** Physical 3D fish/boot/necklace dragged behind the bobber toward the rod during Reeling! */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Fishing")
	TObjectPtr<UStaticMeshComponent> HookedCatchMesh;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Fishing|Meshes")
	TObjectPtr<UStaticMesh> Mesh_Mackerel;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Fishing|Meshes")
	TObjectPtr<UStaticMesh> Mesh_Snapper;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Fishing|Meshes")
	TObjectPtr<UStaticMesh> Mesh_YellowBoot;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Fishing|Meshes")
	TObjectPtr<UStaticMesh> Mesh_GoldNecklace;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Fishing")
	float WaterSurfaceZ = 65.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Audio")
	TObjectPtr<USoundBase> SplashSound;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Audio")
	TObjectPtr<USoundBase> BiteSound;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Audio")
	TObjectPtr<USoundBase> CatchSound;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Fishing")
	TObjectPtr<ACH_Prisoner> CasterPrisoner;

	UPROPERTY(ReplicatedUsing = OnRep_BobberState, BlueprintReadOnly, Category = "RocketYard|Fishing")
	EFishingBobberState BobberState = EFishingBobberState::Flying;

	UPROPERTY(ReplicatedUsing = OnRep_BobberState, BlueprintReadOnly, Category = "RocketYard|Fishing")
	ESeaCatchType RolledCatchType = ESeaCatchType::Mackerel;

	/** Current reel speed gauge value [0..1]; medium green zone is [0.32 .. 0.68]. */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Fishing")
	float ReelSpeed = 0.48f;

	/** Progress [0..1] pulling the hooked catch across the water to the rod/shore. */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Fishing")
	float ReelProgress = 0.f;

	/** Accumulated escape danger [0..1] from reeling too fast or too slow; >= 1.0 escapes! */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Fishing")
	float EscapeDanger = 0.f;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Fishing")
	bool bIsReelHeld = false;

	/** Server: Initialize launch velocity & caster reference */
	void LaunchFromCaster(ACH_Prisoner* InCaster, const FVector& InitialVelocity);

	/** Server: Cancel cast when not reeling, or engage reeling */
	void HandleReelInput();

	/** Server: Update Left-Click hold state while reeling a hooked catch */
	void SetReelHeld(bool bHeld);

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_PlayFishingSFX(int32 SfxType, const FVector& Location);

protected:
	UFUNCTION()
	void OnRep_BobberState();

private:
	void UpdateFishingLineVisual();
	void RefreshHookedCatchVisual();
	void SpawnShoreCatchAndFinish();

	FVector Velocity = FVector::ZeroVector;
	FVector WaterHookLoc = FVector::ZeroVector;
	float StateTimer = 0.f;
	float BiteWaitDuration = 4.f;
	float SplashRingAlpha = 0.f;
	float WaveClock = 0.f;
};
